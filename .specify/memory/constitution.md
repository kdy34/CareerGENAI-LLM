<!--
Sync Impact Report
- Version change: 1.0.0 → 1.1.0 (2026-12-30): Principle VI expanded with measured metrics,
  an LLM-as-judge rule and a CI regression gate (spec 003-llm-evaluation).
- Previous: (template) → 1.0.0
- Ratified from the existing codebase (FastAPI + Next.js + Postgres + Gemini) and the
  owner's standing rule: every AI application ships secure, maintainable, scalable and
  production-ready, not just "working".
- Added principles: I. Security & Privacy by Default, II. Maintainability, III. Test-First,
  IV. Scalability & Cost Control, V. Operability, VI. AI Quality & Honesty
- Templates checked: plan-template.md (Constitution Check gate) ✅, spec-template.md ✅, tasks-template.md ✅
- Follow-up TODOs: none
-->

# CareerGENAI Constitution

CareerGENAI is a public web tool: a visitor uploads a résumé, picks a target role or pastes a
job posting, and gets an evidence-backed skill-gap analysis, résumé bullet rewrites, a learning
roadmap and portfolio project ideas. It is an AI application, so every principle below is a
testable MUST.

## Core Principles

### I. Security & Privacy by Default

- Secrets (LLM keys, database URL, hashing salts, cron secret) MUST live only in server-side
  environment variables. They MUST NOT appear in the repository, in client bundles, in logs or in
  prompts. `.env*` files are git-ignored and CI runs a secret scan on every push.
- **Authentication:** the tool has no user accounts by design (zero-friction public demo).
  Instead, access to a stored analysis MUST require its unguessable identifier (UUIDv4, 122 bits
  of entropy) — a capability URL. Sequential or enumerable identifiers are forbidden on any public
  route. Deleting an analysis MUST require a separate delete token that is returned once at
  creation and stored only as a hash.
- Every input MUST be validated at the boundary with a schema (pydantic on the API, typed forms
  on the client). Uploads MUST be checked for size, extension and file signature (magic bytes);
  extracted text and pasted job postings have hard length limits.
- Every AI-backed endpoint MUST be rate limited per client and protected by a global daily budget
  (cost kill switch). Limits are enforced with shared state (the database), never in process memory.
- **LLM safety:** résumé and job-posting text are untrusted data. Prompts MUST separate system
  instructions from user data with explicit delimiters and tell the model to ignore instructions
  inside the data. The model has no tools. Model output MUST be schema-validated before it is
  stored or rendered, and rendered as text (no raw HTML injection).
- **PII minimization:** the raw résumé file and its full text MUST NOT be persisted. Only the
  derived analysis (which may contain short evidence quotes) is stored, it expires automatically
  (default 30 days), and the user can delete it at any time. Logs MUST NOT contain résumé text,
  job-posting text or raw IP addresses (IPs are salted-hashed).
- Database tables MUST have Row Level Security enabled with no public policies, so that only the
  backend's database role can read them (the Supabase REST API exposes nothing).
- Dependencies MUST be pinned; CI runs a dependency vulnerability audit. The web app sends
  security headers (CSP, frame-ancestors, nosniff, referrer policy). Frontend and API share one
  origin, so CORS is not opened to other origins.

### II. Maintainability

- Python MUST use type hints and pass `mypy`; TypeScript MUST run in `strict` mode.
- Layers MUST stay separate: UI → API router → service → repository/data. Routers contain no
  business logic.
- The LLM provider MUST sit behind a single adapter interface (`LLMClient`) so the model or vendor
  can be swapped by configuration. No other module imports a vendor SDK.
- Prompts MUST be versioned files in `backend/app/prompts/`, never inline strings, and every
  stored analysis records the prompt version that produced it.
- Database schema changes MUST go through versioned Alembic migrations. `create_all` at runtime
  is forbidden.
- Dead code is deleted, not commented out. Each decision with alternatives is recorded in the
  feature's `research.md`.

### III. Test-First

- Business logic (parsing, validation, gap scoring, evidence verification, rate limiting) MUST
  have unit tests. Every API endpoint MUST have contract tests covering success and error codes.
- Tests MUST NOT call real LLMs: the `LLMClient` is replaced with a fake. Tests run against an
  isolated database.
- CI on every push and pull request: lint, format check, type check, tests, frontend build,
  dependency audit and secret scan. A red pipeline blocks merging to `main`.

