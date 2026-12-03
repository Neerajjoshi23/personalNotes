# file: tests/conftest.py
from collections.abc import AsyncIterator

import pytest
from app.deps import get_idempotency_store, get_repo
from app.idempotency import InMemoryIdempotencyStore
from app.main import create_app
from app.services.notes import InMemoryNoteRepo
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app = create_app()

    # Give EVERY test function its own fresh, isolated repo and idempotency store
    fresh_repo = InMemoryNoteRepo()
    fresh_idem = InMemoryIdempotencyStore()

    app.dependency_overrides[get_repo] = lambda: fresh_repo
    app.dependency_overrides[get_idempotency_store] = lambda: fresh_idem

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
