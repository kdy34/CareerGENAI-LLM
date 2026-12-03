# Tasks: LLM reliability fixes

- [x] T001 Keep property names when inlining schemas in `backend/app/llm/gemini.py` (+ test)
- [x] T002 `LLMError.retryable` and one retry on 429/5xx for the primary model in `backend/app/services/analysis.py` (+ test with `FakeLLMClient.transient_failures`)
- [x] T003 Log provider error detail in `backend/app/llm/gemini.py`; quiet `httpx2` logger
- [ ] T004 Verify on the preview deployment that analyses complete without fallback, then merge
- [x] T005 Swap default models in `backend/app/core/config.py`, `.env.example`, `docs/operations.md`
- [x] T006 New prompt version `backend/app/prompts/extract_v2.md`; orchestrator uses it
- [ ] T007 Run golden cases on the preview deployment (real model) and record results here
