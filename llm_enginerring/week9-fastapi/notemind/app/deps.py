# file: app/deps.py
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import UUID

from app.config import Settings, get_settings
from app.db import Session, get_db
from app.errors import Unauthorized
from app.idempotency import InMemoryIdempotencyStore
from app.models import User
from app.ratelimit import LoginThrottle
from app.security import decode_access_token
from app.services.notes import NoteService
from app.services.users import UserService

# tokenUrl tells /docs where to log in; the scheme itself reads the Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")
@lru_cache
def get_idempotency_store() -> InMemoryIdempotencyStore:
    # ONE permanent store instance locked to the process lifespan module-space
    return InMemoryIdempotencyStore()

# Type aliases using Annotated keeps your endpoint code ultra-clean
SettingsDep = Annotated[Settings, Depends(get_settings)]
IdempotencyStoreDep = Annotated[InMemoryIdempotencyStore, Depends(get_idempotency_store)]
db_session_dep = Annotated[Session, Depends(get_db)]
def get_user_service(db: db_session_dep):
    return UserService(db)

def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: db_session_dep, settings: SettingsDep
) -> User:
    try:
        user_id = decode_access_token(token, settings)
    except (jwt.InvalidTokenError, ValueError):
        raise Unauthorized("invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise Unauthorized("invalid or expired token")   # same message: don't explain why
    return user
__login_throttle =LoginThrottle(limit=get_settings().login_throttle_limit, window=get_settings().login_throttle_window)  # ONE permanent limiter instance locked to the process lifespan module-space
def get_rate_limiter() -> LoginThrottle:
    # ONE permanent limiter instance locked to the process lifespan module-space
    return __login_throttle
LoginThrottleDep = Annotated[LoginThrottle, Depends(get_rate_limiter)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
def get_note_service(db: db_session_dep, settings: SettingsDep, user: CurrentUserDep) -> NoteService:
    # Cheaply built per incoming request, pulling from pre-loaded settings
    return NoteService(db, settings.max_notes, user.id)
# This is the master dependency injection token for your routers
NoteServiceDep = Annotated[NoteService, Depends(get_note_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
