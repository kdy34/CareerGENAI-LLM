"""Analysis orchestrator: extraction → verification → deterministic scoring → plan.

Every AI stage is deadline-aware: primary model, then fallback model, then deterministic logic.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.core.config import Settings
from app.domain.evidence import EvidenceIndex, clip
from app.domain.fallback import fallback_projects, fallback_roadmap, fallback_summary
from app.domain.injection import strip_injections
from app.domain.matching import claim_supported, find_skill_names, find_skills
from app.domain.roles import RoleProfile, find_role
from app.domain.scoring import UserSkill, compute_gaps, dedupe_requirements, expand_implied
from app.domain.taxonomy import Taxonomy, get_taxonomy
from app.llm.base import LLMClient, LLMError
from app.prompts import load_prompt, neutralize
from app.schemas.api import (
    AnalysisResult,
    BulletImprovement,
    ProjectIdea,
    Requirement,
    RequirementsSource,
    RoadmapPhase,
)
from app.schemas.llm import ExtractionOutput, PlanOutput

logger = logging.getLogger(__name__)

MAX_SKILLS = 60
MAX_REQUIREMENTS = 40
MAX_BULLETS = 5
MIN_CALL_SECONDS = 8.0
EXTRACTION_SHARE = 0.6  # share of the deadline reserved for stage 1
RETRY_BACKOFF_SECONDS = 1.5

REQ_FROM_POSTING = (
    'Extract the skills the JOB POSTING asks for. Required/must-have → "core", '
    'preferred/nice-to-have/bonus → "nice". Use canonical skill names, max 30.'
)
REQ_INFER_ROLE = (
    "No predefined profile exists for this target role. List 8–15 skills that employers most "
    'commonly require for it: the essentials as "core", the differentiators as "nice".'
)
REQ_NONE = "A predefined role profile is used. Return an empty list []."


@dataclass
class AnalysisDraft:
    requirements_source: RequirementsSource
    score: int
    result: AnalysisResult
    model: str
    prompt_version: str
    is_fallback: bool
    stats: dict[str, object] = field(default_factory=dict)


class _Stage:
    """Runs one structured LLM call with model fallback inside a deadline."""

    def __init__(
        self,
        llm: LLMClient | None,
        settings: Settings,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
    ):
        self.llm = llm
        self.settings = settings
        self.clock = clock
        self.sleep = sleep
        self.models_used: list[str] = []
        self.tokens = 0

    def run[T: BaseModel](
        self, schema: type[T], system: str, user: str, deadline: float
    ) -> T | None:
        if self.llm is None:
            return None
        # Each model gets one retry on transient overload (429/5xx); the deadline still applies.
        attempts = [
            (self.settings.gemini_model, True),
            (self.settings.gemini_fallback_model, True),
        ]
        for model, may_retry in attempts:
            for attempt in range(2 if may_retry else 1):
                remaining = deadline - self.clock()
                if remaining < MIN_CALL_SECONDS:
                    logger.warning("llm_skipped_deadline", extra={"schema": schema.__name__})
                    return None
                try:
                    result = self.llm.generate_json(
                        system=system,
                        user=user,
                        schema=schema,
                        model=model,
                        timeout_seconds=min(self.settings.llm_timeout_seconds, remaining - 1),
                    )
                except LLMError as exc:
                    logger.warning(
                        "llm_call_failed",
                        extra={
                            "schema": schema.__name__,
                            "model": model,
                            "error": str(exc),
                            "attempt": attempt + 1,
                        },
                    )
                    if exc.retryable and attempt == 0 and may_retry:
                        self.sleep(RETRY_BACKOFF_SECONDS)
                        continue
                    break
                self.models_used.append(result.model)
                self.tokens += (result.input_tokens or 0) + (result.output_tokens or 0)
                return result.data
        return None


def _verified_skills(
    extraction: ExtractionOutput | None, index: EvidenceIndex, taxonomy: Taxonomy
) -> tuple[dict[str, UserSkill], int]:
    skills: dict[str, UserSkill] = {}
    dropped = 0
    if extraction:
        for item in extraction.skills[:MAX_SKILLS]:
            name = taxonomy.display_name(item.name)
            if not name:
                continue
            if claim_supported(name, item.evidence, index, taxonomy):
                skills.setdefault(name, UserSkill(name, clip(item.evidence, 160)))
            else:
                dropped += 1
    for name, evidence in find_skills(index, taxonomy).items():
        skills.setdefault(name, UserSkill(name, clip(evidence, 160)))
    return expand_implied(skills, taxonomy), dropped


def _requirements(
    job_posting: str | None,
    role: RoleProfile | None,
    extraction: ExtractionOutput | None,
    taxonomy: Taxonomy,
    warnings: list[str],
) -> tuple[list[Requirement], RequirementsSource]:
    llm_reqs = [
        Requirement(skill=r.skill, importance=r.importance)
        for r in (extraction.requirements if extraction else [])
    ]
    if job_posting:
        if llm_reqs:
            return dedupe_requirements(llm_reqs, taxonomy, MAX_REQUIREMENTS), "job_posting"
        warnings.append(
            "Requirements were read from the job posting with basic keyword "
            "matching, so required and preferred skills are not distinguished."
        )
        found = [
            Requirement(skill=s, importance="core") for s in find_skill_names(job_posting, taxonomy)
        ]
        return dedupe_requirements(found, taxonomy, MAX_REQUIREMENTS), "job_posting"
    if role:
        reqs = [Requirement(skill=s, importance="core") for s in role.core]
        reqs += [Requirement(skill=s, importance="nice") for s in role.nice]
        return reqs, "role_profile"
    if llm_reqs:
        warnings.append(
            "No predefined profile matched this role, so the expected skills were "
            "inferred by AI. Pasting a real job posting gives a more precise result."
        )
        return dedupe_requirements(llm_reqs, taxonomy, MAX_REQUIREMENTS), "ai_inferred"
    warnings.append(
        "We couldn't determine the requirements for this role. Choose a role from "
        "the list or paste a job posting."
    )
    return [], "none"


def _strip_marker(text: str) -> str:
    """Drop leading list markers ("- ", "• ", "* ") so bullets render cleanly."""
    return text.strip().lstrip("-•*·▪● \t").strip()


def _verified_bullets(
    extraction: ExtractionOutput | None, index: EvidenceIndex
) -> list[BulletImprovement]:
    bullets: list[BulletImprovement] = []
    if not extraction:
        return bullets
    for item in extraction.bullets:
        if len(bullets) == MAX_BULLETS:
            break
        if not index.contains(item.original) or not item.improved.strip():
            continue
        bullets.append(
            BulletImprovement(
                original=clip(_strip_marker(item.original), 300),
                improved=clip(_strip_marker(item.improved), 300),
                reason=clip(item.reason, 200),
            )
        )
    return bullets


def run_analysis(
    *,
    resume_text: str,
    resume_truncated: bool,
    target_role: str,
    job_posting: str | None,
    llm: LLMClient | None,
    settings: Settings,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> AnalysisDraft:
    start = clock()
    deadline = start + settings.analysis_deadline_seconds
    taxonomy = get_taxonomy()
    warnings: list[str] = []
    resume_text, removed = strip_injections(resume_text)
    if job_posting:
        job_posting, removed_posting = strip_injections(job_posting)
        removed += removed_posting
    if removed:
        warnings.append(
            f"We ignored {removed} line{'s' if removed > 1 else ''} that looked like instructions "
            "to an AI system rather than résumé or job content."
        )
    index = EvidenceIndex(resume_text)
    role = find_role(target_role)
    if resume_truncated:
        warnings.append("Your résumé was long, so only the first part was analyzed.")
    if llm is None:
        warnings.append(
            "AI analysis is temporarily unavailable, so this is a basic result built "
            "with keyword matching."
        )

    stage = _Stage(llm, settings, clock, sleep)
    extract_prompt = load_prompt(settings.extract_prompt)
    plan_prompt = load_prompt(settings.plan_prompt)

    # Stage 1 — extraction
    if job_posting:
        req_instruction = REQ_FROM_POSTING
        posting_block = f"\n<job_posting>\n{neutralize(job_posting)}\n</job_posting>"
    else:
        req_instruction = REQ_NONE if role else REQ_INFER_ROLE
        posting_block = ""
    system, user = extract_prompt.render(
        requirements_instruction=req_instruction,
        target_role=neutralize(role.name if role else target_role),
        resume_text=neutralize(resume_text),
        job_posting_block=posting_block,
    )
    extraction = stage.run(
        ExtractionOutput,
        system,
        user,
        start + settings.analysis_deadline_seconds * EXTRACTION_SHARE,
    )

    user_skills, dropped = _verified_skills(extraction, index, taxonomy)
    requirements, source = _requirements(job_posting, role, extraction, taxonomy, warnings)
    gaps = compute_gaps(user_skills, requirements, taxonomy)
    bullets = _verified_bullets(extraction, index)

    # Stage 2 — plan
    target_label = (
        f"{target_role} (based on the pasted job posting)"
        if job_posting
        else (role.name if role else target_role)
    )
    system, user = plan_prompt.render(
        target_label=neutralize(target_label),
        score=str(gaps.score),
        matched=", ".join(m.skill for m in gaps.matched if m.importance != "extra")[:1500]
        or "none",
        missing_core=", ".join(gaps.missing_core) or "none",
        missing_nice=", ".join(gaps.missing_nice) or "none",
    )
    plan = stage.run(PlanOutput, system, user, deadline) if requirements else None

    if plan and plan.roadmap and plan.projects:
        summary = clip(plan.summary, 900)
        roadmap = [
            RoadmapPhase(
                phase=i,
                title=clip(p.title, 80),
                weeks=max(1, min(p.weeks, 26)),
                goal=clip(p.goal, 240),
                actions=[clip(a, 240) for a in p.actions[:6]],
                skills=[taxonomy.display_name(s) for s in p.skills[:8]],
            )
            for i, p in enumerate(plan.roadmap[:5], start=1)
        ]
        projects = [
            ProjectIdea(
                title=clip(p.title, 100),
                description=clip(p.description, 500),
                skills=[taxonomy.display_name(s) for s in p.skills[:8]],
                difficulty=p.difficulty,
                weeks=max(1, min(p.weeks, 26)),
            )
            for p in plan.projects[:5]
        ]
        plan_fallback = False
    else:
        relevant = [m for m in gaps.matched if m.importance != "extra"]
        summary = fallback_summary(gaps.score, len(relevant), gaps.missing_core)
        roadmap = fallback_roadmap(gaps.missing_core, gaps.missing_nice)
        gap_skills = gaps.missing_core + gaps.missing_nice
        projects = fallback_projects(gap_skills, {s: taxonomy.category(s) for s in gap_skills})
        plan_fallback = True

    is_fallback = extraction is None or plan_fallback
    if is_fallback and llm is not None:
        warnings.append(
            "Part of this analysis was generated with basic rules because the AI "
            "service didn't respond in time."
        )

    result = AnalysisResult(
        summary=summary,
        requirements=requirements,
        matched=gaps.matched,
        missing_core=gaps.missing_core,
        missing_nice=gaps.missing_nice,
        bullets=bullets,
        roadmap=roadmap,
        projects=projects,
        warnings=warnings,
    )
    models = list(dict.fromkeys(stage.models_used)) or ["deterministic"]
    stats: dict[str, object] = {
        "duration_ms": round((clock() - start) * 1000),
        "models": models,
        "tokens": stage.tokens,
        "skills": len(gaps.matched),
        "evidence_dropped": dropped,
        "requirements": len(requirements),
        "source": source,
        "fallback": is_fallback,
    }
    logger.info("analysis_completed", extra=stats)
    return AnalysisDraft(
        requirements_source=source,
        score=gaps.score,
        result=result,
        model="+".join(models)[:80],
        prompt_version=f"{extract_prompt.version}+{plan_prompt.version}",
        is_fallback=is_fallback,
        stats=stats,
    )
