# Tasks: CareerGENAI Production Relaunch

**Input**: Design documents from `specs/001-production-relaunch/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/openapi.yaml
**Tests**: Required (constitution III, Test-First). Tests are written with each module and must
fail before the implementation they cover.

## Phase 1: Setup

- [x] T001 Remove dead/legacy code: `backend/app/services/{analysis_service,report_service,utils,gap_service,skill_service,parser_service,project_service,roadmap_service}.py`, `backend/app/routers/`, `backend/app/core/{llm_client,role_intel}.py`, empty `frontend/src/components/*`, `infra/aws/`
- [x] T002 Fix `.gitignore` (remove markdown wrapper; add `.venv`, `.vercel`, coverage, `*.pdf` outputs)
- [x] T003 [P] Pinned `backend/requirements.txt` + `backend/requirements-dev.txt`; `backend/pyproject.toml` with ruff, mypy, pytest config
- [x] T004 [P] Frontend upgrade: Next 16, React 19, Tailwind 4, remove Recharts; `frontend/package.json`, `tsconfig.json` strict, `eslint.config.mjs`, `postcss.config.mjs`

## Phase 2: Foundational (blocks all stories)

- [x] T005 Settings with validation in `backend/app/core/config.py` (env names unified: `GEMINI_API_KEY`, `DATABASE_URL`, limits, `AI_ENABLED`, `IP_HASH_SALT`, `CRON_SECRET`, `SENTRY_DSN`)
- [x] T006 JSON logging + request-ID middleware in `backend/app/core/logging.py`
- [x] T007 Error model (`detail`, `code`, `request_id`) and handlers in `backend/app/core/errors.py`
- [x] T008 Token generation/hashing + IP HMAC in `backend/app/core/security.py` with tests `backend/tests/unit/test_security.py`
- [x] T009 SQLAlchemy models + `NullPool` session in `backend/app/db/{models,session}.py`
- [x] T010 Alembic setup and initial migration (tables, index, RLS) in `backend/migrations/`
- [x] T011 Repository functions in `backend/app/db/repository.py`
- [x] T012 `LLMClient` protocol, `LLMError`, fake client in `backend/app/llm/{base,fake}.py`; Gemini adapter (timeouts, token caps, schema output) in `backend/app/llm/gemini.py`
- [x] T013 Versioned prompt loader in `backend/app/prompts/__init__.py`
- [x] T014 Postgres-backed rate limiter + daily budget in `backend/app/services/rate_limit.py` with tests `backend/tests/unit/test_rate_limit.py`
- [x] T015 App factory, security headers on API, router registration in `backend/app/main.py`; health endpoint `backend/app/api/health.py` with test `backend/tests/api/test_health.py`
- [x] T016 Test fixtures (SQLite DB, fake LLM, client) in `backend/tests/conftest.py`

## Phase 3: User Story 1 – Role fit with evidence (P1) 🎯 MVP

**Goal**: Upload → verified skills, gaps, deterministic score. **Independent Test**: spec US1.

- [x] T017 [P] [US1] Tests for file validation/extraction in `backend/tests/unit/test_parsing.py`
- [x] T018 [P] [US1] Tests for taxonomy normalization + word-boundary matcher in `backend/tests/unit/test_matching.py`
- [x] T019 [P] [US1] Tests for evidence verification in `backend/tests/unit/test_evidence.py`
- [x] T020 [P] [US1] Tests for scoring/gaps in `backend/tests/unit/test_scoring.py`
- [x] T021 [P] [US1] Tests that every role skill exists in the taxonomy in `backend/tests/unit/test_reference_data.py`
- [x] T022 [US1] Expanded taxonomy and single role source `backend/data/{skills_taxonomy,roles}.json`
- [x] T023 [US1] Parsing service with magic bytes and limits in `backend/app/services/parsing.py`
- [x] T024 [US1] Domain modules `backend/app/domain/{taxonomy,roles,matching,evidence,scoring}.py`
- [x] T025 [US1] LLM output schemas in `backend/app/schemas/llm.py`; API schemas in `backend/app/schemas/api.py`
- [x] T026 [US1] Extraction prompt `backend/app/prompts/extract_v1.md` (delimited data, injection guard, evidence rule)
- [x] T027 [US1] Orchestrator `backend/app/services/analysis.py` (deadline budget, primary→fallback model→deterministic)
- [x] T028 [US1] Endpoints POST/GET `/analyses`, GET `/roles` in `backend/app/api/{analyses,roles}.py` with contract tests `backend/tests/api/test_analyses.py`

## Phase 4: User Story 2 – Job posting match (P2)

- [x] T029 [P] [US2] Tests: posting requirements replace role profile; injection text does not change score, in `backend/tests/api/test_analyses.py`
- [x] T030 [US2] Requirements from posting / AI-inferred role in extraction schema + prompt and `analysis.py`

## Phase 5: User Story 3 – Bullet improvements (P2)

- [x] T031 [P] [US3] Tests: bullets with unverifiable originals are dropped, in `backend/tests/unit/test_evidence.py`
- [x] T032 [US3] Bullet fields in extraction schema/prompt + verification in `analysis.py`

## Phase 6: User Story 4 – Roadmap & projects (P3)

- [x] T033 [P] [US4] Tests for deterministic fallback roadmap/projects in `backend/tests/unit/test_fallback.py`
- [x] T034 [US4] Plan prompt `backend/app/prompts/plan_v1.md`, schema, fallback in `backend/app/domain/fallback.py`

## Phase 7: User Story 5 – Keep, share, export, delete (P3)

- [x] T035 [P] [US5] Contract tests: delete with/without token, expired → 404, PDF 200, purge auth, in `backend/tests/api/test_lifecycle.py`
- [x] T036 [US5] DELETE endpoint, PDF report `backend/app/services/report_pdf.py`, purge endpoint `backend/app/api/internal.py`

## Phase 8: User Story 6 – Light-theme interface (P3)

- [x] T037 [US6] Design tokens + base layout `frontend/src/app/{globals.css,layout.tsx}`, header/footer components
- [x] T038 [US6] API client, types, safe localStorage helpers `frontend/src/lib/{api,types,storage}.ts`
- [x] T039 [US6] Landing page `frontend/src/app/page.tsx`
- [x] T040 [US6] Analyze form (drag-drop, role picker, posting, progress) `frontend/src/app/analyze/page.tsx` + components
- [x] T041 [US6] Results page `frontend/src/app/a/[id]/page.tsx` + section components (score, evidence, gaps, bullets, roadmap, projects, actions, fallback banner)
- [x] T042 [US6] Privacy page `frontend/src/app/privacy/page.tsx`; security headers + dev rewrite in `frontend/next.config.ts`

## Phase 9: Polish & Cross-Cutting

- [x] T043 `vercel.json` (services, routes, function duration, cron) and `.vercelignore`
- [x] T044 [P] Dockerfiles (non-root) + `docker-compose.yml` without hard-coded secrets
- [x] T045 [P] CI: `.github/workflows/{backend-ci,frontend-ci,security}.yml` (ruff, mypy, pytest, pip-audit, lint, typecheck, build, npm audit, gitleaks)
- [x] T046 Golden eval set `backend/evals/{cases,fixtures}/` + `backend/evals/run_evals.py`
- [x] T047 README rewrite, `docs/operations.md` (env vars, deploy, backup/restore, rollback, kill switch)
- [ ] T048 Security review pass (checklist `specs/001-production-relaunch/checklists/security.md`)
- [ ] T049 Cost/latency check on production with real model; backup-restore test noted in operations doc
- [ ] T050 Run quickstart smoke test against production

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 (MVP) → US2/US3 (both touch extraction; do sequentially) → US4 → US5 → US6 (frontend can start after T028 contract is fixed) → Polish.
- `[P]` tasks touch different files and can run in parallel within their phase.
