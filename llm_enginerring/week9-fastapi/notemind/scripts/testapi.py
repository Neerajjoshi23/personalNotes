# file: scripts/testapi.py
import asyncio
import uuid
import httpx

BASE_URL = "http://127.0.0.1:8000"
PASSWORD = "correct horse battery"


async def register_and_login(client: httpx.AsyncClient, email: str) -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    r = await client.post("/api/v1/auth/token", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200, f"Login failed for {email}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def run_tests() -> None:
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=15.0) as client:
        # Fresh unique users per run so max_notes=5 and login throttle never collide across runs
        run_id = uuid.uuid4().hex[:8]
        asha_email = f"asha-{run_id}@example.com"
        ravi_email = f"ravi-{run_id}@example.com"

        print("=== 0. AUTHENTICATION SETUP ===")
        asha_h = await register_and_login(client, asha_email)
        ravi_h = await register_and_login(client, ravi_email)
        me = await client.get("/api/v1/auth/me", headers=asha_h)
        print(f"0a. GET /api/v1/auth/me: {me.status_code} (Expect 200) -> {me.json()['email']}")
        unauth = await client.get("/api/v1/notes")
        print(f"0b. GET /api/v1/notes (No Token): {unauth.status_code} (Expect 401)")

        print("\n=== 1. CRUD & OPTIMISTIC LOCKING (ETag / If-Match) ===")
        create_res = await client.post(
            "/api/v1/notes",
            json={"title": "Groceries", "body": "milk, eggs, oats", "tags": ["Food", "home"]},
            headers=asha_h,
        )
        print(f"1a. POST /api/v1/notes: {create_res.status_code} (Expect 201)")
        note = create_res.json()
        note_id = note["id"]
        note_url = f"/api/v1/notes/{note_id}"
        print(f"    Location: {create_res.headers.get('location')} | ETag: {create_res.headers.get('etag')}")

        get_res = await client.get(note_url, headers=asha_h)
        etag_v1 = get_res.headers.get("etag")
        print(f"1b. GET {note_url}: {get_res.status_code} (Expect 200) | ETag: {etag_v1} (Expect '\"1\"')")

        # PATCH without If-Match -> 428
        patch_no_hdr = await client.patch(note_url, json={"pinned": True}, headers=asha_h)
        print(f"1c. PATCH (Missing If-Match): {patch_no_hdr.status_code} (Expect 428)")

        # PATCH with valid If-Match: "1" -> 200 + ETag: "2"
        patch_ok = await client.patch(
            note_url,
            json={"pinned": True},
            headers={**asha_h, "If-Match": etag_v1},
        )
        etag_v2 = patch_ok.headers.get("etag")
        print(f"1d. PATCH (Valid If-Match {etag_v1}): {patch_ok.status_code} (Expect 200) | New ETag: {etag_v2}")

        # PATCH with stale If-Match: "1" -> 412
        patch_stale = await client.patch(
            note_url,
            json={"body": "overwritten"},
            headers={**asha_h, "If-Match": etag_v1},
        )
        print(f"1e. PATCH (Stale If-Match {etag_v1}): {patch_stale.status_code} (Expect 412)")

        # List + Filter
        list_res = await client.get("/api/v1/notes?limit=10&tag=food", headers=asha_h)
        print(f"1f. GET /api/v1/notes?tag=food: {list_res.status_code} (Expect 200) | Count: {len(list_res.json()['items'])}")

        # Delete (missing If-Match -> 428, stale -> 412, valid -> 204) + Verify 404
        del_no_hdr = await client.delete(note_url, headers=asha_h)
        print(f"1g. DELETE (Missing If-Match): {del_no_hdr.status_code} (Expect 428)")
        del_stale = await client.delete(note_url, headers={**asha_h, "If-Match": etag_v1})
        print(f"1h. DELETE (Stale If-Match {etag_v1}): {del_stale.status_code} (Expect 412)")
        del_res = await client.delete(note_url, headers={**asha_h, "If-Match": etag_v2})
        print(f"1i. DELETE (Valid If-Match {etag_v2}): {del_res.status_code} (Expect 204)")
        verify_del = await client.get(note_url, headers=asha_h)
        print(f"1j. GET deleted note: {verify_del.status_code} (Expect 404)")

        print("\n=== 2. QUERY VALIDATION ===")
        sort_ok = await client.get("/api/v1/notes?sort=created", headers=asha_h)
        print(f"2a. GET ?sort=created: {sort_ok.status_code} (Expect 200)")
        sort_bad = await client.get("/api/v1/notes?sort=title", headers=asha_h)
        print(f"2b. GET ?sort=title: {sort_bad.status_code} (Expect 422)")

        print("\n=== 3. FILE UPLOAD TESTS ===")
        up_md = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("plan.md", b"# Sprint Plan\nFinish concurrency.", "text/markdown")},
            data={"tags": "Work, backend"},
            headers=asha_h,
        )
        print(f"3a. Upload valid .md: {up_md.status_code} (Expect 201) -> title='{up_md.json()['title']}'")

        up_trav = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("../../etc/meeting-notes.txt", b"Plain text note.", "text/plain")},
            headers=asha_h,
        )
        print(f"3b. Upload path traversal filename: {up_trav.status_code} (Expect 201) -> title='{up_trav.json()['title']}'")

        up_exe = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
            headers=asha_h,
        )
        print(f"3c. Upload .exe: {up_exe.status_code} (Expect 422)")

        up_bin = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("fake.md", b"\x89PNG\x00\x00", "text/markdown")},
            headers=asha_h,
        )
        print(f"3d. Upload binary .md: {up_bin.status_code} (Expect 422)")

        up_big = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("big.txt", b"a" * 1_500_000, "text/plain")},
            headers=asha_h,
        )
        print(f"3e. Upload 1.5MB file: {up_big.status_code} (Expect 413)")

        print("\n=== 4. IDEMPOTENCY TESTS ===")
        idem_key = f"test-idem-{uuid.uuid4().hex[:8]}"
        idem_h = {**asha_h, "Idempotency-Key": idem_key}

        id_1 = await client.post("/api/v1/notes", json={"title": "Idempotent Note"}, headers=idem_h)
        print(f"4a. First POST (key={idem_key}): {id_1.status_code} (Expect 201)")

        id_2 = await client.post("/api/v1/notes", json={"title": "Idempotent Note"}, headers=idem_h)
        print(
            f"4b. Replay POST: {id_2.status_code} (Expect 200/201) | "
            f"Replayed Header: {id_2.headers.get('idempotent-replayed')} | "
            f"Same ID: {id_1.json()['id'] == id_2.json()['id']}"
        )

        id_3 = await client.post("/api/v1/notes", json={"title": "Different Payload"}, headers=idem_h)
        print(f"4c. Reused key + different body: {id_3.status_code} (Expect 422)")

        print("\n=== 5. CORS PREFLIGHT TESTS ===")
        cors_ok = await client.options(
            "/api/v1/notes",
            headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "PATCH"},
        )
        print(f"5a. Allowed Origin: {cors_ok.status_code} (Expect 200) -> {cors_ok.headers.get('access-control-allow-origin')}")

        cors_bad = await client.options(
            "/api/v1/notes",
            headers={"Origin": "https://evil.com", "Access-Control-Request-Method": "PATCH"},
        )
        print(f"5b. Disallowed Origin: {cors_bad.status_code} (Expect 400)")

        print("\n=== 6. IDOR & LOGIN THROTTLE TESTS ===")
        priv = await client.post("/api/v1/notes", json={"title": "Asha Secret"}, headers=asha_h)
        priv_id = priv.json()["id"]
        priv_url = f"/api/v1/notes/{priv_id}"

        idor_get = await client.get(priv_url, headers=ravi_h)
        print(f"6a. IDOR GET by Ravi: {idor_get.status_code} (Expect 404)")

        # Include If-Match so it passes header check and proves DB query is owner-scoped
        idor_patch = await client.patch(priv_url, json={"title": "Hacked"}, headers={**ravi_h, "If-Match": '"1"'})
        print(f"6b. IDOR PATCH by Ravi: {idor_patch.status_code} (Expect 404)")

        idor_del = await client.delete(priv_url, headers={**ravi_h, "If-Match": '"1"'})
        print(f"6c. IDOR DELETE by Ravi: {idor_del.status_code} (Expect 404)")

        victim_email = f"victim-{run_id}@example.com"
        for i in range(1, 6):
            res = await client.post("/api/v1/auth/token", data={"username": victim_email, "password": "wrong-password-123"})
            print(f"6d. Failed login #{i}: {res.status_code} (Expect 401)")

        throttled = await client.post("/api/v1/auth/token", data={"username": victim_email, "password": "wrong-password-123"})
        print(f"6e. Failed login #6 (Throttled): {throttled.status_code} (Expect 429) | Retry-After: {throttled.headers.get('retry-after')}s")


if __name__ == "__main__":
    asyncio.run(run_tests())
