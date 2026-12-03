from __future__ import annotations

from app.domain.evidence import EvidenceIndex
from app.domain.matching import find_skill_names, find_skills
from app.domain.roles import find_role, load_roles
from app.domain.scoring import UserSkill, compute_gaps, dedupe_requirements, expand_implied
from app.domain.taxonomy import get_taxonomy
from app.schemas.api import Requirement

TAX = get_taxonomy()


# --- taxonomy / reference data -------------------------------------------------------------


def test_every_role_skill_exists_in_taxonomy() -> None:
    for role in load_roles():
        for skill in (*role.core, *role.nice):
            assert skill in TAX, f"{role.id}: {skill} missing from taxonomy"
        assert not set(role.core) & set(role.nice), role.id


def test_normalize_aliases() -> None:
    assert TAX.normalize("sklearn") == "Scikit-learn"
    assert TAX.normalize("  Amazon Web Services ") == "AWS"
    assert TAX.normalize("k8s") == "Kubernetes"
    assert TAX.normalize("Spark") == "Apache Spark"  # normalization-only alias
    assert TAX.normalize("Quantum Basket Weaving") is None
    assert TAX.display_name("Quantum Basket Weaving") == "Quantum Basket Weaving"


# --- deterministic matching ----------------------------------------------------------------


def test_word_boundaries_prevent_false_matches() -> None:
    text = "Updated HTML pages. Happy to help. Spring 2025 semester. The rest of the team."
    found = find_skills(EvidenceIndex(text), TAX)
    assert "HTML" in found
    assert "Machine Learning" not in found  # "ml" inside "html"
    assert "Python" not in found  # "py" inside "happy"
    assert "Spring Boot" not in found  # "Spring 2025"
    assert "REST API" not in found  # "the rest of"


def test_symbols_and_evidence_line() -> None:
    text = "Skills\nC++, C#, CI/CD with GitHub Actions\nOther line"
    found = find_skills(EvidenceIndex(text), TAX)
    assert {"C++", "C#", "CI/CD", "Git"} <= set(found)
    assert found["C++"] == "C++, C#, CI/CD with GitHub Actions"


def test_find_skill_names_in_posting() -> None:
    assert {"Kubernetes", "Terraform", "AWS"} <= set(
        find_skill_names("Must know Kubernetes; Terraform and AWS preferred", TAX)
    )


# --- evidence ------------------------------------------------------------------------------


def test_evidence_normalizes_whitespace_quotes_and_case() -> None:
    index = EvidenceIndex("• Built   a “smart” FastAPI\nservice — fast")
    assert index.contains('built a "smart" fastapi service - fast')
    assert not index.contains("Built a Django service")
    assert not index.contains("ab")  # too short to count as evidence


# --- roles ---------------------------------------------------------------------------------


def test_find_role_exact_alias_and_containment() -> None:
    assert find_role("AI Engineer").id == "ai-engineer"  # type: ignore[union-attr]
    assert find_role("Senior ML Engineer").id == "ml-engineer"  # type: ignore[union-attr]
    assert find_role("GenAI Engineer").id == "ai-engineer"  # type: ignore[union-attr]
    assert find_role("Underwater Welder") is None
    every_picker_role = [r.name for r in load_roles()]
    assert all(find_role(name) is not None for name in every_picker_role)


# --- scoring -------------------------------------------------------------------------------


def test_score_weights_core_double() -> None:
    reqs = [
        Requirement(skill="Python", importance="core"),
        Requirement(skill="SQL", importance="core"),
        Requirement(skill="AWS", importance="nice"),
    ]
    skills = {"Python": UserSkill("Python", "Python"), "AWS": UserSkill("AWS", "AWS")}
    result = compute_gaps(skills, reqs, TAX)
    assert result.score == round(100 * (2 + 1) / (2 + 2 + 1))
    assert result.missing_core == ["SQL"]
    assert result.missing_nice == []
    assert [m.importance for m in result.matched] == ["core", "nice"]


def test_score_zero_without_requirements() -> None:
    assert compute_gaps({}, [], TAX).score == 0


def test_implied_skills_count_with_provenance() -> None:
    skills = expand_implied({"PostgreSQL": UserSkill("PostgreSQL", "PostgreSQL db")}, TAX)
    assert skills["SQL"].inferred_from == "PostgreSQL"
    gaps = compute_gaps(skills, [Requirement(skill="SQL", importance="core")], TAX)
    assert gaps.score == 100


def test_dedupe_requirements_prefers_core_and_normalizes() -> None:
    reqs = [
        Requirement(skill="k8s", importance="nice"),
        Requirement(skill="Kubernetes", importance="core"),
        Requirement(skill="sklearn", importance="nice"),
    ]
    out = dedupe_requirements(reqs, TAX, limit=10)
    assert out == [
        Requirement(skill="Kubernetes", importance="core"),
        Requirement(skill="Scikit-learn", importance="nice"),
    ]
