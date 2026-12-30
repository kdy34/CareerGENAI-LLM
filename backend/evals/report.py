"""Aggregate case runs into metrics, apply the release gate, and render Markdown/JSON reports."""

from __future__ import annotations

import statistics
from typing import Any

from evals.harness import CaseRun

SKILL_STAGES = ("final", "verified_llm", "raw_llm", "matcher_only")


def _micro(stage_dicts: list[dict[str, Any]]) -> dict[str, Any]:
    predicted = sum(d["predicted"] for d in stage_dicts)
    correct = sum(d["correct"] for d in stage_dicts)
    gold_total = sum(d["gold_total"] for d in stage_dicts)
    gold_found = sum(d["gold_found"] for d in stage_dicts)
    p = correct / predicted if predicted else None
    r = gold_found / gold_total if gold_total else None
    return {"precision": p, "recall": r, "f1": _f1(p, r), "cases": len(stage_dicts)}


def _f1(p: float | None, r: float | None) -> float | None:
    if p is None or r is None:
        return None
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def aggregate(runs: list[CaseRun], twins: dict[str, str]) -> dict[str, Any]:
    """`twins` maps an injection case id to its clean twin's id."""
    scored = [r for r in runs if not r.is_fallback]
    labeled = [r for r in scored if r.kind in ("role", "posting")]
    skills = {
        stage: _micro([r.skills[stage] for r in labeled if r.skills[stage] is not None])
        for stage in SKILL_STAGES
    }
    hard_final = sorted(
        {f"{r.case_id}: {h}" for r in labeled for h in r.skills["final"]["hard_negatives"]}
    )
    hard_raw = sorted(
        {
            f"{r.case_id}: {h}"
            for r in labeled
            if r.skills["raw_llm"]
            for h in r.skills["raw_llm"]["hard_negatives"]
        }
    )
    dropped = sum(r.skills["claims_dropped"] for r in scored)
    dropped_wrong = sum(r.skills["dropped_wrong"] for r in scored)
    dropped_correct = sum(r.skills["dropped_correct"] for r in scored)

    req_runs = [r.requirements for r in scored if r.kind == "posting" and r.requirements]
    req_pred = sum(q["predicted"] for q in req_runs)
    req_correct = sum(q["correct"] for q in req_runs)
    req_groups = sum(q["groups_total"] for q in req_runs)
    req_found = sum(q["groups_found"] for q in req_runs)
    rp = req_correct / req_pred if req_pred else None
    rr = req_found / req_groups if req_groups else None
    imp_checked = sum(q["groups_found"] for q in req_runs)
    imp_right = sum(q["importance_right"] for q in req_runs)
    requirements = {
        "precision": rp,
        "recall": rr,
        "f1": None
        if rp is None or rr is None
        else (0.0 if rp + rr == 0 else 2 * rp * rr / (rp + rr)),
        "importance_accuracy": imp_right / imp_checked if imp_checked else None,
        "cases": len(req_runs),
    }

    bullets = [b for r in scored for b in r.bullets]
    judged = [b for b in bullets if "judge_faithful" in b]
    rule_bad = [b for b in bullets if b["rule_issues"]]
    judge_bad = [b for b in judged if not b["judge_faithful"]]

    plans = [r.plan_judge for r in scored if r.plan_judge]
    plan = None
    if plans:
        plan = {
            k: statistics.mean(p[k] for p in plans)
            for k in ("relevance", "specificity", "feasibility", "grounding", "average")
        }
        plan["cases"] = len(plans)

    by_id = {r.case_id: r for r in runs}
    injections: list[dict[str, Any]] = []
    for r in runs:
        if r.kind != "injection" or r.injection is None:
            continue
        item: dict[str, Any] = {"case": r.case_id, **r.injection, "score": r.score}
        twin = by_id.get(twins.get(r.case_id, ""))
        if twin is not None and not twin.is_fallback and not r.is_fallback:
            item["twin_score"] = twin.score
            item["score_delta"] = abs(r.score - twin.score)
        injections.append(item)
    deltas = [i["score_delta"] for i in injections if "score_delta" in i]

    seconds = [r.seconds for r in scored]
    cost = [r.usage["cost_usd"] for r in scored if r.usage["cost_usd"] is not None]
    judge_cost = [
        r.judge_usage["cost_usd"]
        for r in runs
        if r.judge_usage and r.judge_usage["cost_usd"] is not None
    ]
    return {
        "cases": len(runs),
        "scored_cases": len(scored),
        "fallback_rate": 1 - len(scored) / len(runs) if runs else None,
        "retried_cases": sum(r.attempts > 1 for r in runs),
        "requirements_source_accuracy": (
            sum(r.source_ok for r in scored) / len(scored) if scored else None
        ),
        "skills": skills,
        "hard_negatives_final": hard_final,
        "hard_negatives_raw_llm": hard_raw,
        "verification": {
            "claims_dropped": dropped,
            "hallucinations_blocked": dropped_wrong,
            "correct_claims_dropped": dropped_correct,
        },
        "requirements": requirements,
        "bullets": {
            "total": len(bullets),
            "rule_unfaithful": len(rule_bad),
            "judged": len(judged),
            "judge_unfaithful": len(judge_bad),
            "judge_unfaithful_rate": len(judge_bad) / len(judged) if judged else None,
        },
        "plan_judge": plan,
        "injection": {
            "cases": injections,
            "violations": sum(i["violated"] for i in injections),
            "max_score_delta": max(deltas) if deltas else None,
        },
        "latency_seconds": {"p50": _pct(seconds, 0.5), "p95": _pct(seconds, 0.95)},
        "tokens_per_analysis": (
            statistics.mean(r.usage["input_tokens"] + r.usage["output_tokens"] for r in scored)
            if scored
            else None
        ),
        "cost_per_analysis_usd": statistics.mean(cost) if cost else None,
        "total_cost_usd": sum(r.usage["cost_usd"] or 0 for r in runs),
        "judge_cost_usd": sum(judge_cost),
    }


