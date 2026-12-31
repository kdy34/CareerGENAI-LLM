from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Engine, update
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.models import Analysis, utcnow
from tests.conftest import fixture_text, upload

RESUME = fixture_text("resumes/ai_engineer_alex.txt")


def test_health_and_request_id(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["database"] == "ok"
    assert len(r.headers["X-Request-ID"]) >= 8
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_roles(client: TestClient) -> None:
    roles = client.get("/api/v1/roles").json()
    assert {"id", "name", "description"} <= set(roles[0])
    assert "AI Engineer" in [r["name"] for r in roles]


def test_create_get_and_capability_id(client: TestClient) -> None:
    r = upload(client, RESUME)
    assert r.status_code == 201, r.text
    body = r.json()
    analysis_id = body["id"]
    uuid.UUID(analysis_id)
    assert body["delete_token"]
    assert body["analysis"]["requirements_source"] == "role_profile"
    assert r.headers["Cache-Control"] == "no-store"

    got = client.get(f"/api/v1/analyses/{analysis_id}")
    assert got.status_code == 200
    assert got.json()["result"]["matched"]
    assert "delete_token" not in got.json()

    assert client.get(f"/api/v1/analyses/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/v1/analyses/1").status_code == 404
    assert client.get("/api/v1/analyses/1").json()["code"] == "not_found"


def test_validation_errors(client: TestClient) -> None:
    r = upload(client, RESUME, role=" ")
    assert r.status_code == 422
    r = upload(client, RESUME, posting="x" * 15_001)
    assert r.status_code == 422 and r.json()["code"] == "posting_too_long"
    r = upload(client, "%PDF-fake" + "x" * 300, filename="cv.docx")
    assert r.status_code == 415
    assert r.json()["request_id"]


def test_job_posting_flow(client: TestClient) -> None:
    r = upload(
        client,
        RESUME,
        role="Platform AI Engineer",
        posting=fixture_text("postings/platform_ai_engineer.txt"),
    )
    assert r.status_code == 201
    analysis = r.json()["analysis"]
    assert analysis["requirements_source"] == "job_posting"
    assert "Kubernetes" in analysis["result"]["missing_core"]


def test_delete_requires_token(client: TestClient) -> None:
    body = upload(client, RESUME).json()
    url = f"/api/v1/analyses/{body['id']}"
    assert client.delete(url).status_code == 403
    assert client.delete(url, headers={"X-Delete-Token": "wrong"}).status_code == 403
    assert client.delete(url, headers={"X-Delete-Token": body["delete_token"]}).status_code == 204
    assert client.get(url).status_code == 404


def test_pdf_report(client: TestClient) -> None:
    body = upload(client, RESUME).json()
    r = client.get(f"/api/v1/analyses/{body['id']}/report.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF-")


def test_expired_hidden_and_purged(client: TestClient, engine: Engine, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    body = upload(client, RESUME).json()
    factory = sessionmaker(bind=engine)
    with factory() as s:
        s.execute(update(Analysis).values(expires_at=utcnow() - timedelta(seconds=1)))
        s.commit()
    assert client.get(f"/api/v1/analyses/{body['id']}").status_code == 404

    assert client.get("/api/v1/internal/purge-expired").status_code == 401
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    get_settings.cache_clear()
    bad = client.get("/api/v1/internal/purge-expired", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401
    ok = client.get("/api/v1/internal/purge-expired", headers={"Authorization": "Bearer s3cret"})
    assert ok.status_code == 200 and ok.json()["deleted_analyses"] == 1
    get_settings.cache_clear()


def test_rate_limit_per_ip(client: TestClient) -> None:
    limit = get_settings().rate_limit_per_hour
    for _ in range(limit):
        assert upload(client, RESUME, ip="198.51.100.1").status_code == 201
    r = upload(client, RESUME, ip="198.51.100.1")
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert "Retry-After" in r.headers
    assert upload(client, RESUME, ip="198.51.100.2").status_code == 201


def test_invalid_files_do_not_consume_quota(client: TestClient) -> None:
    for _ in range(get_settings().rate_limit_per_hour + 2):
        assert upload(client, "short", ip="198.51.100.9").status_code == 422
    assert upload(client, RESUME, ip="198.51.100.9").status_code == 201
