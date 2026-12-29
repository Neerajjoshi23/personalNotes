# file: scripts/race_common.py
"""Shared helpers for the race scripts: log in once, then fire requests together."""
import httpx

BASE = "http://127.0.0.1:8000"


def token_for(email: str, password: str = "correct horse battery") -> str:
    with httpx.Client(base_url=BASE) as c:
        c.post("/api/v1/auth/register", json={"email": email, "password": password})   # 201 or 409, both fine
        r = c.post("/api/v1/auth/token", data={"username": email, "password": password})
        r.raise_for_status()
        return r.json()["access_token"]
