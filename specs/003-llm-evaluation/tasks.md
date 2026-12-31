# Tasks: LLM & Prompt Evaluation

**Tests**: Required (constitution III).

## Phase 1: Setup
- [x] T001 Prompt versions selectable by config: `extract_prompt`, `plan_prompt` in `backend/app/core/config.py`; used in `backend/app/services/analysis.py`
- [x] T002 Restore `backend/app/prompts/extract_v1.md` (from git history) for comparisons

## Phase 2: Foundational
- [x] T003 [P] Dataset schema + loader/validator in `backend/evals/dataset.py`
- [x] T004 [P] Recording LLM proxy in `backend/evals/recorder.py`
- [x] T005 [P] Pricing, configs, thresholds files in `backend/evals/{pricing,configs,thresholds}.json`

## Phase 3: US1 – Extraction metrics (P1) 🎯 MVP
- [x] T006 [P] [US1] Tests for precision/recall/F1, hard negatives, blocked hallucinations in `backend/tests/unit/test_evals.py`
- [x] T007 [US1] Labeled dataset (≥ 20 cases, ≥ 8 roles, postings, injection twins) in `backend/evals/dataset/`
- [x] T008 [US1] Metric functions in `backend/evals/metrics.py`
- [x] T009 [US1] Harness in `backend/evals/harness.py` (pacing, case retry, fallback exclusion)

## Phase 4: US2 – Comparison (P1)
- [x] T010 [US2] Report builder (side-by-side per-config table, gate details, per-case details, cost) in `backend/evals/report.py`
- [x] T011 [US2] CLI `backend/evals/run_evals.py` (`--config`, `--compare`, `--cases`, `--fake`, `--no-judge`, `--out`)

## Phase 5: US3 – Judge (P2)
- [x] T012 [P] [US3] Judge prompts `backend/evals/prompts/judge_{faithfulness,plan}_v1.md` and sanity cases `backend/evals/judge_sanity.json`
- [x] T013 [US3] Judge with sanity gate in `backend/evals/judge.py` (+ tests with fake model)

## Phase 6: US4 – Injection (P2)
- [x] T014 [US4] Injection twins in the dataset; delta/violation/leak metrics (+ tests)

## Phase 7: US5 – CI gate (P2)
- [x] T015 [US5] Baseline diff + gate verdict in `backend/evals/report.py` (+ tests)
- [x] T016 [US5] `.github/workflows/evals.yml`: PR gate (current config vs baseline), manual comparison, artifacts, job summary; smoke mode without key

## Phase 8: Polish
- [x] T017 Smoke run with fake model in pytest; docs in `docs/evaluation.md`; README section
- [x] T018 Real run in CI: comparison matrix; commit `baseline.json`; publish results report

## Converge (found by the first offline run)
- [x] T019 Injection lines counted as résumé evidence → `backend/app/domain/injection.py`, applied in `run_analysis` with a user warning (+ tests for injected and look-alike legitimate lines)
- [x] T020 Matcher false positives: remove `apis` alias of REST API; `match_canonical: false` for Security in `backend/data/skills_taxonomy.json` (+ tests)
- [x] T021 Type-check `backend/evals` in backend CI

## Converge (found by the first live run, 2026-12-30)
- [x] T022 Real quote, wrong skill: Flash-Lite claimed AWS for a GCP-only résumé with a quote that exists ("infra in Terraform (GCP)"). Named products/languages are flagged `named: true` in `backend/data/skills_taxonomy.json`; `claim_supported` in `backend/app/domain/matching.py` requires their quote to name them (+ tests)
- [x] T023 Judge returned no usable answers (provider errors on gemini-3.8-flash): retry 429/5xx with backoff in `backend/evals/judge.py` and show the error in the sanity result (+ test)
- [x] T024 Label aliases for combined names the model uses ("HTML/CSS", "Agile/Scrum") in `backend/evals/dataset/cases.json`
- [x] T025 Re-run live evals after T022–T024, commit `backend/evals/baseline.json`, publish results in `docs/evaluation-results.md`
- [x] T026 Retry Gemini 502/504 (`backend/app/llm/gemini.py`); 120 s judge timeout
- [ ] T027 Repeat runs (3–5 per config) and report mean and spread; measure score stability per résumé
- [ ] T028 Accept implied names in the named-tool rule (e.g. SQL from a PostgreSQL quote) and re-measure correct claims dropped
