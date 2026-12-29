# file: scripts/lost_update.py
"""Two 'tabs' load the same note, then both save. Without versions, one edit is silently lost."""
import httpx
from race_common import BASE, token_for

h = {"Authorization": f"Bearer {token_for('tabs@example.com')}"}
with httpx.Client(base_url=BASE, headers=h) as c:
    note = c.post("/api/v1/notes", json={"title": "Shopping", "body": "milk"}).json()
    url = f"/api/v1/notes/{note['id']}"

    tab_a = c.get(url)   # both tabs load version 1
    tab_b = c.get(url)

    r_b = c.patch(url, json={"body": "milk, eggs"}, headers={"If-Match": tab_b.headers["etag"]})
    r_a = c.patch(url, json={"body": "milk, bread"}, headers={"If-Match": tab_a.headers["etag"]})

    print("tab B save:", r_b.status_code)   # 200
    print("tab A save:", r_a.status_code, r_a.json().get("detail"))   # 412
    print("final body:", c.get(url).json()["body"])                  # "milk, eggs": nothing lost
