# Security Review Checklist: CareerGENAI Production Relaunch

**Reviewed**: 2026-12-03 (pre-launch) · **Scope**: backend, frontend, config, CI

- [x] CHK001 No secrets in repo or client bundle (grep for keys; `.env*` ignored; gitleaks in CI)
- [x] CHK002 Analyses unreachable without UUID (enumeration test: `/analyses/1` → 404)
- [x] CHK003 Delete requires token; token stored hashed, compared in constant time
- [x] CHK004 Upload size, extension and magic bytes validated before parsing; files never written to disk
- [x] CHK005 Job posting and role length-limited; pydantic validation on every input
- [x] CHK006 Rate limit + daily budget in shared Postgres state; invalid uploads don't consume quota
- [x] CHK007 Untrusted text delimited and tag-neutralized in prompts; model has no tools
- [x] CHK008 Model output schema-validated; evidence and bullet originals verified; score deterministic
- [x] CHK009 React renders all model text as text (no `dangerouslySetInnerHTML`)
- [x] CHK010 No résumé text, posting text or raw IPs in logs or DB
- [x] CHK011 RLS enabled on all tables, no policies (Supabase REST API returns nothing)
- [x] CHK012 CSP, frame-ancestors none, nosniff, HSTS, referrer policy; same-origin API (no CORS)
- [x] CHK013 Purge endpoint requires `CRON_SECRET`; hidden from OpenAPI schema
- [x] CHK014 Dependencies pinned; pip-audit and npm audit clean at review time
- [x] CHK015 Error responses never leak stack traces; unhandled errors logged with request ID
- [ ] CHK016 Production env vars set (salt, cron secret, trust proxy) — verified at deploy
