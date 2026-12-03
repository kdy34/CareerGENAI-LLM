from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, Settings, get_settings
from app.db.session import get_session
from app.schemas.api import HealthOut

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthOut)
def health(
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthOut:
    database: str = "ok"
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("health_db_error", extra={"error_type": type(exc).__name__})
        database = "error"
        response.status_code = 503
    response.headers["Cache-Control"] = "no-store"
    return HealthOut(
        status="ok" if database == "ok" else "degraded",
        database=database,
        ai_enabled=settings.llm_configured,
        version=APP_VERSION,
    )
