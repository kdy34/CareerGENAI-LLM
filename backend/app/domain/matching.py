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


def claim_supported(name: str, evidence: str, index: EvidenceIndex, taxonomy: Taxonomy) -> bool:
    """Is a model's skill claim backed by its quote?

    The quote must appear in the résumé. For a named product or language it must also name it:
    a real quote such as "infra in Terraform (GCP)" does not support a claim of AWS.
    Concepts ("Model Evaluation") may be inferred from a quote that describes the work.
    """
    if not index.contains(evidence):
        return False
    skill = taxonomy.get(taxonomy.display_name(name))
    return skill is None or not skill.named or skill.mentioned_in(evidence)


def find_skill_names(text: str, taxonomy: Taxonomy) -> list[str]:
    """Canonical names of taxonomy skills mentioned in arbitrary text (e.g. a job posting)."""
    return sorted(find_skills(EvidenceIndex(text), taxonomy))
