# Operations

## Environment variables (Vercel → Project → Settings → Environment Variables)

| Name | Required | Notes |
|---|---|---|
| `ENVIRONMENT` | yes | `production` in Production, `preview` in Preview |
| `DATABASE_URL` | yes | Supabase **transaction pooler** URL (port 6543). `postgresql://…` is accepted |
| `GEMINI_API_KEY` | yes | Google AI Studio key. Server-side only |
| `IP_HASH_SALT` | yes in prod | Random 32+ chars. Rotating it resets rate-limit buckets only |
| `CRON_SECRET` | yes in prod | Random 32+ chars. Vercel sends it to the purge schedule |
| `TRUST_PROXY_HEADERS` | yes | `true` on Vercel (Vercel overwrites forwarding headers) |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | no | Defaults `gemini-3.5-flash-lite` / `gemini-3.8-flash` |
| `AI_ENABLED` | no | Kill switch. `false` → deterministic results, zero AI cost |
| `RATE_LIMIT_PER_HOUR` / `DAILY_BUDGET` | no | Defaults 5 / 300 |
| `RETENTION_DAYS` | no | Default 30 |
| `SENTRY_DSN` | no | Enables error tracking |

Generate secrets with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Deploy

1. Database: run migrations against the Supabase **session/direct** URL (port 5432):
   `cd backend && DATABASE_URL=... alembic upgrade head`.
2. Push to `main` (via a pull request with green CI). Vercel builds both services from `vercel.json`
   and deploys them atomically. Pull requests get preview deployments.
3. Smoke test: `GET /api/v1/health`, then the steps in
   `specs/001-production-relaunch/quickstart.md`.

## Rollback

Vercel dashboard → Deployments → previous production deployment → **Instant Rollback**. Frontend and
backend roll back together. Migrations are additive; if one must be reverted run
`alembic downgrade -1` against the direct URL **before** rolling back.

## Kill switch and limits

- AI spending spike or provider incident: set `AI_ENABLED=false` and redeploy (or promote) —
  users get labelled basic results.
- Abuse: lower `RATE_LIMIT_PER_HOUR` / `DAILY_BUDGET`; Vercel Firewall can block IPs/regions.
- Also set a monthly budget alert on the Gemini API key in Google Cloud.

## Retention

The `purge-expired-analyses` schedule (daily 04:17 UTC) deletes expired analyses and old rate-limit
buckets. Reads already hide expired rows, so a missed run never exposes old data. Manual run:
`curl -H "Authorization: Bearer $CRON_SECRET" https://<domain>/api/v1/internal/purge-expired`.

## Backups & restore

Supabase takes automated daily backups (Free plan: last 7 days of daily backups via the
dashboard; Pro adds point-in-time recovery). Restore test procedure, done before launch and after
any schema change:

1. `pg_dump "$DIRECT_URL" -Fc -f careergenai.dump`
2. Restore into a scratch database: `pg_restore -d "$SCRATCH_URL" --no-owner careergenai.dump`
3. Point a local backend at it (`DATABASE_URL=$SCRATCH_URL`) and open an existing analysis link.

## Observability

- Logs: Vercel → Logs. Every line is JSON with `request_id`; users see the same ID in error
  messages. `analysis_completed` lines carry duration, models, token count, fallback flag.
- Alert on: `llm_call_failed` rate, `analysis_completed.fallback=true` rate, p95 `duration_ms` > 45 s
  (trigger to move analysis to a background queue — see plan.md Complexity Tracking).

## Accepted dependency advisories

| Advisory | Package | Why accepted | Remove when |
|---|---|---|---|
| CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 (added 2026-12-30) | Pillow 13.0.0, via reportlab | Crash in `ImageMath` divide/modulo on crafted mode-I images. The app never opens user images or calls `ImageMath`; Pillow only comes in with reportlab. No fixed release yet. | A fixed Pillow is released: bump it in `backend/requirements.txt` and drop `--ignore-vuln` from `backend-ci.yml`. |