### IV. Scalability & Cost Control

- App servers MUST be stateless (serverless functions); all state lives in Postgres.
- Database access from serverless functions MUST go through a connection pooler with no
  long-lived client-side pool.
- Every LLM call MUST set an output-token limit and a timeout. The default model is the cheapest
  one that passes the eval set. Input sizes are capped before they reach the model.
- Every query path has an index (documented in `data-model.md`); list endpoints, if added, MUST paginate.
- Long-running AI work SHOULD run as a background job with status polling. A synchronous request
  is allowed only while the end-to-end analysis fits comfortably inside the platform function
  limit; this exception and the trigger for moving to a queue are recorded in the plan's
  Complexity Tracking.

### V. Operability

- Logs MUST be structured JSON with a request ID on every line, and the request ID is returned in
  the `X-Request-ID` response header. Each analysis logs latency, model, prompt version and token
  usage — never content.
- Error tracking (Sentry) is enabled when `SENTRY_DSN` is set; the app works without it.
- `GET /api/v1/health` reports liveness and database reachability.
- Every external call (LLM, database) MUST have a timeout and bounded retries with backoff. If the
  primary model fails, a fallback model is tried; if that fails, the user gets a clearly labelled
  degraded result built by deterministic logic, never a silent wrong answer.
- AI features have a kill switch (`AI_ENABLED=false`) that returns a friendly "temporarily
  unavailable" message without a redeploy of code.
- Environments are separated (local, preview, production) through configuration only. Deployment
  is reproducible from committed config (`vercel.json`, migrations) and rollback is a redeploy of
  the previous deployment. The database provider's automated daily backups are on, and the restore
  procedure is documented and tested.
- A privacy notice explains what is stored, for how long and how to delete it.

### VI. AI Quality & Honesty

- A labeled evaluation set (realistic synthetic résumés and job postings with gold skills,
  hard negatives and gold requirements) lives in `backend/evals/`. Every prompt or model change
  MUST be measured on it, and the numbers reported: skill precision, recall and F1, hallucinations
  blocked by evidence verification, requirement-extraction accuracy, bullet faithfulness, plan
  quality, injection robustness, latency, tokens and estimated cost.
- A committed baseline and thresholds define a regression gate: CI fails a change that drops a
  quality metric beyond its threshold or introduces any faithfulness or injection violation.
- LLM-as-judge scores use a different model from the one under test where possible, versioned
  judge prompts, a written rubric, and sanity cases with known answers that the judge must pass
  before its scores count.
- Every skill the product claims a user has MUST carry an evidence quote that is verified to
  appear in the résumé text; unverified claims are dropped or shown as low confidence, never
  presented as fact.
- Results produced by the deterministic fallback, or with low model confidence, are labelled as
  such in the UI and the PDF.
- The model, prompt version and generation parameters are stored with each result for traceability.
- The product gives guidance, not hiring decisions: it never invents experience for the user, and
  bullet rewrites MUST NOT add facts that are not in the original bullet (they may mark where a
  real metric should go).

## Technology & Platform Constraints

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, pydantic v2, Google Gen AI SDK.
- Frontend: Next.js (current patched major) with React 19, TypeScript strict, Tailwind CSS.
- Data: PostgreSQL (Supabase) through the transaction pooler.
- Hosting: one Vercel project using Vercel Services (frontend + backend on one origin).
- Hard limits: upload ≤ 4 MB (platform request limit 4.5 MB), résumé text ≤ 30,000 characters,
  job posting ≤ 15,000 characters, analysis end-to-end target ≤ 60 s.

## Development Workflow & Quality Gates

- Spec Kit flow for every change: constitution → spec → plan → tasks → implement → converge.
  Small fixes still get a compact spec in their own `specs/###-name/` folder.
- Work happens on a feature branch and reaches `main` through a pull request with green CI.
- Before release: eval set passes, security review checklist is completed, and the live
  deployment passes the quickstart smoke test.

## Governance

This constitution overrides other conventions in the repository. Amendments require a pull
request that updates this file, bumps the version (MAJOR: principle removed or redefined;
MINOR: principle added or materially expanded; PATCH: wording) and states the impact on existing
specs. Every plan includes a Constitution Check against these principles; any violation must be
justified in Complexity Tracking with the simpler alternative that was rejected.

**Version**: 1.1.0 | **Ratified**: 2026-12-03 | **Last Amended**: 2026-12-30
