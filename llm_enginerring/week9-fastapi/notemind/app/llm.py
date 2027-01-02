# file: app/llm.py
import asyncio
import logging
import random
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import httpx
import openai
from openai import AsyncOpenAI

from app.config import Settings

log = logging.getLogger("notemind.llm")

# Transient errors only. APITimeoutError is a subclass of APIConnectionError.
RETRYABLE = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)


class LLMUnavailable(Exception):
    """The AI couldn't produce an answer (down, timed out, rejected). Safe to show the message."""


class LLMBusy(LLMUnavailable):
    """All AI slots are in use; try again shortly."""


async def with_retries[T](
    call: Callable[[], Awaitable[T]],
    attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 8.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,   # replaceable in tests
) -> T:
    """Run `call`, retrying transient errors with exponential backoff + full jitter."""
    for attempt in range(1, attempts + 1):
        try:
            return await call()
        except RETRYABLE as e:
            if attempt == attempts:
                raise LLMUnavailable("the AI service is not responding, try again later") from e
            delay = random.uniform(0, min(max_delay, base_delay * 2 ** (attempt - 1)))
            log.warning("LLM call failed (%s); retry %d/%d in %.2fs",
                        type(e).__name__, attempt, attempts - 1, delay)
            await sleep(delay)
    raise AssertionError("unreachable")

# file: app/llm.py   (add below with_retries)
class LLMClient:
    """The only place that talks to the model. Timeouts, retries, the concurrency cap, error mapping."""

    def __init__(self, settings: Settings) -> None:
        self._client = AsyncOpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key.get_secret_value(),
            timeout=httpx.Timeout(settings.llm_timeout_s, connect=5.0),
            max_retries=0,   # we retry ourselves (with_retries); never stack retry layers
        )
        self._model = settings.llm_model
        self._sem = asyncio.Semaphore(settings.llm_max_concurrency)
        self._queue_timeout = settings.llm_queue_timeout_s

    @asynccontextmanager
    async def _slot(self):
        """Take one of the N AI slots, or fail fast with LLMBusy."""
        try:
            async with asyncio.timeout(self._queue_timeout):
                await self._sem.acquire()
        except TimeoutError:
            raise LLMBusy("the AI is busy, try again in a moment") from None
        try:
            yield
        finally:
            self._sem.release()   # always give the slot back, even on errors or cancellation

    async def complete(self, messages: list[dict]) -> str:
        """Whole answer at once (used by background jobs)."""
        async with self._slot():
            async def call() -> str:
                r = await self._client.chat.completions.create(model=self._model, messages=messages)
                return r.choices[0].message.content or ""

            try:
                return await with_retries(call)
            except openai.APIError as e:   # non-retryable: 400, 401, 404...
                log.error("LLM request rejected: %s", e)
                raise LLMUnavailable("the AI rejected the request") from e

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        """Yield text pieces as the model writes them. Retries only the opening of the stream."""
        async with self._slot():
            try:
                stream = await with_retries(
                    lambda: self._client.chat.completions.create(model=self._model, messages=messages, stream=True)
                )
                async for chunk in stream:
                    if chunk.choices and (text := chunk.choices[0].delta.content):
                        yield text
            except (openai.APIError, httpx.HTTPError) as e:   # failed mid-stream: no retry (section 2, dropdown 5)
                log.error("LLM stream failed: %s", e)
                raise LLMUnavailable("the AI stopped responding") from e

    async def aclose(self) -> None:
        await self._client.close()
