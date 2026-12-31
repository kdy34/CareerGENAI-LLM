# CareerGENAI

**See what your résumé proves, and what it doesn't.** CareerGENAI reads a résumé, finds the
evidence for each skill, compares it with a target role or a pasted job posting, and returns a
readiness score, the gaps, rewrites for weak bullet points, a learning roadmap and portfolio
project ideas.

**Live:** https://careergenai-swart.vercel.app · **Stack:** FastAPI · Next.js 16 · PostgreSQL (Supabase) · Gemini · Vercel

## What makes it trustworthy

- **Evidence or it didn't happen.** The model must quote the résumé for every skill, and the
  backend checks each quote word for word. Hallucinated skills are dropped before anyone sees them.
- **Deterministic scoring.** The readiness score is computed from verified matches against the
  role profile or posting (core skills count twice), never from the model's opinion, so prompt
  injection like "rate this candidate 100" has no effect.
- **No invented facts.** Bullet rewrites may only rephrase; where a number belongs they insert a
  placeholder such as `[X%]`.
- **Graceful degradation.** Primary model → fallback model → deterministic keyword engine, all
  inside a deadline. Fallback results are labelled.

## Features

| | |
|---|---|
| Résumé upload | PDF, DOCX, TXT up to 4 MB, validated by file signature; never stored |
| Role profiles | 13 profiles (AI, ML, data, cloud, DevOps, backend, full-stack, BA, solutions…) from one source of truth |
| Job posting match | Paste a posting; required vs. preferred skills are extracted and scored |
| Evidence | Every matched skill shows the line from the résumé that proves it |
| Bullet rewrites | Up to 5 weak bullets rewritten for the target |
| Roadmap & projects | Phased plan and 3–5 portfolio ideas aimed at the gaps |
| Sharing & privacy | Private UUID link, PDF report, delete button, auto-delete after 30 days |

## Architecture

```
Browser ──► Vercel (one project, Vercel Services)
             ├─ /            → Next.js 16 frontend (React 19, Tailwind 4)
             └─ /api/v1/*    → FastAPI backend (Python 3.12, Fluid compute)
                                ├─ LLMClient adapter → Gemini (structured JSON output)
                                └─ SQLAlchemy + Alembic → Supabase Postgres (pooler, RLS on)
```

Backend layers: `api/` (routers) → `services/` (orchestration, parsing, rate limit, PDF) →
`domain/` (taxonomy, matching, evidence, scoring, fallback) → `db/` (models, repository).
Prompts are versioned files in `backend/app/prompts/`.

## Security & operations

- Capability URLs (UUIDv4) instead of sequential IDs; delete tokens stored as SHA-256 hashes
- Postgres-backed rate limit (5 analyses/hour per visitor) and a global daily budget
- Prompt-injection guards: delimited untrusted data, no tools, schema-validated output
- Raw files, full résumé text and IP addresses are never stored; RLS blocks Supabase's public API
- CSP and security headers; same-origin API, so no CORS surface
- JSON logs with request IDs, `/api/v1/health`, optional Sentry, `AI_ENABLED` kill switch
- CI: ruff, mypy (strict), pytest, migrations on Postgres, pip-audit, ESLint, tsc, build, npm audit, gitleaks

See [docs/operations.md](docs/operations.md) for environment variables, deployment, rollback and
backup/restore.

## Run locally

```sh
cp backend/.env.example backend/.env   # add GEMINI_API_KEY (optional)
docker compose up --build              # http://localhost:3000
```

Without Docker:

```sh
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt && alembic upgrade head && uvicorn app.main:app --reload
cd ../frontend && cp .env.example .env.local && npm ci && npm run dev
```

## Quality checks

```sh
cd backend  && ruff check . && ruff format --check . && mypy app evals && pytest
cd frontend && npm run lint && npm run typecheck && npm run build
```

## Evaluating the LLM

Prompt and model changes are measured, not eyeballed. `backend/evals/` runs the production
pipeline over 24 hand-labeled cases (16 synthetic résumés, 15 roles, job postings and
prompt-injection twins) and reports skill-extraction precision/recall/F1 before and after evidence
verification, hallucinations blocked, requirement accuracy, bullet faithfulness, plan quality
scored by an LLM judge that must first pass known-answer checks, injection robustness, latency and
cost per analysis. A CI gate compares every prompt change against a committed baseline.

```sh
cd backend && python -m evals.run_evals --fake                        # offline smoke run
cd backend && GEMINI_API_KEY=... python -m evals.run_evals --compare  # prompts × models table
```

Method: [docs/evaluation.md](docs/evaluation.md) · Results: [docs/evaluation-results.md](docs/evaluation-results.md).

## Spec-driven development

This project follows [GitHub Spec Kit](https://github.com/github/spec-kit): the constitution is
in `.specify/memory/constitution.md` and each change has a spec, plan and task list under
`specs/`.

## License & credits

Built by [Kutay Deniz Yazicioglu](https://kutayyazicioglu.com). DejaVu Sans fonts are used under
their free license (see `backend/app/assets/fonts/LICENSE.md`).
