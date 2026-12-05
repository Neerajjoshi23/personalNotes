# file: app/deps.py
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.config import Settings, get_settings
from app.db import Session, get_db
from app.idempotency import InMemoryIdempotencyStore
from app.services.notes import NoteService


@lru_cache
def get_idempotency_store() -> InMemoryIdempotencyStore:
    # ONE permanent store instance locked to the process lifespan module-space
    return InMemoryIdempotencyStore()

# Type aliases using Annotated keeps your endpoint code ultra-clean
SettingsDep = Annotated[Settings, Depends(get_settings)]
IdempotencyStoreDep = Annotated[InMemoryIdempotencyStore, Depends(get_idempotency_store)]
db_session_dep = Annotated[Session, Depends(get_db)]
def get_note_service(db: db_session_dep, settings: SettingsDep) -> NoteService:
    # Cheaply built per incoming request, pulling from pre-loaded settings
    return NoteService(db, settings.max_notes)


# This is the master dependency injection token for your routers
NoteServiceDep = Annotated[NoteService, Depends(get_note_service)]
