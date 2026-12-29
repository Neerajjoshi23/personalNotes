# file: scripts/race_limit.py
"""One user fires 10 creates at the same moment. With max_notes=5, at most 5 may succeed."""
import asyncio

import httpx
from race_common import BASE, token_for


async def main() -> None:
    h = {"Authorization": f"Bearer {token_for('racesdrdsd3@example.com')}"}
    async with httpx.AsyncClient(base_url=BASE, headers=h, timeout=30) as c:
        print("Firing 10 creates at once...")
        rs = await asyncio.gather(*[c.post("/api/v1/notes", json={"title": f"race {i}"}) for i in range(10)])
        codes = sorted(r.status_code for r in rs)
        print(codes, "->", codes.count(201), "created")


asyncio.run(main())
