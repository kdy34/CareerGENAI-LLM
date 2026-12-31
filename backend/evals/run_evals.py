"""CareerGENAI LLM evaluation CLI. Run from backend/.

    # Offline smoke test (no key, scripted model): proves the harness works
    python -m evals.run_evals --fake

    # Production config against the real model, with the judge, gated against the baseline
    GEMINI_API_KEY=... python -m evals.run_evals --gate

    # Compare prompt and model versions side by side (configs.json "compare")
    GEMINI_API_KEY=... python -m evals.run_evals --compare

Writes evals/results/<timestamp>/report.json and report.md (git-ignored). Exit code 1 when the
gate fails, 2 when it is inconclusive (too many fallbacks) and --strict is set.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from evals.dataset import load_cases
from evals.harness import EVALS_DIR, load_aliases, load_config_file, run_config
from evals.judge import Judge
from evals.recorder import Pacer, RecordingLLM
from evals.report import aggregate, baseline_entry, gate, render_markdown


def _parse(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        prog="python -m evals.run_evals", description=__doc__.split("\n")[0]
    )
    ap.add_argument("--config", action="append", help="config name from configs.json (repeatable)")
    ap.add_argument(
        "--compare", action="store_true", help="run every config in configs.json 'compare'"
    )
    ap.add_argument("--cases", help="comma-separated case ids (default: all)")
    ap.add_argument("--fake", action="store_true", help="offline scripted model; no API key needed")
    ap.add_argument("--no-judge", action="store_true", help="skip LLM-as-judge scoring")
    ap.add_argument("--gate", action="store_true", help="exit non-zero when the release gate fails")
    ap.add_argument(
        "--strict", action="store_true", help="with --gate, also fail when inconclusive"
    )
    ap.add_argument(
        "--write-baseline", action="store_true", help="save these results as baseline.json"
    )
    ap.add_argument("--workers", type=int, default=2, help="cases run in parallel (default 2)")
    ap.add_argument("--pace", type=float, default=1.0, help="min seconds between model calls")
    ap.add_argument("--out", type=Path, default=EVALS_DIR / "results", help="output folder")
    return ap.parse_args(argv)


def _one_line(text: str) -> str:
    return text.replace("%", "%25").replace("\r", " ").replace("\n", " ")[:900]


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    cfg_file = load_config_file()
    names = cfg_file.compare if args.compare else (args.config or [cfg_file.default])
    unknown = [n for n in names if n not in cfg_file.configs]
    if unknown:
        print(f"Unknown config(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    only = {c.strip() for c in args.cases.split(",")} if args.cases else None
    cases = load_cases(only=only)
    twins = {c.id: c.twin_of for c in cases if c.twin_of}

    settings = get_settings()
    if args.fake:
        from evals.fake import scripted_client

        llm: Any = scripted_client()
        judge_llm: Any = scripted_client()
        pace = 0.0
    else:
        if settings.gemini_api_key is None:
            print(
                "GEMINI_API_KEY is not set. Use --fake for an offline smoke run.", file=sys.stderr
            )
            return 2
        from app.llm.gemini import GeminiClient

        key = settings.gemini_api_key.get_secret_value()
        llm = GeminiClient(
            key,
            max_output_tokens=settings.llm_max_output_tokens,
            thinking_level=settings.gemini_thinking_level,
        )
        judge_llm = GeminiClient(key, max_output_tokens=4096, thinking_level="low")
        pace = args.pace

    judge_cfg = cfg_file.judge
    judge_pacer = Pacer(pace)

    def judge_factory() -> tuple[Judge, RecordingLLM]:
        recorder = RecordingLLM(judge_llm, judge_pacer)
        return (
            Judge(recorder, judge_cfg.model, judge_cfg.faithfulness_prompt, judge_cfg.plan_prompt),
            recorder,
        )

    use_judge = not args.no_judge
    judge_label = None
    if use_judge:
        versions = Judge(
            judge_llm, judge_cfg.model, judge_cfg.faithfulness_prompt, judge_cfg.plan_prompt
        ).versions
        judge_label = f"{judge_cfg.model} ({', '.join(versions.values())})"
    sanity = None
    if use_judge:
        print(f"Checking the judge ({judge_cfg.model}) on known-answer cases…")
        sanity = judge_factory()[0].sanity()
        print("  reliable" if sanity["reliable"] else f"  UNRELIABLE: {sanity['failures']}")

    started = datetime.now(UTC)
    report: dict[str, Any] = {
        "meta": {
            "started": started.strftime("%Y-%m-%d %H:%M UTC"),
            "commit": os.environ.get("GITHUB_SHA", "local")[:12],
            "fake": args.fake,
            "cases": len(cases),
            "judge": judge_label,
            "judge_sanity": sanity,
        },
        "configs": {},
    }
    thresholds = json.loads((EVALS_DIR / "thresholds.json").read_text(encoding="utf-8"))
    baseline_path = EVALS_DIR / "baseline.json"
    baseline = json.loads(baseline_path.read_text("utf-8")) if baseline_path.exists() else {}

    aliases = load_aliases()
    for name in names:
        config = cfg_file.configs[name]
        print(f"Running {name}: {config.model} · {config.extract_prompt} · {config.plan_prompt}")
        t0 = time.monotonic()
        runs = run_config(
            cases,
            config,
            llm,
            settings,
            judge_factory=judge_factory if use_judge else None,
            min_interval_s=pace,
            workers=args.workers,
            aliases=aliases,
        )
        summary = aggregate(runs, twins)
        summary["wall_seconds"] = round(time.monotonic() - t0, 1)
        summary["self_judged"] = use_judge and judge_cfg.model == config.model
        result_gate = gate(
            summary,
            thresholds,
            None if args.fake else baseline.get("configs", {}).get(name),
            sanity["reliable"] if sanity else None,
        )
        report["configs"][name] = {
            "config": config.__dict__,
            "summary": summary,
            "gate": result_gate,
            "cases": [r.to_dict() for r in runs],
        }

    out_dir = args.out / started.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2, default=str), "utf-8")
    markdown = render_markdown(report)
    (out_dir / "report.md").write_text(markdown, "utf-8")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")
    print(f"\nReport: {out_dir / 'report.md'}")

    if args.write_baseline:
        if args.fake:
            print("Refusing to write a baseline from the offline scripted model.", file=sys.stderr)
            return 2
        data = {
            "generated": report["meta"]["started"],
            "commit": report["meta"]["commit"],
            "cases": len(cases),
            "configs": {
                **baseline.get("configs", {}),
                **{n: baseline_entry(c["summary"]) for n, c in report["configs"].items()},
            },
        }
        baseline_path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
        print(f"Baseline written: {baseline_path}")

    statuses = [c["gate"]["status"] for c in report["configs"].values()]
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for n, c in report["configs"].items():
        print(f"Gate {n}: {c['gate']['status']}")
        if in_actions:  # annotations show on the PR and in the checks API, not only the summary
            for failure in c["gate"]["failures"]:
                print(f"::error title=Eval gate failed ({n})::{_one_line(failure)}")
            for note in c["gate"]["notes"]:
                print(f"::notice title=Eval gate ({n})::{_one_line(note)}")
    if args.gate:
        if "fail" in statuses:
            return 1
        if args.strict and "inconclusive" in statuses:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
