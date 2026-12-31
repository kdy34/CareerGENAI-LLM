# Quickstart: LLM evaluation

From `backend/`:

1. Offline check (no key): `python -m evals.run_evals --fake` → gate passes, report in `evals/results/`.
2. Live gate: `GEMINI_API_KEY=... python -m evals.run_evals --gate`.
3. Compare prompts/models: `GEMINI_API_KEY=... python -m evals.run_evals --compare`.
4. Refresh the baseline after an intended change: add `--write-baseline`, commit `evals/baseline.json`.

In GitHub: Actions → **AI evals** → Run workflow (mode `gate` or `compare`). Needs the
`GEMINI_API_KEY` repository secret for the live job; the offline smoke job always runs.

Expected: SC-001 a full config run finishes in under 15 minutes; the report shows every metric in
spec FR-004 for each config.
