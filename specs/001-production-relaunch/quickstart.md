# Quickstart & Validation: CareerGENAI Production Relaunch

## Local
```sh
cp backend/.env.example backend/.env    # set GEMINI_API_KEY (optional: AI_ENABLED=false uses fallback)
docker compose up --build               # db :5433, backend :8000, frontend :3000
open http://localhost:3000
```
Without Docker: `cd backend && pip install -r requirements-dev.txt && alembic upgrade head && uvicorn app.main:app --reload`,
then `cd frontend && npm ci && npm run dev` (dev rewrite proxies `/api/v1` to `localhost:8000`).

## Automated checks
```sh
cd backend && ruff check . && ruff format --check . && mypy app && pytest -q
cd frontend && npm run lint && npm run typecheck && npm run build
cd backend && GEMINI_API_KEY=... python -m evals.run_evals --gate   # real-model eval set (docs/evaluation.md)
```

## End-to-end smoke test (local or production URL)
1. `GET /api/v1/health` → `{"status":"ok","database":"ok"}`.
2. Open `/analyze`, drop `backend/evals/dataset/resumes/ai_engineer_alex.txt`, pick "AI Engineer", submit.
3. Results page: score shown; each matched skill has a quote that appears in the file; gaps listed; bullets, roadmap, projects present.
4. Paste `backend/evals/dataset/postings/platform_ai_engineer.txt` and rerun: "Based on the job posting" is shown.
5. Download PDF → opens, contains score and sections.
6. Open the link in a private window → same results. Change one character of the UUID → "not found".
7. Click Delete in the original window → link now returns "not found".
8. Submit 6 analyses within an hour from one IP → the 6th gets "try again later".
9. Upload a `.png` renamed to `.pdf` → "invalid file".
