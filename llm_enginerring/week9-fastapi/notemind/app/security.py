# file: app/security.py
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.config import Settings

_password_hash = PasswordHash.recommended()

# A real hash of a random string, used when the email doesn't exist (section 4, dropdown 2).
_DUMMY_HASH = _password_hash.hash("not-a-real-password-just-for-timing")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    """True only for a correct password. A missing or malformed hash is just 'no', never a crash."""
    try:
        return _password_hash.verify(password, hashed or _DUMMY_HASH)
    except Exception:
        return False
def create_access_token(user_id: UUID, settings: Settings) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")


def decode_access_token(token: str, settings: Settings) -> UUID:
    """Return the user id, or raise jwt.InvalidTokenError / ValueError for any bad token."""
    payload = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],                       # pinned: never trust the token's own "alg"
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["exp", "iat", "sub"]},
    )
    return UUID(payload["sub"])       