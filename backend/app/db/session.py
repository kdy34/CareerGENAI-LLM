"""Database engine and per-request sessions.

Serverless functions must not hold a client-side pool, so the engine uses NullPool and relies on
the provider's connection pooler (Supabase transaction pooler, port 6543). psycopg's prepared
statements are disabled because transaction-mode poolers do not support them.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def build_engine(url: str) -> Engine:
    kwargs: dict[str, Any] = {}
    if url.startswith("postgresql"):
        kwargs["poolclass"] = NullPool
        kwargs["connect_args"] = {"prepare_threshold": None, "connect_timeout": 10}
    return create_engine(url, **kwargs)


@lru_cache
def get_engine() -> Engine:
    return build_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