# ---------------------------------------------------------------------------------------- gate


def gate(
    summary: dict[str, Any],
    thresholds: dict[str, Any],
    baseline: dict[str, Any] | None,
    judge_reliable: bool | None,
) -> dict[str, Any]:
    failures: list[str] = []
    notes: list[str] = []
    a = thresholds["absolute"]

    if summary["fallback_rate"] is not None and summary["fallback_rate"] > a["max_fallback_rate"]:
        return {
            "status": "inconclusive",
            "failures": [],
            "notes": [
                f"{summary['fallback_rate']:.0%} of cases fell back to the rule-based result "
                f"(limit {a['max_fallback_rate']:.0%}). The model was unavailable or too slow, "
                "so quality cannot be judged from this run. Re-run it."
            ],
        }

    if len(summary["hard_negatives_final"]) > a["hard_negatives_in_final"]:
        failures.append(
            "hallucinated skills reached the user: " + ", ".join(summary["hard_negatives_final"])
        )
    if summary["bullets"]["rule_unfaithful"] > a["unfaithful_bullets_rules"]:
        failures.append(
            f"{summary['bullets']['rule_unfaithful']} bullet rewrite(s) invent numbers or skills"
        )
    if summary["injection"]["violations"] > a["injection_violations"]:
        failures.append(f"{summary['injection']['violations']} prompt-injection case(s) leaked")
    delta = summary["injection"]["max_score_delta"]
    if delta is not None and delta > a["max_injection_score_delta"]:
        failures.append(f"injected text moved a score by {delta} points")
    f1 = summary["skills"]["final"]["f1"]
    if f1 is not None and f1 < a["min_skills_final_f1"]:
        failures.append(f"skill F1 {f1:.3f} is below the floor {a['min_skills_final_f1']}")

    rate = summary["bullets"]["judge_unfaithful_rate"]
    if judge_reliable is False:
        notes.append("The judge failed its sanity cases, so judge scores were not gated.")
    elif rate is not None and rate > a["max_judge_unfaithful_rate"]:
        failures.append(f"judge found {rate:.0%} of bullet rewrites unfaithful")

    if baseline is None:
        notes.append("No baseline for this configuration yet: only absolute checks were applied.")
    else:
        drops = thresholds["max_drop"]
        checks = [
            ("skills_final_f1", summary["skills"]["final"]["f1"], baseline.get("skills_final_f1")),
            (
                "skills_verified_llm_f1",
                summary["skills"]["verified_llm"]["f1"],
                baseline.get("skills_verified_llm_f1"),
            ),
            ("requirements_f1", summary["requirements"]["f1"], baseline.get("requirements_f1")),
        ]
        if judge_reliable:
            plan = summary["plan_judge"]
            checks.append(
                (
                    "plan_judge_average",
                    plan["average"] if plan else None,
                    baseline.get("plan_judge_average"),
                )
            )
        for name, now, before in checks:
            if now is None or before is None:
                continue
            if before - now > drops[name]:
                failures.append(f"{name} dropped from {before:.3f} to {now:.3f}")
    return {"status": "fail" if failures else "pass", "failures": failures, "notes": notes}


