"""Schemas the model must answer in. Kept permissive; limits are enforced in code afterwards."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ExtractedSkill(BaseModel):
    name: str = Field(description="Skill, tool or technology name, e.g. 'PyTorch'.")
    evidence: str = Field(description="Exact, verbatim snippet from the résumé (max 150 chars).")


class ExtractedRequirement(BaseModel):
    skill: str
    importance: Literal["core", "nice"] = Field(
        description="core = required/must-have; nice = preferred/bonus."
    )


class ExtractedBullet(BaseModel):
    original: str = Field(description="The weak bullet copied verbatim from the résumé.")
    improved: str = Field(description="Rewritten bullet. No invented facts; use [X] placeholders.")
    reason: str = Field(description="One short sentence on why the rewrite is stronger.")


class ExtractionOutput(BaseModel):
    skills: list[ExtractedSkill]
    requirements: list[ExtractedRequirement] = Field(
        description="Only when a job posting is given or the role profile is missing; else []."
    )
    bullets: list[ExtractedBullet]


class PlannedPhase(BaseModel):
    title: str
    weeks: int = Field(description="Estimated weeks at ~8 hours per week.")
    goal: str
    actions: list[str]
    skills: list[str]


class PlannedProject(BaseModel):
    title: str
    description: str
    skills: list[str]
    difficulty: Literal["beginner", "intermediate", "advanced"]
    weeks: int


class PlanOutput(BaseModel):
    summary: str = Field(description="2–4 sentence plain-English summary of fit and priorities.")
    roadmap: list[PlannedPhase]
    projects: list[PlannedProject]
