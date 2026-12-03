from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_llm
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import client_ip, hash_ip, hash_token, new_delete_token, verify_token
from app.db import repository
from app.db.models import Analysis, utcnow
from app.db.session import get_session
from app.llm.base import LLMClient
from app.schemas.api import AnalysisCreated, AnalysisOut, AnalysisResult
from app.services import rate_limit
from app.services.analysis import run_analysis
from app.services.parsing import extract_text
from app.services.report_pdf import build_report

router = APIRouter(prefix="/analyses", tags=["analyses"])

NOT_FOUND = AppError(404, "not_found", "This analysis doesn't exist, has expired or was deleted.")
PRIVATE_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex"}


def _to_out(row: Analysis) -> AnalysisOut:
    return AnalysisOut(
        id=row.id,
        target_role=row.target_role,
        requirements_source=row.requirements_source,
        score=row.score,
        model=row.model,
        prompt_version=row.prompt_version,
        is_fallback=row.is_fallback,
        created_at=row.created_at,
        expires_at=row.expires_at,
        result=AnalysisResult.model_validate(row.result),
    )


def _load(session: Session, analysis_id: str) -> Analysis:
    try:
        parsed = uuid.UUID(analysis_id)
    except ValueError:
        raise NOT_FOUND from None
    row = repository.get_active_analysis(session, parsed)
    if row is None:
        raise NOT_FOUND
    return row


@router.post("", status_code=201, response_model=AnalysisCreated)
def create_analysis(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File(description="PDF, DOCX or TXT résumé")],
    target_role: Annotated[str, Form(min_length=2, max_length=120)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    llm: Annotated[LLMClient | None, Depends(get_llm)],
    job_posting: Annotated[str | None, Form()] = None,
) -> AnalysisCreated:
    target_role = " ".join(target_role.split())
    if len(target_role) < 2:
        raise AppError(422, "validation_error", "Please enter a target role.")
    posting = (job_posting or "").strip() or None
    if posting and len(posting) > settings.max_job_posting_chars:
        raise AppError(
            422,
            "posting_too_long",
            f"The job posting is longer than {settings.max_job_posting_chars:,} "
            "characters. Paste only the role description and requirements.",
        )

    data = file.file.read(settings.max_upload_bytes + 1)
    extracted = extract_text(
        file.filename or "",
        data,
        max_bytes=settings.max_upload_bytes,
        max_chars=settings.max_resume_chars,
        min_chars=settings.min_resume_chars,
    )
    del data

    ip_hash = hash_ip(
        client_ip(request, settings.trust_proxy_headers), settings.ip_hash_salt.get_secret_value()
    )
    rate_limit.enforce(
        session, ip_hash, rate_limit.Limits(settings.rate_limit_per_hour, settings.daily_budget)
    )

    draft = run_analysis(
        resume_text=extracted.text,
        resume_truncated=extracted.truncated,
        target_role=target_role,
        job_posting=posting,
        llm=llm,
        settings=settings,
    )

    token = new_delete_token()
    now = utcnow()
    row = repository.add_analysis(
        session,
        Analysis(
            id=repository.new_analysis_id(),
            target_role=target_role,
            requirements_source=draft.requirements_source,
            score=draft.score,
            result=draft.result.model_dump(mode="json"),
            model=draft.model,
            prompt_version=draft.prompt_version,
            is_fallback=draft.is_fallback,
            delete_token_hash=hash_token(token),
            created_at=now,
            expires_at=now + timedelta(days=settings.retention_days),
        ),
    )
    response.headers.update(PRIVATE_HEADERS)
    response.headers["Location"] = f"/api/v1/analyses/{row.id}"
    return AnalysisCreated(id=row.id, delete_token=token, analysis=_to_out(row))


@router.get("/{analysis_id}", response_model=AnalysisOut)
def get_analysis(
    analysis_id: str, response: Response, session: Annotated[Session, Depends(get_session)]
) -> AnalysisOut:
    response.headers.update(PRIVATE_HEADERS)
    return _to_out(_load(session, analysis_id))


@router.get("/{analysis_id}/report.pdf", response_class=Response)
def get_report(analysis_id: str, session: Annotated[Session, Depends(get_session)]) -> Response:
    analysis = _to_out(_load(session, analysis_id))
    pdf = build_report(analysis)
    slug = "".join(c if c.isalnum() else "-" for c in analysis.target_role.lower()).strip("-")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            **PRIVATE_HEADERS,
            "Content-Disposition": f'attachment; filename="careergenai-{slug[:40]}.pdf"',
        },
    )


@router.delete("/{analysis_id}", status_code=204, response_class=Response)
def delete_analysis(
    analysis_id: str,
    session: Annotated[Session, Depends(get_session)],
    x_delete_token: Annotated[str | None, Header()] = None,
) -> Response:
    row = _load(session, analysis_id)
    if not x_delete_token or not verify_token(x_delete_token, row.delete_token_hash):
        raise AppError(
            403, "forbidden", "Only the browser that created this analysis can delete it."
        )
    repository.delete_analysis(session, row)
    return Response(status_code=204, headers=PRIVATE_HEADERS)
