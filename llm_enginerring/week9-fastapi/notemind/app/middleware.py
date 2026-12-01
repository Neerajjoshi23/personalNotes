# file: app/middleware.py
import logging
import re
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from uuid import uuid4

from fastapi import Request, Response

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
_SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
access_log = logging.getLogger("notemind.access")


async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if _SAFE_ID.fullmatch(incoming) else uuid4().hex   # reuse only if safe

    request.state.request_id = request_id   # for error handlers
    token = request_id_var.set(request_id)  # for log lines
    start = time.perf_counter()
    try:
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id   # the client can quote it in bug reports
        access_log.info(
            "%s %s -> %s in %.1f ms",
            request.method,
            request.url.path,   # path only: query strings can contain tokens
            response.status_code,
            (time.perf_counter() - start) * 1000,
        )
        return response
    finally:
        request_id_var.reset(token)   # restore the previous value, even if the route crashed
