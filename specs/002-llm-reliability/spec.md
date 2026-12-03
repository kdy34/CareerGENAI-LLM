# Feature Specification: LLM reliability fixes (compact)

**Feature Branch**: `002-llm-reliability` · **Created**: 2026-12-03 · **Status**: Approved
**Input**: Production smoke test showed every analysis falling back to basic rules.

## Findings (from production logs)
1. Plan stage always failed with HTTP 400 "schema at properties.projects.items requires
   unspecified property 'title'": `inline_schema` removed *fields* named `title`, not only the
   JSON-Schema `title` keyword.
2. Primary model returned HTTP 503 "high demand" and the app went straight to the fallback model.
3. Provider error messages were not logged, which hid the cause.

## Requirements
- **FR-001**: Schema flattening MUST keep every property name and only drop schema keywords.
- **FR-002**: On 429/5xx from the primary model, retry once after a short backoff (deadline
  permitting) before using the fallback model.
- **FR-003**: Log the provider's error message (never user content) with each failed call.

## Success Criteria
- **SC-001**: A production analysis completes with `is_fallback=false`.
- **SC-002**: Unit tests cover property named `title` and the transient retry.
