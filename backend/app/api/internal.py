"""Cron-only endpoints. Vercel Cron sends `Authorization: Bearer $CRON_SECRET`."""

from __future__ import annotations

import hmac
import logging
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db import repository
from app.db.session import get_session
from app.schemas.api import PurgeOut

router = APIRouter(prefix="/internal", tags=["internal"], include_in_schema=False)
logger = logging.getLogger(__name__)


@router.get("/purge-expired", response_model=PurgeOut)
def purge_expired(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> PurgeOut:
    secret = settings.cron_secret.get_secret_value() if settings.cron_secret else None
    if (
        not secret
        or not authorization
        or not hmac.compare_digest(authorization.encode(), f"Bearer {secret}".encode())
    ):
        raise AppError(401, "unauthorized", "Unauthorized")
    analyses, buckets = repository.purge_expired(session, bucket_max_age=timedelta(days=2))
    logger.info("purge_completed", extra={"deleted_analyses": analyses, "deleted_buckets": buckets})
    return PurgeOut(deleted_analyses=analyses, deleted_buckets=buckets)
