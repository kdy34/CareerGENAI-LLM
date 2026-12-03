"""Deterministic gap analysis and readiness score (never taken from model opinion)."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.taxonomy import Taxonomy, skill_key
from app.schemas.api import MatchedSkill, Requirement

CORE_WEIGHT = 2
NICE_WEIGHT = 1


@dataclass(frozen=True)
class UserSkill:
    skill: str
    evidence: str
    inferred_from: str | None = None


@dataclass(frozen=True)
class GapResult:
    matched: list[MatchedSkill]
    missing_core: list[str]
    missing_nice: list[str]
    score: int


def expand_implied(skills: dict[str, UserSkill], taxonomy: Taxonomy) -> dict[str, UserSkill]:
    """Add skills implied by evidence (PostgreSQL ⇒ SQL, AWS ⇒ Cloud Computing), one hop deep."""
    expanded = dict(skills)
    for name, user_skill in skills.items():
        for implied in taxonomy.implied_by(name):
            if skill_key(implied) not in {skill_key(k) for k in expanded}:
                expanded[implied] = UserSkill(implied, user_skill.evidence, inferred_from=name)
    return expanded


def compute_gaps(
    user_skills: dict[str, UserSkill], requirements: list[Requirement], taxonomy: Taxonomy
) -> GapResult:
    by_key = {skill_key(name): s for name, s in user_skills.items()}
    importance_by_key = {skill_key(r.skill): r.importance for r in requirements}

    matched: list[MatchedSkill] = []
    missing_core: list[str] = []
    missing_nice: list[str] = []
    earned = possible = 0

    for req in requirements:
        weight = CORE_WEIGHT if req.importance == "core" else NICE_WEIGHT
        possible += weight
        user_skill = by_key.get(skill_key(req.skill))
        if user_skill:
            earned += weight
        elif req.importance == "core":
            missing_core.append(req.skill)
        else:
            missing_nice.append(req.skill)

    for key, user_skill in by_key.items():
        importance = importance_by_key.get(key, "extra")
        matched.append(
            MatchedSkill(
                skill=user_skill.skill,
                category=taxonomy.category(user_skill.skill),
                evidence=user_skill.evidence,
                importance=importance,
                inferred_from=user_skill.inferred_from,
            )
        )

    order = {"core": 0, "nice": 1, "extra": 2}
    matched.sort(key=lambda m: (order[m.importance], m.inferred_from is not None, m.skill.lower()))
    score = round(100 * earned / possible) if possible else 0
    return GapResult(matched, missing_core, missing_nice, score)


def dedupe_requirements(
    reqs: list[Requirement], taxonomy: Taxonomy, limit: int
) -> list[Requirement]:
    """Normalize names; if a skill appears as both core and nice, keep core."""
    merged: dict[str, Requirement] = {}
    for req in reqs:
        name = taxonomy.display_name(req.skill)
        if not name:
            continue
        key = skill_key(name)
        current = merged.get(key)
        if current is None or (current.importance == "nice" and req.importance == "core"):
            merged[key] = Requirement(skill=name, importance=req.importance)
    ordered = sorted(merged.values(), key=lambda r: r.importance != "core")
    return ordered[:limit]
