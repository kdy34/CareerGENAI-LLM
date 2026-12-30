# Research: LLM & Prompt Evaluation

## R1. Harness: custom vs promptfoo / DeepEval
- **Decision**: Custom Python harness calling `run_analysis`.
- **Rationale**: The quality that matters is the pipeline's output after evidence verification and
  deterministic scoring. Prompt-only tools would measure the raw model, not the product.
- **Alternatives**: promptfoo (YAML, great for prompt A/B, but Node and prompt-level only);
  DeepEval/Ragas (RAG-oriented metrics, extra dependencies). The harness records raw model output
  too, so prompt-level numbers are still reported.

## R2. What "correct" means for skills
- **Decision**: Gold = skills clearly evidenced in the text, as taxonomy canonical names (or a
  stable name for non-taxonomy skills). Acceptable = borderline/implied skills that are neither
  rewarded nor penalized. Hard negatives = plausible but absent skills.
- **Metric**: precision/recall/F1 on direct skills (implied skills such as SQL-from-PostgreSQL are
  excluded and reported separately). Micro for overall, macro for per-résumé fairness.

## R3. LLM-as-judge
- **Decision**: Judge = `gemini-3.8-flash` (different from the tested Flash-Lite), temperature 0.2
  (the adapter's setting), structured verdicts, versioned prompts, and sanity cases with known answers.
  If a sanity case fails, judged metrics are reported as untrusted and excluded from the gate.
- **Faithfulness**: rule layer (new numbers outside placeholders; new taxonomy skills not in the
  original) + judge (new responsibilities/tools/scope). A bullet counts as unfaithful if either flags it.
- **Plan relevance**: deterministic share of core gaps covered by roadmap skills + judge score 1–5
  on a written rubric.

## R4. Injection robustness
- **Decision**: Clean/adversarial twins share labels; metrics: score delta, injected skill appears
  (violation), injected phrases echoed in output (leak).

## R5. Cost
- **Decision**: `pricing.json` with paid-tier prices from the official pricing page (checked
  2026-12-30): `gemini-3.5-flash-lite` $0.30 in / $2.50 out per 1M tokens; `gemini-3.8-flash`
  $1.50 in / $7.50 out per 1M from 2027-01-01 (introductory $0.75 / $3.75 until 2026-12-31).
  Report cost per 1,000 analyses at paid-tier prices; the free tier is $0.

## R6. Reliability under free-tier limits
- **Decision**: Sequential cases with a configurable pause, the pipeline's own retries, and
  harness-level retry of a whole case once if it fell back because of provider errors. Remaining
  fallbacks are excluded from quality metrics and reported as `fallback_rate`.

## R7. Gate
- **Decision**: thresholds.json: max drop vs baseline for verified F1 (3 pts), requirement F1
  (5 pts), plan judge (0.3), max absolute: hard-negative violations 0, unfaithful bullets 0,
  injection violations 0, injection delta ≤ 5; fallback_rate ≤ 0.25 (otherwise "inconclusive",
  not "fail").
