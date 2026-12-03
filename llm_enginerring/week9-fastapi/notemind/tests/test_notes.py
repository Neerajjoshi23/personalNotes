# file: tests/test_notes.py
from httpx import AsyncClient


async def test_create_get_patch_delete_lifecycle(client: AsyncClient) -> None:
    # 1. POST -> 201 Created
    r_post = await client.post(
        "/api/v1/notes",
        json={"title": "Groceries", "body": "milk, eggs", "tags": ["Food", "home"]},
    )
    assert r_post.status_code == 201
    data = r_post.json()
    note_id = data["id"]
    assert r_post.headers["Location"] == f"/api/v1/notes/{note_id}"
    assert data["tags"] == ["food", "home"]  # normalized lowercase

    # 2. GET -> 200 OK
    r_get = await client.get(f"/api/v1/notes/{note_id}")
    assert r_get.status_code == 200
    assert r_get.json()["title"] == "Groceries"

    # 3. PATCH -> 200 OK
    r_patch = await client.patch(f"/api/v1/notes/{note_id}", json={"title": "Supermarket"})
    assert r_patch.status_code == 200
    assert r_patch.json()["title"] == "Supermarket"

    # 4. DELETE -> 204 No Content, then 404
    r_del = await client.delete(f"/api/v1/notes/{note_id}")
    assert r_del.status_code == 204

    r_missing = await client.get(f"/api/v1/notes/{note_id}")
    assert r_missing.status_code == 404


async def test_upload_markdown_and_security_guards(client: AsyncClient) -> None:
    # Valid .md with heading
    r_ok = await client.post(
        "/api/v1/notes/upload",
        files={"file": ("sprint.md", b"# Sprint Plan\nFinish tests.", "text/markdown")},
        data={"tags": "Work, Backend"},
    )
    assert r_ok.status_code == 201
    assert r_ok.json()["title"] == "Sprint Plan"
    assert r_ok.json()["tags"] == ["backend", "work"]

    # Path traversal filename fallback
    r_stem = await client.post(
        "/api/v1/notes/upload",
        files={"file": ("../../etc/meeting.txt", b"Plain body", "text/plain")},
    )
    assert r_stem.status_code == 201
    assert r_stem.json()["title"] == "meeting"

    # Invalid extension -> 422
    r_ext = await client.post(
        "/api/v1/notes/upload",
        files={"file": ("virus.exe", b"echo hi", "application/octet-stream")},
    )
    assert r_ext.status_code == 422

    # NUL byte binary spoof -> 422
    r_bin = await client.post(
        "/api/v1/notes/upload",
        files={"file": ("fake.md", b"\x89PNG\x00\x00", "text/markdown")},
    )
    assert r_bin.status_code == 422


async def test_idempotency_replay_and_conflict(client: AsyncClient) -> None:
    payload = {"title": "Idem Note", "body": "Safe retry"}
    headers = {"Idempotency-Key": "key-123"}

    r1 = await client.post("/api/v1/notes", json=payload, headers=headers)
    assert r1.status_code == 201
    assert "Idempotent-Replayed" not in r1.headers

    # Exact retry -> same ID + replay header
    r2 = await client.post("/api/v1/notes", json=payload, headers=headers)
    assert r2.status_code == 201
    assert r2.headers["Idempotent-Replayed"] == "true"
    assert r2.json()["id"] == r1.json()["id"]

    # Conflicting body -> 422
    r3 = await client.post("/api/v1/notes", json={"title": "Different", "body": "Safe retry"}, headers=headers)
    assert r3.status_code == 422


async def test_cors_preflight(client: AsyncClient) -> None:
    r_ok = await client.options(
        "/api/v1/notes",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, Idempotency-Key",
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"

    r_bad = await client.options(
        "/api/v1/notes",
        headers={"Origin": "https://evil.com", "Access-Control-Request-Method": "POST"},
    )
    assert r_bad.status_code == 400
    assert "Access-Control-Allow-Origin" not in r_bad.headers
