# file: app/db.py
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """One engine (and one connection pool) per process."""
    s = get_settings()
    return create_engine(
        s.database_url,
        echo=s.db_echo,        # print SQL when debugging
        pool_size=5,
        max_overflow=5,
        pool_timeout=10,
        pool_pre_ping=True,
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    # expire_on_commit=False: objects keep their values after commit, so we can still
    # build the response from them without another query
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One session per request. Closing it returns the connection and rolls back uncommitted work."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
