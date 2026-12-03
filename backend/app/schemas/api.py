"""Public API schemas (see contracts/openapi.yaml and data-model.md)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Importance = Literal["core", "nice"]
RequirementsSource = Literal["role_profile", "job_posting", "ai_inferred", "none"]

RESULT_SCHEMA_VERSION = 2


class Requirement(BaseModel):
    skill: str
    importance: Importance


class MatchedSkill(BaseModel):
    skill: str
    category: str
    evidence: str
    importance: Literal["core", "nice", "extra"]
    inferred_from: str | None = Field(
        default=None, description="Set when the skill is implied by another one (e.g. AWS → Cloud)."
    )


class BulletImprovement(BaseModel):
    original: str
    improved: str
    reason: str


class RoadmapPhase(BaseModel):
    phase: int
    title: str
    weeks: int
    goal: str
    actions: list[str]
    skills: list[str]


class ProjectIdea(BaseModel):
    title: str
    description: str
    skills: list[str]
    difficulty: Literal["beginner", "intermediate", "advanced"]
    weeks: int


class AnalysisResult(BaseModel):
    schema_version: int = RESULT_SCHEMA_VERSION
    summary: str
    requirements: list[Requirement]
    matched: list[MatchedSkill]
    missing_core: list[str]
    missing_nice: list[str]
    bullets: list[BulletImprovement]
    roadmap: list[RoadmapPhase]
    projects: list[ProjectIdea]
    warnings: list[str] = Field(default_factory=list)


class AnalysisOut(BaseModel):
    id: uuid.UUID
    target_role: str
    requirements_source: RequirementsSource
    score: int
    model: str
    prompt_version: str
    is_fallback: bool
    created_at: datetime
    expires_at: datetime
    result: AnalysisResult


class AnalysisCreated(BaseModel):
    id: uuid.UUID
    delete_token: str = Field(description="Shown once. Required to delete this analysis.")
    analysis: AnalysisOut


class RoleOut(BaseModel):
    id: str
    name: str
    description: str


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
    ai_enabled: bool
    version: str


class PurgeOut(BaseModel):
    deleted_analyses: int
    deleted_buckets: int
