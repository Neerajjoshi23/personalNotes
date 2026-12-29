# file: app/idempotency.py
import hashlib
import json
import re
from typing import Any

from app.errors import Unprocessable

KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")


def validate_idempotency_key(raw_key: str) -> str:
    key = raw_key.strip()
    if not KEY_PATTERN.match(key):
        raise Unprocessable("Idempotency-Key must be 1-100 chars of [A-Za-z0-9._:-]")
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


