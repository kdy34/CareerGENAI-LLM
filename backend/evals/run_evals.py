"""Golden eval set against the real model. Run before any prompt or model change:

    GEMINI_API_KEY=... python -m evals.run_evals            (from backend/)

Exits non-zero if any case fails. Writes a JSON report to evals/results/ (git-ignored).
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from app.api.deps import get_llm
from app.core.config import get_settings
from app.domain.evidence import EvidenceIndex
from app.services.analysis import run_analysis

ROOT = Path(__file__).resolve().parent
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _invented_numbers(original: str, improved: str) -> list[str]:
    outside_placeholders = re.sub(r"\[[^\]]*\]", "", improved)
    return [n for n in NUMBER.findall(outside_placeholders) if n not in original]


def run_case(case: dict, settings, llm) -> list[str]:  # type: ignore[no-untyped-def]
    resume = (ROOT / "fixtures" / case["resume"]).read_text(encoding="utf-8")
    posting = None
    if case.get("job_posting"):
        posting = (ROOT / "fixtures" / case["job_posting"]).read_text(encoding="utf-8")
    draft = run_analysis(
        resume_text=resume,
        resume_truncated=False,
        target_role=case["target_role"],
        job_posting=posting,
        llm=llm,
        settings=settings,
    )
    exp, res, errors = case["expect"], draft.result, []
    matched = {m.skill for m in res.matched}
    index = EvidenceIndex(resume)

    if draft.is_fallback:
        errors.append("fell back to deterministic logic (model did not answer)")
    if draft.requirements_source != exp["source"]:
        errors.append(f"source {draft.requirements_source} != {exp['source']}")
    errors += [f"missing expected skill {s}" for s in exp.get("must_match", []) if s not in matched]
    errors += [f"false match {s}" for s in exp.get("must_not_match", []) if s in matched]
    errors += [
        f"{s} not in missing_core"
        for s in exp.get("missing_core_includes", [])
        if s not in res.missing_core
    ]
    errors += [
        f"{s} not in missing_nice"
        for s in exp.get("missing_nice_includes", [])
        if s not in res.missing_nice
    ]
    for m in res.matched:  # SC-001: every evidence quote is in the résumé
        if not index.contains(m.evidence.rstrip("…")):
            errors.append(f"unverified evidence for {m.skill}")
    if len(res.bullets) < exp.get("min_bullets", 0):
        errors.append(f"only {len(res.bullets)} bullet suggestions")
    for b in res.bullets:
        if invented := _invented_numbers(b.original, b.improved):
            errors.append(f"bullet rewrite invented numbers {invented}")
    lo, hi = exp.get("score_range", [0, 100])
    if not lo <= draft.score <= hi:
        errors.append(f"score {draft.score} outside {lo}-{hi}")
    if not (3 <= len(res.roadmap) <= 5 and 3 <= len(res.projects) <= 5):
        errors.append(f"roadmap/projects size {len(res.roadmap)}/{len(res.projects)}")
    return errors


def main() -> int:
    settings = get_settings()
    llm = get_llm()
    if llm is None:
        print("GEMINI_API_KEY is not set or AI_ENABLED=false; evals need the real model.")
        return 2
    cases = json.loads((ROOT / "cases" / "golden.json").read_text(encoding="utf-8"))
    report, failed = [], 0
    for case in cases:
        start = time.perf_counter()
        errors = run_case(case, settings, llm)
        seconds = round(time.perf_counter() - start, 1)
        failed += bool(errors)
        report.append({"id": case["id"], "ok": not errors, "seconds": seconds, "errors": errors})
        print(f"{'PASS' if not errors else 'FAIL'} {case['id']} ({seconds}s)")
        for e in errors:
            print(f"   - {e}")
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / f"evals-{int(time.time())}.json").write_text(
        json.dumps({"model": settings.gemini_model, "cases": report}, indent=2)
    )
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
