"""Data access. Every read filters out expired rows."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.models import Analysis, RateLimitBucket, utcnow


def add_analysis(session: Session, analysis: Analysis) -> Analysis:
    session.add(analysis)
    session.commit()
    return analysis


def get_active_analysis(session: Session, analysis_id: uuid.UUID) -> Analysis | None:
    stmt = select(Analysis).where(Analysis.id == analysis_id, Analysis.expires_at > utcnow())
    return session.execute(stmt).scalar_one_or_none()


def delete_analysis(session: Session, analysis: Analysis) -> None:
    session.delete(analysis)
    session.commit()


def purge_expired(session: Session, bucket_max_age: timedelta) -> tuple[int, int]:
    now = utcnow()
    analyses = cast(
        CursorResult[Any], session.execute(delete(Analysis).where(Analysis.expires_at <= now))
    ).rowcount
    buckets = cast(
        CursorResult[Any],
        session.execute(
            delete(RateLimitBucket).where(RateLimitBucket.window_start < now - bucket_max_age)
        ),
    ).rowcount
    session.commit()
    return int(analyses or 0), int(buckets or 0)


def increment_bucket(session: Session, key: str, window_start: datetime) -> int:
    """Atomically increment a fixed-window counter and return the new count."""
    dialect = session.get_bind().dialect.name
    insert = pg_insert if dialect == "postgresql" else sqlite_insert
    base = insert(RateLimitBucket).values(key=key, window_start=window_start, count=1)
    stmt = base.on_conflict_do_update(
        index_elements=[RateLimitBucket.key, RateLimitBucket.window_start],
        set_={"count": RateLimitBucket.count + 1},
    ).returning(RateLimitBucket.count)
    count = session.execute(stmt).scalar_one()
    session.commit()
    return int(count)


def new_analysis_id() -> uuid.UUID:
    return uuid.uuid4()
