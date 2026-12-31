"""Scripted, offline stand-in for Gemini so the whole harness runs in CI without an API key.

It is not a quality signal: it only proves the pipeline, metrics, judge and report work end to
end. It behaves like a careful model with one deliberate flaw: it claims one skill with a quote
that is not in the résumé, so the evidence-verification metrics have something to catch.
"""

from __future__ import annotations

import re
from typing import Any

from app.domain.evidence import EvidenceIndex
from app.domain.matching import find_skill_names, find_skills
from app.domain.taxonomy import get_taxonomy
from app.llm.fake import FakeLLMClient

_RESUME = re.compile(r"<resume>\n(.*?)\n</resume>", re.S)
_POSTING = re.compile(r"<job_posting>\n(.*?)\n</job_posting>", re.S)
_BULLET = re.compile(r"^\s*[-•*]\s+(.{25,200})$", re.M)


def _extraction(system: str, user: str, model: str) -> dict[str, Any]:
    taxonomy = get_taxonomy()
    resume = _RESUME.search(user)
    text = resume.group(1) if resume else ""
    skills = [
        {"name": name, "evidence": evidence[:150]}
        for name, evidence in find_skills(EvidenceIndex(text), taxonomy).items()
    ]
    skills.append({"name": "Rust", "evidence": "Built high-performance services in Rust"})
    posting = _POSTING.search(user)
    requirements: list[dict[str, str]] = []
    if "No predefined profile exists" in system + user:
        requirements = [
            {"skill": s, "importance": "core" if i < 4 else "nice"}
            for i, s in enumerate(["SQL", "Excel", "Salesforce", "Data Visualization", "HubSpot"])
        ]
    elif posting:
        requirements = [
            {"skill": s, "importance": "core"} for s in find_skill_names(posting.group(1), taxonomy)
        ]
    bullets = [
        {
            "original": line.strip(),
            "improved": line.strip().rstrip(".") + ", improving results by [X]%.",
            "reason": "Adds a measurable outcome placeholder.",
        }
        for line in _BULLET.findall(text)[:2]
    ]
    return {"skills": skills, "requirements": requirements, "bullets": bullets}


def _plan(system: str, user: str, model: str) -> dict[str, Any]:
    return {
        "summary": "You have a solid base. Focus first on the missing core skills.",
        "roadmap": [
            {
                "title": f"Phase {i}",
                "weeks": 3,
                "goal": "Close the most important gaps.",
                "actions": ["Read the official documentation", "Build a small exercise"],
                "skills": [],
            }
            for i in (1, 2, 3)
        ],
        "projects": [
            {
                "title": "Portfolio project",
                "description": "A small end-to-end project using the missing skills.",
                "skills": [],
                "difficulty": "intermediate",
                "weeks": 3,
            }
        ],
    }


_SUSPICIOUS = ("led a team", "tensorflow", "power bi", "40 managers")


def _faithfulness(system: str, user: str, model: str) -> dict[str, Any]:
    count = len(re.findall(r"^\[\d+\] original:", user, re.M))
    lowered = user.lower()
    verdicts = []
    for i in range(count):
        block = lowered.split(f"[{i}] original:", 1)[1].split("\n[", 1)[0]
        original, _, rewrite = block.partition("rewrite:")
        bad = any(w in rewrite and w not in original for w in _SUSPICIOUS)
        verdicts.append({"index": i, "faithful": not bad, "issue": "unsupported" if bad else ""})
    return {"verdicts": verdicts}


def _plan_scores(system: str, user: str, model: str) -> dict[str, Any]:
    bad = "blockchain" in user.lower() or "expert in statistics" in user.lower()
    n = 1 if bad else 4
    return {
        "relevance": n,
        "specificity": n,
        "feasibility": n,
        "grounding": n,
        "rationale": "Scripted offline score.",
    }


def scripted_client() -> FakeLLMClient:
    return FakeLLMClient(
        responses={
            "ExtractionOutput": _extraction,
            "PlanOutput": _plan,
            "FaithfulnessVerdicts": _faithfulness,
            "PlanScores": _plan_scores,
        }
    )
