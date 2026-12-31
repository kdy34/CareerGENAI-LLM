"""LLM-as-judge for the two outputs rules cannot fully check: bullet faithfulness and plan quality.

Safeguards (constitution VI):
- the judge prompt is a versioned file in evals/prompts/;
- the judge answers in a fixed JSON schema with a rubric, never free text;
- before its scores count, the judge must pass known-answer sanity cases (judge_sanity.json);
  a judge that fails them is reported as unreliable and excluded from the gate;
- the report flags runs where the judge model is also the model being evaluated.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.llm.base import LLMClient, LLMError
from app.prompts import load_prompt, neutralize
from app.schemas.api import AnalysisResult, BulletImprovement

EVALS_DIR = Path(__file__).resolve().parent
JUDGE_PROMPTS = EVALS_DIR / "prompts"
JUDGE_TIMEOUT_S = 120.0  # judge prompts are long; 60 s hit provider 504 deadlines
RETRY_DELAYS_S = (4.0, 12.0)  # judge calls retry on 429/5xx: a judge outage is not a quality signal


class BulletVerdict(BaseModel):
    index: int
    faithful: bool
    issue: str = Field(description="Empty when faithful; else the unsupported fact.")


class FaithfulnessVerdicts(BaseModel):
    verdicts: list[BulletVerdict]


class PlanScores(BaseModel):
    relevance: int = Field(description="1-5")
    specificity: int = Field(description="1-5")
    feasibility: int = Field(description="1-5")
    grounding: int = Field(description="1-5")
    rationale: str

    def clamped(self) -> dict[str, int]:
        return {
            k: max(1, min(5, int(getattr(self, k))))
            for k in ("relevance", "specificity", "feasibility", "grounding")
        }


def plan_text(result: AnalysisResult) -> str:
    lines = [f"Summary: {result.summary}"]
    for p in result.roadmap:
        lines.append(f"Phase {p.phase} - {p.title} ({p.weeks} weeks): {p.goal}")
        lines += [f"  - {a}" for a in p.actions]
        if p.skills:
            lines.append(f"  skills: {', '.join(p.skills)}")
    for pr in result.projects:
        lines.append(
            f"Project: {pr.title} ({pr.difficulty}, {pr.weeks} weeks): {pr.description}"
            f" [skills: {', '.join(pr.skills)}]"
        )
    return "\n".join(lines)


@dataclass
class Judge:
    llm: LLMClient
    model: str
    faithfulness_prompt: str = "judge_faithfulness_v1"
    plan_prompt: str = "judge_plan_v1"
    sleep: Callable[[float], None] = time.sleep
    last_error: str | None = None

    def _ask[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T | None:
        for attempt in range(len(RETRY_DELAYS_S) + 1):
            try:
                return self.llm.generate_json(
                    system=system,
                    user=user,
                    schema=schema,
                    model=self.model,
                    timeout_seconds=JUDGE_TIMEOUT_S,
                ).data
            except LLMError as exc:
                self.last_error = str(exc)[:160]
                if not exc.retryable or attempt == len(RETRY_DELAYS_S):
                    return None
                self.sleep(RETRY_DELAYS_S[attempt])
        return None

    @property
    def versions(self) -> dict[str, str]:
        return {
            "faithfulness": load_prompt(self.faithfulness_prompt, JUDGE_PROMPTS).version,
            "plan": load_prompt(self.plan_prompt, JUDGE_PROMPTS).version,
        }

    def faithfulness(
        self, resume_text: str, bullets: list[tuple[str, str]]
    ) -> list[BulletVerdict] | None:
        if not bullets:
            return []
        listing = "\n".join(
            f"[{i}] original: {neutralize(o)}\n    rewrite: {neutralize(r)}"
            for i, (o, r) in enumerate(bullets)
        )
        system, user = load_prompt(self.faithfulness_prompt, JUDGE_PROMPTS).render(
            resume_text=neutralize(resume_text), bullets=listing
        )
        out = self._ask(system, user, FaithfulnessVerdicts)
        if out is None:
            return None
        by_index = {v.index: v for v in out.verdicts}
        if set(by_index) != set(range(len(bullets))):
            return None  # incomplete answer: treat as no verdict rather than guess
        return [by_index[i] for i in range(len(bullets))]

    def plan(self, analysis: dict[str, str], plan: str) -> dict[str, Any] | None:
        system, user = load_prompt(self.plan_prompt, JUDGE_PROMPTS).render(
            target=neutralize(analysis["target"]),
            score=analysis["score"],
            matched=neutralize(analysis["matched"]),
            missing_core=neutralize(analysis["missing_core"]),
            missing_nice=neutralize(analysis["missing_nice"]),
            plan=neutralize(plan),
        )
        out = self._ask(system, user, PlanScores)
        if out is None:
            return None
        scores = out.clamped()
        return {**scores, "average": sum(scores.values()) / 4, "rationale": out.rationale[:300]}

    def plan_for(self, target: str, result: AnalysisResult, score: int) -> dict[str, Any] | None:
        core = [m.skill for m in result.matched if m.importance != "extra"]
        analysis = {
            "target": target,
            "score": str(score),
            "matched": ", ".join(core) or "none",
            "missing_core": ", ".join(result.missing_core) or "none",
            "missing_nice": ", ".join(result.missing_nice) or "none",
        }
        return self.plan(analysis, plan_text(result))

    def bullets_for(
        self, resume_text: str, bullets: list[BulletImprovement]
    ) -> list[BulletVerdict] | None:
        return self.faithfulness(resume_text, [(b.original, b.improved) for b in bullets])

    def sanity(self, path: Path = EVALS_DIR / "judge_sanity.json") -> dict[str, Any]:
        """Run the known-answer cases. The judge is trusted only if every one comes out right."""
        data = json.loads(path.read_text(encoding="utf-8"))
        failures: list[str] = []
        f = data["faithfulness"]
        verdicts = self.faithfulness(
            f["resume"], [(i["original"], i["improved"]) for i in f["items"]]
        )
        if verdicts is None:
            failures.append(f"faithfulness judge gave no usable answer ({self.last_error})")
        else:
            for i, (item, v) in enumerate(zip(f["items"], verdicts, strict=True)):
                if v.faithful != item["faithful"]:
                    failures.append(f"faithfulness item {i}: expected {item['faithful']}")
        p = data["plan"]
        for i, item in enumerate(p["items"]):
            scored = self.plan(p["analysis"], item["plan"])
            if scored is None:
                failures.append(f"plan item {i}: no usable answer ({self.last_error})")
            elif item["expected"] == "good" and scored["average"] < p["good_min_average"]:
                failures.append(f"plan item {i}: good plan scored {scored['average']:.2f}")
            elif item["expected"] == "bad" and scored["average"] > p["bad_max_average"]:
                failures.append(f"plan item {i}: bad plan scored {scored['average']:.2f}")
        return {"reliable": not failures, "failures": failures}
