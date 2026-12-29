# file: scripts/race_idem.py
"""5 identical requests with the SAME Idempotency-Key at the same moment -> exactly one note."""
import asyncio
import uuid

import httpx

from race_common import BASE, token_for


async def main() -> None:
    h = {"Authorization": f"Bearer {token_for('idesasam@example.com')}", "Idempotency-Key": str(uuid.uuid4())}
    async with httpx.AsyncClient(base_url=BASE, headers=h, timeout=30) as c:
        rs = await asyncio.gather(*[c.post("/api/v1/notes", json={"title": "pay rent"}) for _ in range(5)])
        print(sorted(r.status_code for r in rs), "ids:", {r.json()["id"] for r in rs})


asyncio.run(main())
