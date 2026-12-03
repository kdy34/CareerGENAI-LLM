# Research: CareerGENAI Production Relaunch

## R1. Hosting
- **Decision**: One Vercel project with Vercel Services (`frontend` = Next.js, `backend` = FastAPI), Supabase Postgres (free tier).
- **Rationale**: Owner already hosts the portfolio on Vercel; $0 at demo traffic; same-origin routing removes CORS; atomic deploys and previews of both halves.
- **Alternatives**: Vercel + Render (cold starts ~50 s on free tier); AWS App Runner + RDS (~$15–30/month). If Services Beta blocks deploy: two Vercel projects (root dirs `frontend`, `backend`) with backend URL in `BACKEND_URL` and a Next.js rewrite — no code changes in the backend.

## R2. LLM model and structured output
- **Decision**: `google-genai` SDK, default model `gemini-3.5-flash-lite`, fallback `gemini-3.8-flash`, both configurable (swapped on 2026-12-03 after 3.8 Flash returned 503/429 in production; see specs/002). JSON mode with `response_json_schema` from pydantic models, then `model_validate`.
- **Rationale**: Google's deprecation page (checked 2026-12-03) recommends 3.8 Flash and 3.5 Flash-Lite for new projects; 2.5 models are restricted to previous users. Native schema output replaces the regex JSON scraping.
- **Alternatives**: LangChain (heavy dependency, unused abstraction), free-text + regex (fragile).

## R3. Skill extraction accuracy
- **Decision**: Model extracts skills with an evidence quote; backend verifies the quote occurs in the résumé (whitespace/case-normalized) and normalizes the name via taxonomy aliases. A deterministic word-boundary matcher is used for fallback and as a cross-check that can add taxonomy skills the model missed (with the matching line as evidence).
- **Rationale**: Old substring matching produced false positives ("ml" inside "html"). Verification makes hallucinated skills impossible to display.

## R4. Scoring
- **Decision**: score = round(100 × (2·core_matched + nice_matched) / (2·core_total + nice_total)); 0 if no requirements. Computed in code.
- **Rationale**: Deterministic, explainable, immune to prompt injection ("rate this candidate 100").

## R5. Access control without accounts
- **Decision**: UUIDv4 primary key as capability; `secrets.token_urlsafe(32)` delete token, SHA-256 hash stored, compared with `hmac.compare_digest`. Token kept in the creator's localStorage.
- **Alternatives**: Accounts/OAuth (friction for a demo), signed URLs (no benefit over 122-bit random IDs).

## R6. Rate limiting on serverless
- **Decision**: Postgres table of fixed-window counters; atomic `INSERT … ON CONFLICT DO UPDATE … RETURNING count`. Keys: `ip:<hmac(ip)>:<hour>` (limit 5) and `global:<day>` (limit 300).
- **Rationale**: In-memory limits do not work across serverless instances; no extra service (Redis) needed at this scale.
- **Client IP**: Vercel sets `x-vercel-forwarded-for`/`x-forwarded-for` and overwrites client-supplied values; only trusted when `TRUST_PROXY_HEADERS=true`.

## R7. File parsing
- **Decision**: `pypdf` (pure Python, small) for PDF, `python-docx` for DOCX; magic bytes `%PDF-` and `PK\x03\x04` + `word/document.xml`; text capped at 30,000 chars; < 200 chars → "no readable text".
- **Alternatives**: pdfplumber (larger, pdfminer dependency) — no layout features needed.

## R8. Database connections
- **Decision**: SQLAlchemy with `NullPool`, psycopg 3, `prepare_threshold=None` (required by Supabase's transaction pooler on port 6543).

## R9. Retention
- **Decision**: `expires_at = created_at + 30 days`; reads filter expired rows; a static Vercel Schedule (`path` target, GET) calls `/api/v1/internal/purge-expired` daily with `Authorization: Bearer $CRON_SECRET`, compared in constant time.
- **Alternatives**: a private `function` schedule target is preferred by Vercel, but for a function inside a Python service it needs build-output paths that `vercel dev` cannot run yet; the purge is idempotent and harmless if triggered, so the secret-guarded path is acceptable. Revisit when service function targets are GA.

## R11. Kill switch behavior
- **Decision**: `AI_ENABLED=false` returns deterministic, clearly labelled results instead of a 503, so the product keeps working at zero AI cost.

## R10. Frontend
- **Decision**: Next.js 16 + React 19 (current, patched), Tailwind 4, no chart library (SVG score ring + CSS bars). Light palette (white/slate with an indigo accent) to match the owner's portfolio.
- **Rationale**: Next 15.0.3 had published security advisories; React 18 with App Router was mismatched. Recharts added ~100 KB for two simple charts.
