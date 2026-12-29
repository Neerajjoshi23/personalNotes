# file: scripts/test_api.py
import asyncio  # noqa: I001

import httpx
import uuid
BASE_URL = "http://127.0.0.1:8000"


async def run_tests():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=5.0) as client:
        # 0. Register & log in so all requests below have a valid owner token
        email = f"test_{uuid.uuid4().hex[:6]}@example.com"
        password = "correct horse battery"
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        r_token = await client.post("/api/v1/auth/token", data={"username": email, "password": password})
        r_token.raise_for_status()
        client.headers["Authorization"] = f"Bearer {r_token.json()['access_token']}"

        print("=== RUNNING API ENDPOINT TESTS ===\n")

        # 1. POST - Create a new note first
        print("1. Testing POST /api/v1/notes")
        create_payload = {
            "title": "Groceries",
            "body": "milk, eggs, oats",
            "tags": ["Food", "home"],
            "pinned": False,
        }
        r_post = await client.post("/api/v1/notes", json=create_payload)
        print(f"Status: {r_post.status_code} (Expect 201 Created)")
        print(f"Location Header: {r_post.headers.get('Location')}")
        print(f"Body: {r_post.text}\n")

        if r_post.status_code != 201:
            print("Aborting remaining tests because note creation failed.")
            return

        note_data = r_post.json()
        note_id = note_data["id"]
        print(f"--> Successfully captured active Note ID: {note_id}\n")

        # 2. GET Single Note
        print(f"2. Testing GET /api/v1/notes/{note_id}")
        r_get = await client.get(f"/api/v1/notes/{note_id}")
        print(f"Status: {r_get.status_code}")
        print(f"Body: {r_get.text}\n")

        # 3. GET List with Query Filters
        print("3. Testing GET /api/v1/notes?limit=10&tag=food")
        r_list = await client.get("/api/v1/notes", params={"limit": 10, "offset": 0, "tag": "food"})
        print(f"Status: {r_list.status_code}")
        print(f"Body: {r_list.text}\n")

        # 4. PATCH Partial Update
        print(f"4. Testing PATCH /api/v1/notes/{note_id}")
        patch_payload = {"title": "Supermarket List"}
        r_patch = await client.patch(f"/api/v1/notes/{note_id}", json=patch_payload)
        print(f"Status: {r_patch.status_code}")
        print(f"Body: {r_patch.text}\n")

        # 5. DELETE Note
        print(f"5. Testing DELETE /api/v1/notes/{note_id}")
        r_delete = await client.delete(f"/api/v1/notes/{note_id}")
        print(f"Status: {r_delete.status_code} (Expect 204 No Content)\n")

        # 6. GET Again to verify deletion (Should return 404)
        print(f"6. Verifying Deletion: GET /api/v1/notes/{note_id}")
        r_verify = await client.get(f"/api/v1/notes/{note_id}")
        print(f"Status: {r_verify.status_code} (Expect 404 Not Found)")
        print(f"Body: {r_verify.text}\n")

        # 8a. GET List with valid sort parameter
        print("8a. Testing GET /api/v1/notes?sort=created")
        r_sort_valid = await client.get("/api/v1/notes", params={"sort": "created"})
        print(f"Status: {r_sort_valid.status_code} (Expect 200 OK)")
        print(f"Body: {r_sort_valid.text}\n")

        # 8b. GET List with invalid sort parameter (Perimeter Check)
        print("8b. Testing GET /api/v1/notes?sort=title")
        r_sort_invalid = await client.get("/api/v1/notes", params={"sort": "title"})
        print(f"Status: {r_sort_invalid.status_code} (Expect 422 Unprocessable Entity)")
        print(f"Body: {r_sort_invalid.text}\n")

        # =========================================================
        # TOPIC 5: FILE UPLOAD TESTS
        # =========================================================
        print("=== RUNNING FILE UPLOAD TESTS ===\n")

        # 9a. Happy Path: .md file with '# Heading' + form tags
        print("9a. Testing POST /api/v1/notes/upload (Valid .md with heading)")
        md_content = b"# Sprint Plan\nFinish middleware, uploads, and idempotency."
        r_up_ok = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("sprint.md", md_content, "text/markdown")},
            data={"tags": "Work, Backend"},
        )
        print(f"Status: {r_up_ok.status_code} (Expect 201 Created)")
        print(f"Location: {r_up_ok.headers.get('Location')}")
        print(f"Body: {r_up_ok.text}\n")

        # 9b. Path Traversal Defense + Fallback Title (No '# Heading')
        print("9b. Testing POST /api/v1/notes/upload (Path traversal filename fallback)")
        txt_content = b"Plain text note with no markdown heading."
        r_up_stem = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("../../etc/meeting-notes.txt", txt_content, "text/plain")},
        )
        print(f"Status: {r_up_stem.status_code} (Expect 201 Created — title should be 'meeting-notes')")
        print(f"Body: {r_up_stem.text}\n")

        # 9c. Invalid Extension (.exe / .pdf) -> Expect 422
        print("9c. Testing POST /api/v1/notes/upload (Invalid extension .exe)")
        r_up_ext = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("malware.exe", b"echo hello", "application/octet-stream")},
        )
        print(f"Status: {r_up_ext.status_code} (Expect 422 Unprocessable Entity)")
        print(f"Body: {r_up_ext.text}\n")

        # 9d. Binary Spoofing (PNG/NUL bytes renamed to .md) -> Expect 422
        print("9d. Testing POST /api/v1/notes/upload (NUL byte binary spoofed as .md)")
        fake_md = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        r_up_bin = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("photo.md", fake_md, "text/markdown")},
        )
        print(f"Status: {r_up_bin.status_code} (Expect 422 Unprocessable Entity)")
        print(f"Body: {r_up_bin.text}\n")

        # 9e. Oversized File (> max_upload_bytes) -> Expect 413
        print("9e. Testing POST /api/v1/notes/upload (Oversized 1.5 MB payload)")
        big_file = b"# Huge Note\n" + (b"A" * 1_500_000)
        r_up_big = await client.post(
            "/api/v1/notes/upload",
            files={"file": ("huge.md", big_file, "text/markdown")},
        )
        print(f"Status: {r_up_big.status_code} (Expect 413 Payload Too Large)")
        print(f"Body: {r_up_big.text}\n")
        
                # =========================================================
        # TOPIC 6: IDEMPOTENCY KEY TESTS
        # =========================================================

        print("=== RUNNING IDEMPOTENCY TESTS ===\n")
        idem_key = f"test-idem-{uuid.uuid4().hex[:8]}"
        idem_payload = {
            "title": "Idempotent Note",
            "body": "Created once, replayed safely.",
            "tags": ["idem"],
            "pinned": False,
        }

        # 10a. First request with Idempotency-Key -> Expect 201 Created, no replay header
        print(f"10a. Testing POST /api/v1/notes (First request with key={idem_key})")
        r_idem_1 = await client.post(
            "/api/v1/notes",
            json=idem_payload,
            headers={"Idempotency-Key": idem_key},
        )
        print(f"Status: {r_idem_1.status_code} (Expect 201 Created)")
        print(f"Idempotent-Replayed: {r_idem_1.headers.get('Idempotent-Replayed')} (Expect None)")
        print(f"Body: {r_idem_1.text}\n")

        # 10b. Exact retry with same Idempotency-Key & payload -> Expect 201 + same ID + Idempotent-Replayed: true
        print(f"10b. Testing POST /api/v1/notes (Retry with same key & payload)")
        r_idem_2 = await client.post(
            "/api/v1/notes",
            json=idem_payload,
            headers={"Idempotency-Key": idem_key},
        )
        print(f"Status: {r_idem_2.status_code} (Expect 201 Created)")
        print(f"Idempotent-Replayed: {r_idem_2.headers.get('Idempotent-Replayed')} (Expect 'true')")
        print(f"Same Note ID?: {r_idem_1.json().get('id') == r_idem_2.json().get('id')} (Expect True)")
        print(f"Body: {r_idem_2.text}\n")

        # 10c. Conflicting retry (same key, DIFFERENT body) -> Expect 422 Unprocessable
        print(f"10c. Testing POST /api/v1/notes (Same key, different payload)")
        conflict_payload = {**idem_payload, "title": "Changed Title"}
        r_idem_conflict = await client.post(
            "/api/v1/notes",
            json=conflict_payload,
            headers={"Idempotency-Key": idem_key},
        )
        print(f"Status: {r_idem_conflict.status_code} (Expect 422 Unprocessable Entity)")
        print(f"Body: {r_idem_conflict.text}\n")

        # =========================================================
        # TOPIC 7: CORS PREFLIGHT TESTS
        # =========================================================
        print("=== RUNNING CORS PREFLIGHT TESTS ===\n")

        # 11a. Allowed Origin (http://localhost:3000) -> Expect 200 OK + Allow-Origin header
        print("11a. Testing OPTIONS /api/v1/notes (Allowed Origin: http://localhost:3000)")
        r_cors_ok = await client.options(
            "/api/v1/notes",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Idempotency-Key",
            },
        )
        print(f"Status: {r_cors_ok.status_code} (Expect 200 OK)")
        print(f"Allow-Origin: {r_cors_ok.headers.get('Access-Control-Allow-Origin')} (Expect 'http://localhost:3000')")
        print(f"Expose-Headers: {r_cors_ok.headers.get('Access-Control-Expose-Headers')}\n")

        # 11b. Disallowed Origin (https://evil.com) -> Expect 400 Bad Request + No Allow-Origin header
        print("11b. Testing OPTIONS /api/v1/notes (Disallowed Origin: https://evil.com)")
        r_cors_bad = await client.options(
            "/api/v1/notes",
            headers={"Origin": "https://evil.com",
            "Access-Control-Request-Method": "POST",
            },
            )
        print(f"Status: {r_cors_bad.status_code} (Expect 400 Bad Request)")
        print(f"Allow-Origin: {r_cors_bad.headers.get('Access-Control-Allow-Origin')} (Expect None)\n")

        print("\n=== RUNNING IDOR & LOGIN THROTTLE TESTS ===")

        # 1. Create User A (Asha) & get her token
        asha_email = f"asha-{uuid.uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        await client.post("/api/v1/auth/register", json={"email": asha_email, "password": password})
        asha_login = await client.post(
            "/api/v1/auth/token",
            data={"username": asha_email, "password": password},
        )
        asha_headers = {"Authorization": f"Bearer {asha_login.json()['access_token']}"}

        # Asha creates a private note
        asha_note_res = await client.post(
            "/api/v1/notes",
            headers=asha_headers,
            json={"title": "Asha Secret", "body": "Only Asha should read this", "tags": ["private"]},
        )
        asha_note_id = asha_note_res.json()["id"]
        print(f"12a. Asha created private note: {asha_note_id} (Status: {asha_note_res.status_code})")

        # 2. Create User B (Ravi) & get his token
        ravi_email = f"ravi-{uuid.uuid4().hex[:8]}@example.com"
        await client.post("/api/v1/auth/register", json={"email": ravi_email, "password": password})
        ravi_login = await client.post(
            "/api/v1/auth/token",
            data={"username": ravi_email, "password": password},
        )
        ravi_headers = {"Authorization": f"Bearer {ravi_login.json()['access_token']}"}

        # 3. IDOR checks: Ravi tries to read, update, and delete Asha's note
        idor_get  = await client.get(f"/api/v1/notes/{asha_note_id}", headers=ravi_headers)
        print(f"12b. IDOR GET by Ravi: {idor_get.status_code} (Expect 404 Not Found)")

        idor_patch = await client.patch(
            f"/api/v1/notes/{asha_note_id}",
            headers=ravi_headers,
            json={"title": "Hacked by Ravi"},
        )
        print(f"12c. IDOR PATCH by Ravi: {idor_patch.status_code} (Expect 404 Not Found)")

        idor_delete = await client.delete(f"/api/v1/notes/{asha_note_id}", headers=ravi_headers)
        print(f"12d. IDOR DELETE by Ravi: {idor_delete.status_code} (Expect 404 Not Found)")

        # 4. Topic 8: Login Throttle (5 bad logins allowed -> 6th returns 429)
        throttle_email = f"victim-{uuid.uuid4().hex[:8]}@example.com"
        for attempt in range(1, 6):
            res =  await client.post(
                "/api/v1/auth/token",
                data={"username": throttle_email, "password": "WrongPassword!"},
            )
            print(f"13a. Failed login #{attempt}: {res.status_code} (Expect 401)")

        blocked = await client.post(
            "/api/v1/auth/token",
            data={"username": throttle_email, "password": "WrongPassword!"},
        )
        print(f"13b. Failed login #6 (Throttled): {blocked.status_code} (Expect 429 Too Many Requests)")
        print(f"     Retry-After Header: {blocked.headers.get('Retry-After')} (Expect seconds > 0)")

                
if __name__ == "__main__":
    asyncio.run(run_tests())
