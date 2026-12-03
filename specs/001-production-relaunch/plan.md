# Implementation Plan: CareerGENAI Production Relaunch

**Branch**: `001-production-relaunch` | **Date**: 2026-12-03 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `specs/001-production-relaunch/spec.md`

## Summary

Rebuild CareerGENAI's analysis pipeline and UI so it is correct, secure and deployable as a public
demo. The backend extracts skills with Gemini structured output, verifies every evidence quote
against the résumé text, normalizes skills through one taxonomy, scores coverage deterministically
against a role profile or a pasted job posting, and asks the model for bullet rewrites, a
roadmap and projects. Results are stored under UUID capability links with a hashed delete token
and a 30-day expiry. A light-theme Next.js frontend and the FastAPI backend ship together as one
Vercel project (Vercel Services, Beta) with Supabase Postgres.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5 strict (frontend)
**Primary Dependencies**: FastAPI, SQLAlchemy 2.1, Alembic, pydantic v2, google-genai, pypdf,
python-docx, reportlab, sentry-sdk (optional) · Next.js 16, React 19, Tailwind CSS 4
**Storage**: PostgreSQL 17 (Supabase, transaction pooler); SQLite in unit tests
**Testing**: pytest (unit + API contract tests with a fake LLM), eval runner for real-model checks;
frontend: ESLint, `tsc --noEmit`, production build
**Target Platform**: Vercel (Fluid compute serverless functions), modern browsers
**Project Type**: Web application (frontend + backend services)
**Performance Goals**: 95% of analyses < 60 s; non-AI endpoints p95 < 500 ms
**Constraints**: request body ≤ 4.5 MB (platform), function max duration 90 s, free tiers only
**Scale/Scope**: demo traffic (≤ 300 analyses/day by budget), ~10 role profiles, ~150 skills

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | How this plan satisfies it | Status |
|---|---|---|
| I. Security – secrets | Keys only in Vercel env vars; `.env*` ignored; gitleaks in CI | ✅ |
| I. Security – access control | No accounts (justified in constitution); UUIDv4 capability IDs; delete token hashed with SHA-256 | ✅ |
| I. Security – input validation | pydantic + form limits; magic-byte checks; text caps | ✅ |
| I. Security – rate limits & budget | Postgres-backed per-IP-hash hourly bucket + global daily bucket; `AI_ENABLED` kill switch | ✅ |
| I. Security – LLM | System instruction separated from delimited data; no tools; output schema-validated; quotes verified; React renders text only | ✅ |
| I. Security – PII | No file or full text stored; IPs salted-hashed; 30-day expiry + daily purge cron; delete endpoint; RLS on with no policies | ✅ |
| I. Security – supply chain & web | Pinned deps; pip-audit + npm audit in CI; CSP and security headers in Next config; same origin, no CORS | ✅ |
| II. Maintainability | mypy + TS strict; routers → services → repository; `LLMClient` adapter; prompts in `app/prompts/*.md` with version; Alembic migrations | ✅ |
| III. Test-First | Unit tests for parsing, matching, evidence, scoring, rate limit; API contract tests; fake LLM | ✅ |
| IV. Scalability & cost | Stateless functions; pooler + `NullPool`; token caps and timeouts; indexes listed in data-model.md | ✅ |
| IV. Background jobs | Synchronous request kept — see Complexity Tracking | ⚠️ justified |
| V. Operability | JSON logs + `X-Request-ID`; Sentry optional; `/api/v1/health` with DB check; deadline-aware primary → fallback model → deterministic result; kill switch; committed `vercel.json`; Supabase backups + documented restore | ✅ |
| VI. AI Quality | `backend/evals/` golden cases; evidence verification; fallback/low-confidence labels; model + prompt version stored | ✅ |

## Project Structure

### Documentation (this feature)

```text
specs/001-production-relaunch/
├── plan.md  research.md  data-model.md  quickstart.md  tasks.md
├── contracts/openapi.yaml
└── checklists/requirements.md
```

### Source Code (repository root)

```text
vercel.json                      # Vercel Services: frontend + backend, routes, cron
docker-compose.yml               # local Postgres + backend + frontend
backend/
├── pyproject.toml               # ruff, mypy, pytest config
├── requirements.txt             # pinned runtime deps (Vercel installs these)
├── requirements-dev.txt
├── alembic.ini
├── migrations/{env.py,versions/}
├── data/{skills_taxonomy.json,roles.json}
├── app/
│   ├── main.py                  # app factory, middleware, routers
│   ├── core/{config,logging,security,errors}.py
│   ├── llm/{base,gemini,fake}.py
│   ├── prompts/{__init__.py,extract_v1.md,plan_v1.md}
│   ├── domain/{taxonomy,roles,matching,evidence,scoring,fallback}.py
│   ├── services/{parsing,analysis,rate_limit,report_pdf}.py
│   ├── db/{session,models,repository}.py
│   ├── schemas/{api,llm}.py
│   └── api/{deps.py,health.py,roles.py,analyses.py,internal.py}
├── tests/{unit,api}/
└── evals/{cases/,run_evals.py}
frontend/
├── next.config.ts               # security headers, dev rewrite to local backend
├── src/app/{layout,page}.tsx  src/app/{analyze,a/[id],privacy}/page.tsx
├── src/components/*.tsx
└── src/lib/{api,types,storage}.ts
.github/workflows/{backend-ci,frontend-ci,security}.yml
```

**Structure Decision**: Keep the existing two-folder web layout (`backend/`, `frontend/`) and turn
each into a Vercel service. Remove the unused AWS folder (hosting decision changed), legacy
LangChain code and dead modules.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Analysis runs inside the request instead of a background job (constitution IV, SHOULD) | Two model calls take ~15–40 s, well inside the 90 s function limit; a queue (e.g. Vercel Queues + polling) adds a second service, state machine and polling UI | Accepting it now is simpler. A deadline budget (75 s) degrades to deterministic output before the limit. **Trigger to move to a queue**: p95 latency > 45 s or any timeout in production logs. |
| Vercel Services is in Beta | One origin (no CORS), atomic frontend+backend deploys, single project | Two separate Vercel projects would need CORS, two env setups and could drift; fallback plan is documented in research.md. |
