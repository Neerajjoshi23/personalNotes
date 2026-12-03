# file: app/idempotency.py
import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass
from typing import Any

from app.errors import Unprocessable

KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
DEFAULT_TTL_SECONDS = 24 * 60 * 60  # 24 hours


def validate_idempotency_key(raw_key: str) -> str:
    key = raw_key.strip()
    if not KEY_PATTERN.match(key):
        raise Unprocessable("Idempotency-Key must be 1-128 chars of [A-Za-z0-9._:-]")
    return key


def hash_request(method: str, path: str, payload: dict[str, Any]) -> str:
    # sort_keys=True ensures {"a": 1, "b": 2} and {"b": 2, "a": 1} produce the exact same hash
    canonical = json.dumps(
        {"method": method.upper(), "path": path, "body": payload},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IdempotencyRecord:
    fingerprint: str
    status_code: int
    body: dict[str, Any]
    location: str | None
    expires_at: float


class InMemoryIdempotencyStore:
    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._records: dict[str, IdempotencyRecord] = {}
        self._lock = threading.Lock()

    def find(self, key: str) -> IdempotencyRecord | None:
        now = time.monotonic()
        with self._lock:
            rec = self._records.get(key)
            if rec is None:
                return None
            if rec.expires_at <= now:
                del self._records[key]
                return None
            return rec

    def save(
        self,
        key: str,
        fingerprint: str,
        status_code: int,
        body: dict[str, Any],
        location: str | None = None,
    ) -> None:
        rec = IdempotencyRecord(
            fingerprint=fingerprint,
            status_code=status_code,
            body=body,
            location=location,
            expires_at=time.monotonic() + self._ttl,
        )
        with self._lock:
            # setdefault avoids overwriting if two identical requests raced
            self._records.setdefault(key, rec)
