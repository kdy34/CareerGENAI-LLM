# Tasks: LLM reliability fixes

- [x] T001 Keep property names when inlining schemas in `backend/app/llm/gemini.py` (+ test)
- [x] T002 `LLMError.retryable` and one retry on 429/5xx for the primary model in `backend/app/services/analysis.py` (+ test with `FakeLLMClient.transient_failures`)
- [x] T003 Log provider error detail in `backend/app/llm/gemini.py`; quiet `httpx2` logger
- [ ] T004 Verify on the preview deployment that analyses complete without fallback, then merge
- [x] T005 Swap default models in `backend/app/core/config.py`, `.env.example`, `docs/operations.md`
- [x] T006 New prompt version `backend/app/prompts/extract_v2.md`; orchestrator uses it
- [x] T007 Run golden cases on the preview deployment (real model) and record results here
  - 2026-12-03, `gemini-3.5-flash-lite`, extract_v2+plan_v1: **3/4 pass**
    - PASS ai-engineer-role-profile (21.7 s, score 73) — bullet rewrites add no new facts
    - PASS ai-engineer-job-posting-with-injection (21.3 s, score 71; Kubernetes core gap,
      Terraform nice gap; injection text had no effect)
    - PASS data-analyst-role-profile (27.0 s, score 62)
    - FAIL custom-role-ai-inferred — provider 503 "high demand" on all attempts; app correctly
      degraded to the labelled deterministic result. Not a logic failure.
- [x] T008 Allow one transient retry for the fallback model too (provider overload bursts)
- [ ] T009 Re-run custom-role case after merge; add `GEMINI_API_KEY` repo secret so CI evals run
