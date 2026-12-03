"""Deterministic, word-boundary skill matching against the taxonomy.

Used as the fallback when AI is unavailable and as a recall cross-check for AI extraction.
"""

from __future__ import annotations

from app.domain.evidence import EvidenceIndex
from app.domain.taxonomy import Taxonomy


def find_skills(index: EvidenceIndex, taxonomy: Taxonomy) -> dict[str, str]:
    """Return {canonical skill: evidence line} for every deterministic taxonomy skill found."""
    found: dict[str, str] = {}
    for skill in taxonomy.all():
        for pattern in skill.patterns:
            match = pattern.search(index.raw)
            if match:
                found[skill.canonical] = index.line_around(match.start(), match.end())
                break
    return found


def find_skill_names(text: str, taxonomy: Taxonomy) -> list[str]:
    """Canonical names of taxonomy skills mentioned in arbitrary text (e.g. a job posting)."""
    return sorted(find_skills(EvidenceIndex(text), taxonomy))
