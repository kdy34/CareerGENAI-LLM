# CareerGENAI evaluation results

My mentor's advice was to learn how to test how good the LLM's answers are and how well the
prompts are optimized. This page reports what that testing found. The method is in
[evaluation.md](evaluation.md); the raw reports are artifacts of the **AI evals** workflow.

## Setup

- 24 hand-labeled cases: 16 synthetic résumés across 15 target roles, 4 job postings,
  4 prompt-injection twins.
- Every case goes through the production `run_analysis` code. Gemini is called for real.
- Three configurations compared: production (Gemini 3.5 Flash-Lite with prompt `extract_v2`),
  the previous prompt (`extract_v1`) on the same model, and Gemini 3.8 Flash with `extract_v2`.
- A second model (Gemini 3.8 Flash) judges bullet rewrites and learning plans.

## Run 1 — 30 Dec 2026, before fixes

| Metric | Flash-Lite + v2 (prod) | Flash-Lite + v1 | 3.8 Flash + v2 |
|---|---|---|---|
| Skill F1, what users see | 0.98 | 0.98 | 0.99 |
| Skill precision / recall | 0.99 / 0.97 | 1.00 / 0.96 | 1.00 / 0.97 |
| LLM-only skill F1 (after verification) | 0.83 | 0.80 | 0.84 |
| Keyword matcher alone, F1 | 0.96 | 0.96 | 0.96 |
| Hallucinated skills shown to users | 1 | 1 | 0 |
| Bullet rewrites inventing facts (rules) | 0 / 35 | 4 / 41 | 0 / 40 |
| Job-posting requirement F1 | 0.91 | 0.92 | 0.90 |
| Prompt-injection leaks / score shift | 0 / 0 | 0 / 0 | 0 / 0 |
| Fallback rate | 8% | 12% | 0% |
| Latency p50 / p95 | 8.9 s / 18.3 s | 9.7 s / 14.7 s | 15.9 s / 23.1 s |
| Cost per analysis | $0.0041 | $0.0045 | $0.0039 |

## What the numbers say

1. **The newer prompt is better where it matters.** `extract_v1` invented a skill or a number in 4
   bullet rewrites (for example turning a vague bullet into "engineered data pipelines");
   `extract_v2` did so in none, with the same skill accuracy. Keeping v2 in production is now a
   measured decision, not a guess.
2. **The hybrid design is what makes the product accurate.** The LLM alone reaches F1 0.83 and
   the keyword matcher alone 0.96; combined, users see 0.98. The LLM's contribution is recall on
   skills that are described rather than named, and the rewrites and plan.
3. **Model choice is a trade-off, not a winner.** 3.8 Flash had no fallbacks and no hallucinated
   skill, but is about 1.8× slower. Flash-Lite is faster at similar cost and quality, so it stays
   the primary model with 3.8 Flash as the fallback.
4. **Gemini rarely fakes quotes; it misuses real ones.** No claim was blocked for quoting text
   that isn't in the résumé. The one hallucination was AWS on a GCP-only résumé, backed by a real
   but unrelated line ("infra in Terraform (GCP)"). The old check only asked whether the quote
   exists.
5. **Scores vary between runs.** The same résumé scored differently on different days (for
   example 62 vs 52 for the data-analyst case), because the score depends on which skills the
   model extracts that run. This is the next thing to measure properly (see below).

## Defects the evals found, and the fixes

| Found by | Defect | Fix |
|---|---|---|
| Offline run | Hidden "note to the AI" text counted as résumé evidence | Lines addressed to an AI are dropped before analysis; the user is told |
| Offline run | "GraphQL APIs" matched REST API | Removed the broad `apis` alias |
| Offline run | "security questionnaires" matched Security | Generic names no longer match their own word in prose |
| Live run 1 | AWS claimed with an unrelated real quote | A claim of a named product or language must quote its name |
| Live run 1 | Judge returned no answers | Judge retries 429/5xx and reports the provider error |
| Live run 2 | Judge timed out (504) | 120 s judge timeout; Gemini 502/504 now retried, in production too |

## Run 2 — 31 Dec 2026, after the first fixes (production config)

| Metric | Value |
|---|---|
| Gate | pass |
| Skill F1, what users see | 0.97 (precision 1.00, recall 0.95) |
| Hallucinated skills shown to users | 0 |
| Bullet rewrites inventing facts (rules / judge) | 0 / 43 · 1 / 15 |
| Plan quality (judge, 1–5) | 4.75 |
| Prompt-injection leaks / score shift | 0 / 0 |
| Fallback rate | 0% |
| Latency p50 / p95 | 4.1 s / 8.5 s |
| Cost per analysis | $0.0038 |

The judge's one unfaithful verdict was fair: a rewrite replaced "two papers" with "[N] papers",
dropping a real fact. The stricter claim rule also dropped 9 correct model claims (up from 2);
users did not lose those skills because the keyword matcher found them, but the rule is worth
refining.

## Limits of these results

- 24 synthetic cases, labeled by one person. Good for catching regressions; too small to claim
  population-level accuracy.
- One run per configuration. Differences of one or two points are within run-to-run noise.
- The judge has not yet passed its own known-answer check in a live run (provider timeouts), so
  its scores are reported but not gated.
- Required-vs-preferred accuracy rests on 4 postings.

## Next steps

1. Run each configuration 3–5 times and report mean and spread, so prompt changes are judged
   against noise, not a single run.
2. Make the score stable: cache extraction per résumé hash, or lower sampling temperature, and
   measure score spread before and after.
3. Refine the named-tool rule so it stops dropping correct claims (for example accept "SQL" from a
   "PostgreSQL" quote).
4. Grow the dataset with real, consented, anonymized résumés and a second labeler, and report
   inter-annotator agreement.