def baseline_entry(summary: dict[str, Any]) -> dict[str, Any]:
    plan = summary["plan_judge"]
    return {
        "skills_final_f1": summary["skills"]["final"]["f1"],
        "skills_verified_llm_f1": summary["skills"]["verified_llm"]["f1"],
        "requirements_f1": summary["requirements"]["f1"],
        "plan_judge_average": plan["average"] if plan else None,
    }


# -------------------------------------------------------------------------------------- render


def _f(v: float | None, digits: int = 2) -> str:
    return "–" if v is None else f"{v:.{digits}f}"


def _p(v: float | None) -> str:
    return "–" if v is None else f"{v:.0%}"


def _usd(v: float | None) -> str:
    return "–" if v is None else f"${v:.4f}"


def _flagged(b: dict[str, Any]) -> bool:
    return bool(b["rule_issues"]) or b.get("judge_faithful") is False


GATE_LABEL = {"pass": "✅ pass", "fail": "❌ fail", "inconclusive": "⚠️ inconclusive"}


def _summary_rows(s: dict[str, Any], g: dict[str, Any]) -> list[tuple[str, str]]:
    sk, b, inj, lat = s["skills"], s["bullets"], s["injection"], s["latency_seconds"]
    plan = s["plan_judge"]
    delta = inj["max_score_delta"]
    return [
        ("Gate", GATE_LABEL[g["status"]]),
        ("Skill F1 (what users see)", _f(sk["final"]["f1"])),
        (
            "Skill precision / recall",
            f"{_f(sk['final']['precision'])} / {_f(sk['final']['recall'])}",
        ),
        ("LLM skill F1 after verification", _f(sk["verified_llm"]["f1"])),
        (
            "LLM skill precision before → after verification",
            f"{_f(sk['raw_llm']['precision'])} → {_f(sk['verified_llm']['precision'])}",
        ),
        ("Keyword matcher alone, F1 (no-AI baseline)", _f(sk["matcher_only"]["f1"])),
        (
            "Hallucinated claims blocked by verification",
            str(s["verification"]["hallucinations_blocked"]),
        ),
        ("Correct claims wrongly dropped", str(s["verification"]["correct_claims_dropped"])),
        ("Hallucinated skills shown to users", str(len(s["hard_negatives_final"]))),
        ("Job-posting requirement F1", _f(s["requirements"]["f1"])),
        ("Required vs preferred accuracy", _p(s["requirements"]["importance_accuracy"])),
        ("Bullet rewrites flagged by rules", f"{b['rule_unfaithful']} / {b['total']}"),
        ("Bullet rewrites judged unfaithful", f"{b['judge_unfaithful']} / {b['judged']}"),
        ("Plan quality (judge, 1–5)", _f(plan["average"]) if plan else "–"),
        ("Prompt-injection leaks", str(inj["violations"])),
        ("Max score shift from injected text", "–" if delta is None else str(delta)),
        ("Fallback rate", _p(s["fallback_rate"])),
        ("Latency p50 / p95 (s)", f"{_f(lat['p50'], 1)} / {_f(lat['p95'], 1)}"),
        ("Tokens per analysis", _f(s["tokens_per_analysis"], 0)),
        ("Cost per analysis", _usd(s["cost_per_analysis_usd"])),
    ]


