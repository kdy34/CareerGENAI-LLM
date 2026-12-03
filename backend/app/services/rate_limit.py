"""Shared-state rate limiting for AI endpoints (works across serverless instances)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import utcnow
from app.db.repository import increment_bucket


@dataclass(frozen=True)
class Limits:
    per_hour: int
    per_day_global: int


def _hour_start(now: datetime) -> datetime:
    return now.replace(minute=0, second=0, microsecond=0)


def _day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def enforce(session: Session, ip_hash: str, limits: Limits, now: datetime | None = None) -> None:
    """Count this request; raise 429 if the visitor or the global daily budget is exhausted.

    The per-visitor bucket is checked first so one visitor cannot drain the global budget
    with rejected requests.
    """
    now = now or utcnow()
    hour = _hour_start(now)
    used = increment_bucket(session, f"ip:{ip_hash}", hour)
    if used > limits.per_hour:
        retry_after = int((hour + timedelta(hours=1) - now).total_seconds()) + 1
        raise AppError(
            429,
            "rate_limited",
            f"You've reached the limit of {limits.per_hour} analyses per hour. "
            f"Please try again in about {max(1, retry_after // 60)} minutes.",
            headers={"Retry-After": str(retry_after)},
        )

    day = _day_start(now)
    used_today = increment_bucket(session, "global", day)
    if used_today > limits.per_day_global:
        retry_after = int((day + timedelta(days=1) - now).total_seconds()) + 1
        raise AppError(
            429,
            "daily_budget",
            "CareerGENAI has reached today's analysis budget. Please come back tomorrow.",
            headers={"Retry-After": str(retry_after)},
        )
