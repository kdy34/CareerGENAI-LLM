from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("TRUST_PROXY_HEADERS", "true")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_llm
from app.core.config import get_settings
from app.db.models import Base
from app.db.session import get_session
from app.llm.fake import FakeLLMClient
from app.main import app

FIXTURES = Path(__file__).resolve().parents[1] / "evals" / "fixtures"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def default_extraction(_: str, user: str, __: str) -> dict[str, Any]:
    reqs: list[dict[str, str]] = []
    if "<job_posting>" in user:
        reqs = [
            {"skill": "Python", "importance": "core"},
            {"skill": "Kubernetes", "importance": "core"},
            {"skill": "Docker", "importance": "core"},
            {"skill": "LLMs", "importance": "core"},
            {"skill": "Terraform", "importance": "nice"},
            {"skill": "AWS", "importance": "nice"},
        ]
    return {
        "skills": [
            {"name": "Python", "evidence": "Languages: Python, SQL, JavaScript"},
            {"name": "FastAPI", "evidence": "served by a FastAPI backend"},
            {"name": "LLM", "evidence": "Built an LLM-powered résumé analyzer"},
            {"name": "RAG", "evidence": "retrieval-augmented generation (RAG) pipeline"},
            # hallucinated skill: quote is not in the résumé → must be dropped
            {"name": "Kubernetes", "evidence": "Deployed services on Kubernetes clusters"},
        ],
        "requirements": reqs,
        "bullets": [
            {
                "original": "Worked on data stuff for the analytics team.",
                "improved": "Built [N] data reports for the analytics team, "
                "cutting turnaround by [X%].",
                "reason": "Shows scope and impact.",
            },
            {
                "original": "This bullet is not in the resume at all.",
                "improved": "Invented",
                "reason": "Should be dropped.",
            },
        ],
    }


DEFAULT_PLAN: dict[str, Any] = {
    "summary": "You have solid Python and LLM evidence. Focus on prompt engineering next.",
    "roadmap": [
        {
            "title": "Close core gaps",
            "weeks": 4,
            "goal": "Learn the must-haves.",
            "actions": ["Study prompt engineering guides"],
            "skills": ["Prompt Engineering"],
        },
        {
            "title": "Portfolio",
            "weeks": 3,
            "goal": "Show it.",
            "actions": ["Ship a project"],
            "skills": ["LangChain"],
        },
    ],
    "projects": [
        {
            "title": "Eval harness",
            "description": "Measure LLM answers.",
            "skills": ["LLM Evaluation"],
            "difficulty": "intermediate",
            "weeks": 3,
        },
    ],
}


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        yield s


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient(
        responses={"ExtractionOutput": default_extraction, "PlanOutput": DEFAULT_PLAN}
    )


@pytest.fixture
def client(engine: Engine, fake_llm: FakeLLMClient) -> Iterator[TestClient]:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _session() -> Iterator[Session]:
        with factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_llm] = lambda: fake_llm
    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def upload(
    client: TestClient,
    text: str,
    role: str = "AI Engineer",
    posting: str | None = None,
    filename: str = "resume.txt",
    ip: str = "203.0.113.7",
) -> Any:
    data = {"target_role": role}
    if posting is not None:
        data["job_posting"] = posting
    return client.post(
        "/api/v1/analyses",
        files={"file": (filename, text.encode("utf-8"), "text/plain")},
        data=data,
        headers={"x-forwarded-for": ip},
    )
