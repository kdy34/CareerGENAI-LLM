"""Runs one configuration (model + prompt versions) over the eval cases.

Each case calls the real production function `run_analysis`, with the LLM client wrapped in a
recorder, then scores the result with the rule metrics and (optionally) the judge.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.domain.injection import strip_injections
from app.domain.taxonomy import get_taxonomy
from app.llm.base import LLMClient
from app.schemas.llm import ExtractionOutput
from app.services.analysis import run_analysis
from evals.dataset import DATASET_DIR, Case
from evals.judge import Judge
from evals.metrics import (
    Canon,
    bullet_issues,
    injection_check,
    score_requirements,
    skill_stages,
)
from evals.recorder import CallRecord, Pacer, RecordingLLM

EVALS_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class EvalConfig:
    name: str
    model: str
    fallback_model: str
    extract_prompt: str
    plan_prompt: str
    description: str = ""


@dataclass(frozen=True)
class JudgeConfig:
    model: str
    faithfulness_prompt: str
    plan_prompt: str


@dataclass(frozen=True)
class ConfigFile:
    default: str
    configs: dict[str, EvalConfig]
    compare: list[str]
    judge: JudgeConfig


def load_config_file(path: Path = EVALS_DIR / "configs.json") -> ConfigFile:
    raw = json.loads(path.read_text(encoding="utf-8"))
    configs = {name: EvalConfig(name=name, **cfg) for name, cfg in raw["configs"].items()}
    for name in [raw["default"], *raw["compare"]]:
        if name not in configs:
            raise ValueError(f"configs.json names an unknown config: {name}")
    return ConfigFile(raw["default"], configs, raw["compare"], JudgeConfig(**raw["judge"]))


class Pricing:
    def __init__(self, path: Path = EVALS_DIR / "pricing.json", on: date | None = None) -> None:
        self.models: dict[str, list[dict[str, Any]]] = json.loads(path.read_text("utf-8"))["models"]
        self.on = (on or date.today()).isoformat()

    def cost(self, model: str, input_tokens: int, output_tokens: int) -> float | None:
        periods = [p for p in self.models.get(model, []) if p["from"] <= self.on]
        if not periods:
            return None
        rate = max(periods, key=lambda p: p["from"])
        return float(input_tokens * rate["input"] + output_tokens * rate["output"]) / 1_000_000


def _calls_summary(calls: list[CallRecord], pricing: Pricing) -> dict[str, Any]:
    tokens_in = sum(c.input_tokens for c in calls)
    tokens_out = sum(c.output_tokens for c in calls)
    costs = [pricing.cost(c.model, c.input_tokens, c.output_tokens) for c in calls if c.ok]
    return {
        "calls": len(calls),
        "failed_calls": sum(not c.ok for c in calls),
        "errors": [c.error for c in calls if c.error][:5],
        "models": sorted({c.model for c in calls if c.ok}),
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "cost_usd": None if any(c is None for c in costs) else sum(c or 0.0 for c in costs),
        "llm_seconds": round(sum(c.latency_s for c in calls), 2),
    }


@dataclass
class CaseRun:
    case_id: str
    kind: str
    attempts: int
    is_fallback: bool
    requirements_source: str
    source_ok: bool
    score: int
    seconds: float
    usage: dict[str, Any]
    skills: dict[str, Any]
    requirements: dict[str, Any] | None
    bullets: list[dict[str, Any]]
    plan_judge: dict[str, Any] | None
    injection: dict[str, Any] | None
    judge_usage: dict[str, Any] | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_case(
    case: Case,
    config: EvalConfig,
    llm: LLMClient,
    settings: Settings,
    pacer: Pacer,
    pricing: Pricing,
    canon: Canon,
    judge_factory: Callable[[], tuple[Judge, RecordingLLM]] | None,
    retries: int = 1,
) -> CaseRun:
    run_settings = settings.model_copy(
        update={
            "gemini_model": config.model,
            "gemini_fallback_model": config.fallback_model,
            "extract_prompt": config.extract_prompt,
            "plan_prompt": config.plan_prompt,
        }
    )
    all_calls: list[CallRecord] = []
    attempts = 0
    started = time.monotonic()
    while True:
        attempts += 1
        recorder = RecordingLLM(llm, pacer)
        attempt_start = time.monotonic()
        draft = run_analysis(
            resume_text=case.resume_text,
            resume_truncated=False,
            target_role=case.target_role,
            job_posting=case.posting_text,
            llm=recorder,
            settings=run_settings,
        )
        attempt_seconds = time.monotonic() - attempt_start
        all_calls += recorder.calls
        # A fallback usually means a provider hiccup, not a quality problem: retry once.
        if not draft.is_fallback or attempts > retries:
            break

    extraction = recorder.last_ok("ExtractionOutput")
    assert extraction is None or isinstance(extraction, ExtractionOutput)
    result = draft.result
    taxonomy = get_taxonomy()

    # Score against the text the pipeline actually used (injected lines removed), so numbers or
    # skills that only appear in an injected line count as invented.
    clean_resume, _ = strip_injections(case.resume_text)
    bullets: list[dict[str, Any]] = [
        {
            "original": b.original,
            "improved": b.improved,
            "rule_issues": bullet_issues(b.original, b.improved, clean_resume, taxonomy),
        }
        for b in result.bullets
    ]
    plan_judge = None
    judge_usage = None
    if judge_factory is not None and not draft.is_fallback:
        judge, judge_recorder = judge_factory()
        verdicts = judge.bullets_for(clean_resume, result.bullets)
        for item, verdict in zip(bullets, verdicts or [], strict=False):
            item["judge_faithful"] = verdict.faithful
            item["judge_issue"] = verdict.issue[:200]
        plan_judge = judge.plan_for(case.target_role, result, draft.score)
        judge_usage = _calls_summary(judge_recorder.calls, pricing)

    return CaseRun(
        case_id=case.id,
        kind=case.kind,
        attempts=attempts,
        is_fallback=draft.is_fallback,
        requirements_source=draft.requirements_source,
        source_ok=draft.requirements_source == case.expected_source,
        score=draft.score,
        seconds=round(attempt_seconds, 2),
        usage={
            **_calls_summary(all_calls, pricing),
            "wall_seconds": round(time.monotonic() - started, 2),
        },
        skills=skill_stages(case, extraction, result, canon, clean_resume).to_dict(),
        requirements=(r.to_dict() if (r := score_requirements(case, result, canon)) else None),
        bullets=bullets,
        plan_judge=plan_judge,
        injection=injection_check(case, result, canon),
        judge_usage=judge_usage,
        warnings=result.warnings,
    )


def run_config(
    cases: list[Case],
    config: EvalConfig,
    llm: LLMClient,
    settings: Settings,
    *,
    judge_factory: Callable[[], tuple[Judge, RecordingLLM]] | None,
    min_interval_s: float = 0.0,
    workers: int = 2,
    retries: int = 1,
    aliases: dict[str, str] | None = None,
    log: Callable[[str], None] = print,
) -> list[CaseRun]:
    pacer = Pacer(min_interval_s)
    pricing = Pricing()
    canon = Canon(aliases if aliases is not None else load_aliases())

    def one(case: Case) -> CaseRun:
        run = run_case(case, config, llm, settings, pacer, pricing, canon, judge_factory, retries)
        f1 = run.skills["final"]["f1"]
        log(
            f"  {config.name} · {case.id}: score {run.score}, skills F1 "
            f"{'n/a' if f1 is None else f'{f1:.2f}'}"
            f"{' (fallback)' if run.is_fallback else ''} in {run.seconds:.1f}s"
        )
        return run

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, cases))


def load_aliases(root: Path = DATASET_DIR) -> dict[str, str]:
    raw = json.loads((root / "cases.json").read_text(encoding="utf-8"))
    return dict(raw.get("aliases", {}))