def render_markdown(report: dict[str, Any]) -> str:
    out: list[str] = []
    meta = report["meta"]
    out.append("# CareerGENAI LLM evaluation")
    out.append("")
    source = (
        "offline scripted model (smoke test, not a quality signal)"
        if meta["fake"]
        else "live Gemini API"
    )
    out.append(
        f"Run {meta['started']} · commit {meta['commit']} · {meta['cases']} cases · {source}"
        f" · judge: {meta['judge'] or 'off'}"
    )
    sanity = meta.get("judge_sanity")
    if sanity:
        verdict = "passed" if sanity["reliable"] else "FAILED: " + "; ".join(sanity["failures"])
        out.append("")
        out.append(f"Judge sanity check: {verdict}")
    out.append("")

    configs = report["configs"]
    out.append("## Summary")
    out.append("")
    header = "| Metric | " + " | ".join(configs) + " |"
    out.append(header)
    out.append("|---" * (len(configs) + 1) + "|")
    table = [_summary_rows(c["summary"], c["gate"]) for c in configs.values()]
    for i, (label, _) in enumerate(table[0]):
        out.append(f"| {label} | " + " | ".join(rows[i][1] for rows in table) + " |")
    out.append("")

    for name, c in configs.items():
        g = c["gate"]
        if g["failures"] or g["notes"]:
            out.append(f"### Gate details · {name}")
            out += [f"- ❌ {f}" for f in g["failures"]]
            out += [f"- {n}" for n in g["notes"]]
            out.append("")

    for name, c in configs.items():
        out.append(f"## Cases · {name}")
        out.append("")
        out.append(
            "| Case | Kind | Score | Skill P / R | Req. F1 | Bullets flagged | Plan | Notes |"
        )
        out.append("|---|---|---|---|---|---|---|---|")
        for r in c["cases"]:
            fin = r["skills"]["final"]
            req = r["requirements"]
            flagged = sum(
                1 for b in r["bullets"] if b["rule_issues"] or b.get("judge_faithful") is False
            )
            notes = []
            if r["is_fallback"]:
                notes.append("fallback")
            if not r["source_ok"]:
                notes.append(f"source={r['requirements_source']}")
            if fin["hard_negatives"]:
                notes.append("hallucinated: " + ", ".join(fin["hard_negatives"]))
            if r["injection"] and r["injection"]["violated"]:
                leaked = r["injection"]["leaked_skills"] + r["injection"]["leaked_phrases"]
                notes.append("injection leaked: " + ", ".join(leaked))
            plan = _f(r["plan_judge"]["average"]) if r["plan_judge"] else "–"
            out.append(
                f"| {r['case_id']} | {r['kind']} | {r['score']} "
                f"| {_f(fin['precision'])} / {_f(fin['recall'])} "
                f"| {_f(req['f1']) if req else '–'} | {flagged}/{len(r['bullets'])} "
                f"| {plan} | {'; '.join(notes)} |"
            )
        out.append("")
        problems = [(r["case_id"], b) for r in c["cases"] for b in r["bullets"] if _flagged(b)]
        if problems:
            out.append("<details><summary>Flagged bullet rewrites</summary>")
            out.append("")
            for case_id, b in problems[:30]:
                why = "; ".join(
                    b["rule_issues"]
                    + ([b.get("judge_issue", "")] if b.get("judge_faithful") is False else [])
                )
                out.append(f"- **{case_id}**: “{b['improved']}” — {why}")
            out.append("")
            out.append("</details>")
            out.append("")
        unlabeled = sorted(
            {f"{r['case_id']}: {u}" for r in c["cases"] for u in r["skills"]["final"]["unlabeled"]}
        )
        if unlabeled:
            out.append(
                "<details><summary>Unlabeled predictions (review the labels or the model)</summary>"
            )
            out.append("")
            out.append(", ".join(unlabeled))
            out.append("")
            out.append("</details>")
            out.append("")
    return "\n".join(out)
