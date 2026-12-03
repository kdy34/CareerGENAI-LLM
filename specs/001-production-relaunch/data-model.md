# Data Model: CareerGENAI Production Relaunch

## Table `analyses`

| Field | Type | Rules |
|---|---|---|
| id | UUID PK | `uuid4()`, generated server-side; the capability link |
| target_role | varchar(120) | required, trimmed, 2–120 chars |
| requirements_source | varchar(20) | `role_profile` \| `job_posting` \| `ai_inferred` \| `none` |
| score | smallint | 0–100 |
| result | JSONB | `AnalysisResult` (schema_version, skills, gaps, bullets, roadmap, projects, summary, warnings) |
| model | varchar(80) | model ID used, or `deterministic` |
| prompt_version | varchar(40) | e.g. `extract_v1+plan_v1` |
| is_fallback | boolean | true if any stage used deterministic fallback |
| delete_token_hash | char(64) | SHA-256 hex of the delete token |
| created_at | timestamptz | default now() |
| expires_at | timestamptz | created_at + retention days; **index** `ix_analyses_expires_at` (purge) |

Query paths: get by id (PK), delete by id (PK), purge by `expires_at < now()` (index).
Not stored: file, full résumé text, job posting text, IP address.

## Table `rate_limit_buckets`

| Field | Type | Rules |
|---|---|---|
| key | varchar(120) | PK part 1, e.g. `ip:<hmac>` or `global` |
| window_start | timestamptz | PK part 2 (hour or day start) |
| count | integer | ≥ 1 |

Query path: upsert by PK. Old windows purged by the same cron (window_start < now() − 2 days).

## Security
Both tables: `ALTER TABLE … ENABLE ROW LEVEL SECURITY` with no policies (only the backend's
privileged role can access; Supabase's public REST API returns nothing).

## Reference data (files, read-only)
- `data/skills_taxonomy.json`: `{ key: { canonical, category, aliases[] } }`
- `data/roles.json`: `{ id: { name, description, core[], nice[] } }` — every skill must exist in the taxonomy (enforced by a unit test).

## AnalysisResult (JSON, schema_version 2)
```
summary: str
requirements: [{ skill, importance: core|nice }]
matched: [{ skill, category, evidence, importance: core|nice|extra, verified: bool }]
missing_core: [str]; missing_nice: [str]
bullets: [{ original, improved, reason }]
roadmap: [{ phase, title, weeks, goals, actions[] , skills[] }]
projects: [{ title, description, skills[], difficulty, weeks }]
warnings: [str]          # e.g. text truncated, fallback used
```

## State
Analysis: created → (read …) → deleted by owner | purged at expiry. No updates after creation.
