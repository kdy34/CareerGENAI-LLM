# Implementation Plan: LLM & Prompt Evaluation

**Branch**: `003-llm-evaluation` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

Turn the 4-case golden check into a measurement system: a labeled dataset, a harness that runs the
real pipeline behind a recording LLM proxy, pure metric functions, versioned LLM-as-judge prompts
with sanity cases, a comparison mode across prompt/model configurations, Markdown/JSON reports, and
a CI gate against a committed baseline.

## Technical Context

**Language/Version**: Python 3.12 (backend/evals)
**Primary Dependencies**: existing backend (FastAPI app modules, google-genai, pydantic). No new
runtime dependencies.
**Storage**: files: `backend/evals/dataset/` (cases, résumés, postings), `backend/evals/baseline.json`,
`backend/evals/thresholds.json`, `backend/evals/pricing.json`; reports in `backend/evals/results/`
(git-ignored) and CI artifacts.
**Testing**: pytest unit tests for metrics, dataset validation and a smoke run with the fake model.
**Target Platform**: local CLI and GitHub Actions.
**Performance Goals**: one config over the full set in < 15 min on the free tier.
**Constraints**: free-tier rate limits (pacing + retries); no real personal data.

## Constitution Check

| Principle | How | Status |
|---|---|---|
| I. Security & Privacy | Synthetic data only; API key only from env/CI secret; reports contain no secrets | ✅ |
| II. Maintainability | Metrics are pure functions; judge prompts versioned in `backend/evals/prompts/`; prompt versions selected by config (`EXTRACT_PROMPT`, `PLAN_PROMPT`) | ✅ |
| III. Test-First | Unit tests for every metric, dataset schema validation, smoke run with fake model | ✅ |
| IV. Cost control | Pacing, concurrency limit, cost estimate per config; judge optional | ✅ |
| V. Operability | Same structured logs; report records model, prompt versions, timestamps, git SHA | ✅ |
| VI. AI Quality (v1.1.0) | This feature implements it: metrics, judge rules, regression gate | ✅ |

## Project Structure

```text
backend/evals/
├── dataset/
│   ├── cases.json            # labels for every case
│   ├── resumes/*.txt         # synthetic résumés (some with injection twins)
│   └── postings/*.txt        # job postings with gold requirements in cases.json
├── prompts/judge_faithfulness_v1.md, judge_plan_v1.md
├── judge_sanity.json         # known-answer cases for the judge
├── configs.json              # named run configurations
├── pricing.json              # paid-tier $/1M tokens (source + date)
├── thresholds.json           # regression gate
├── baseline.json             # committed metrics of the accepted config
├── dataset.py                # load + validate cases
├── recorder.py               # recording LLM proxy (raw outputs, latency, tokens)
├── metrics.py                # pure metric functions
├── judge.py                  # LLM-as-judge with sanity gate
├── harness.py                # run configs over cases (pacing, retries)
├── report.py                 # Markdown + JSON, baseline diff, gate verdict
└── run_evals.py              # CLI
backend/app/core/config.py    # + extract_prompt / plan_prompt settings
backend/app/prompts/extract_v1.md   # restored for comparison
backend/tests/unit/test_evals.py
.github/workflows/evals.yml   # PR gate + manual comparison
```

## Complexity Tracking

| Decision | Why | Simpler alternative rejected |
|---|---|---|
| Custom harness instead of promptfoo/DeepEval | Must run the full pipeline (verification, scoring, fallbacks), not only a prompt; no Node or extra deps | promptfoo tests single prompts and would bypass the evidence verification being measured |
