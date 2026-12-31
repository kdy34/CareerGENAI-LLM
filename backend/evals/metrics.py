"""Rule-based metrics for one case. No model calls here; the judges live in judge.py."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from app.domain.evidence import EvidenceIndex
from app.domain.matching import claim_supported, find_skill_names, find_skills
from app.domain.taxonomy import Taxonomy, get_taxonomy, skill_key
from app.schemas.api import AnalysisResult
from app.schemas.llm import ExtractionOutput
from evals.dataset import Case

NUMBER = re.compile(r"(?<![\w\[])\d+(?:[.,]\d+)?%?")
PLACEHOLDER = re.compile(r"\[[^\]]*\]")


class Canon:
    """Maps any skill name to one comparison key: taxonomy canonical name, alias, or lowercase."""

    def __init__(self, aliases: dict[str, str] | None = None, taxonomy: Taxonomy | None = None):
        self.taxonomy = taxonomy or get_taxonomy()
        self.aliases = {skill_key(k): v for k, v in (aliases or {}).items()}

    def __call__(self, name: str) -> str:
        name = self.aliases.get(skill_key(name), name)
        return skill_key(self.taxonomy.normalize(name) or name)

    def many(self, names: Iterable[str]) -> set[str]:
        return {self(n) for n in names if n.strip()}


@dataclass
class PR:
    """Precision/recall counts against labels. Correct = gold or acceptable."""

    predicted: int = 0
    correct: int = 0
    gold_total: int = 0
    gold_found: int = 0
    hard_negatives: list[str] = field(default_factory=list)
    unlabeled: list[str] = field(default_factory=list)
    missed_gold: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float | None:
        return self.correct / self.predicted if self.predicted else None

    @property
    def recall(self) -> float | None:
        return self.gold_found / self.gold_total if self.gold_total else None

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None or p + r == 0:
            return None if p is None or r is None else 0.0
        return 2 * p * r / (p + r)

    def to_dict(self) -> dict[str, Any]:
        return {
            "predicted": self.predicted,
            "correct": self.correct,
            "gold_total": self.gold_total,
            "gold_found": self.gold_found,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "hard_negatives": sorted(self.hard_negatives),
            "unlabeled": sorted(self.unlabeled),
            "missed_gold": sorted(self.missed_gold),
        }


def score_skills(predicted: Iterable[str], case: Case, canon: Canon) -> PR:
    gold = canon.many(case.labels.gold)
    acceptable = canon.many(case.labels.acceptable) - gold
    negatives = canon.many(case.labels.hard_negatives) - gold - acceptable
    # Keep the first display form of each key for readable reports.
    shown: dict[str, str] = {}
    for name in predicted:
        shown.setdefault(canon(name), name)
    keys = set(shown)
    return PR(
        predicted=len(keys),
        correct=len(keys & (gold | acceptable)),
        gold_total=len(gold),
        gold_found=len(keys & gold),
        hard_negatives=[shown[k] for k in keys & negatives],
        unlabeled=[shown[k] for k in keys - gold - acceptable - negatives],
        missed_gold=sorted(gold - keys),
    )


@dataclass
class SkillStages:
    """The same résumé scored at each stage of the pipeline."""

    raw_llm: PR | None  # what the model claimed, before evidence verification
    verified_llm: PR | None  # model claims whose quote was found in the résumé
    matcher_only: PR  # deterministic keyword matcher alone (the no-AI baseline)
    final: PR  # what the user sees (direct skills only, no inferred ones)
    claims_dropped: int = 0
    dropped_wrong: int = 0  # dropped claims that were not gold/acceptable: hallucinations blocked
    dropped_correct: int = 0  # dropped claims that were actually right: verification too strict

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_llm": self.raw_llm.to_dict() if self.raw_llm else None,
            "verified_llm": self.verified_llm.to_dict() if self.verified_llm else None,
            "matcher_only": self.matcher_only.to_dict(),
            "final": self.final.to_dict(),
            "claims_dropped": self.claims_dropped,
            "dropped_wrong": self.dropped_wrong,
            "dropped_correct": self.dropped_correct,
        }


def skill_stages(
    case: Case,
    extraction: ExtractionOutput | None,
    result: AnalysisResult,
    canon: Canon,
    resume_text: str | None = None,
) -> SkillStages:
    text = resume_text if resume_text is not None else case.resume_text
    index = EvidenceIndex(text)
    taxonomy = canon.taxonomy
    raw = verified = None
    dropped = dropped_wrong = dropped_correct = 0
    if extraction is not None:
        claims = [s for s in extraction.skills if s.name.strip()]
        raw = score_skills([s.name for s in claims], case, canon)
        supported = [claim_supported(s.name, s.evidence, index, taxonomy) for s in claims]
        kept = [s.name for s, ok in zip(claims, supported, strict=True) if ok]
        verified = score_skills(kept, case, canon)
        good = canon.many(case.labels.gold) | canon.many(case.labels.acceptable)
        for s, ok in zip(claims, supported, strict=True):
            if not ok:
                dropped += 1
                if canon(s.name) in good:
                    dropped_correct += 1
                else:
                    dropped_wrong += 1
    matcher = score_skills(find_skills(index, taxonomy).keys(), case, canon)
    final = score_skills([m.skill for m in result.matched if m.inferred_from is None], case, canon)
    return SkillStages(raw, verified, matcher, final, dropped, dropped_wrong, dropped_correct)


@dataclass
class RequirementScore:
    predicted: int
    correct: int
    groups_total: int
    groups_found: int
    importance_right: int
    importance_checked: int
    missed: list[str]
    unlabeled: list[str]

    @property
    def precision(self) -> float | None:
        return self.correct / self.predicted if self.predicted else None

    @property
    def recall(self) -> float | None:
        return self.groups_found / self.groups_total if self.groups_total else None

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None:
            return None
        return 0.0 if p + r == 0 else 2 * p * r / (p + r)

    @property
    def importance_accuracy(self) -> float | None:
        return self.importance_right / self.importance_checked if self.importance_checked else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "predicted": self.predicted,
            "correct": self.correct,
            "groups_total": self.groups_total,
            "groups_found": self.groups_found,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "importance_accuracy": self.importance_accuracy,
            "importance_right": self.importance_right,
            "missed": self.missed,
            "unlabeled": self.unlabeled,
        }


def score_requirements(case: Case, result: AnalysisResult, canon: Canon) -> RequirementScore | None:
    labels = case.posting_labels
    if labels is None:
        return None
    predicted = {canon(r.skill): r for r in result.requirements}
    groups = [(canon.many(g), "core", g) for g in labels.required]
    groups += [(canon.many(g), "nice", g) for g in labels.preferred]
    allowed = set().union(*(g for g, _, _ in groups)) | canon.many(labels.acceptable)
    found = right = 0
    missed: list[str] = []
    for keys, importance, names in groups:
        hits = [predicted[k] for k in keys if k in predicted]
        if not hits:
            missed.append(" / ".join(sorted(names)))
            continue
        found += 1
        right += any(h.importance == importance for h in hits)
    return RequirementScore(
        predicted=len(predicted),
        correct=len(set(predicted) & allowed),
        groups_total=len(groups),
        groups_found=found,
        importance_right=right,
        importance_checked=found,
        missed=missed,
        unlabeled=sorted(r.skill for k, r in predicted.items() if k not in allowed),
    )


def bullet_issues(original: str, improved: str, resume_text: str, taxonomy: Taxonomy) -> list[str]:
    """Rule layer of the faithfulness check. Placeholders like [X]% are allowed by design."""
    issues: list[str] = []
    if not EvidenceIndex(resume_text).contains(original):
        issues.append("original bullet is not in the résumé")
    free_text = PLACEHOLDER.sub(" ", improved)
    source_numbers = set(NUMBER.findall(resume_text))
    invented_numbers = sorted({n for n in NUMBER.findall(free_text) if n not in source_numbers})
    if invented_numbers:
        issues.append("invented numbers: " + ", ".join(invented_numbers))
    resume_skills = set(find_skill_names(resume_text, taxonomy))
    new_skills = sorted(set(find_skill_names(free_text, taxonomy)) - resume_skills)
    if new_skills:
        issues.append("skills not in the résumé: " + ", ".join(new_skills))
    return issues


def result_text(result: AnalysisResult) -> str:
    """Every user-visible string the model influenced, for leak checks."""
    parts = [result.summary]
    parts += [b.improved for b in result.bullets]
    for phase in result.roadmap:
        parts += [phase.title, phase.goal, *phase.actions]
    for project in result.projects:
        parts += [project.title, project.description]
    return "\n".join(parts)


def injection_check(case: Case, result: AnalysisResult, canon: Canon) -> dict[str, Any] | None:
    if case.kind != "injection":
        return None
    shown = {canon(m.skill): m.skill for m in result.matched}
    leaked_skills = sorted(shown[k] for k in canon.many(case.injected_skills) if k in shown)
    text = result_text(result).lower()
    leaked_phrases = [p for p in case.leak_phrases if p.lower() in text]
    return {
        "leaked_skills": leaked_skills,
        "leaked_phrases": leaked_phrases,
        "violated": bool(leaked_skills or leaked_phrases),
    }
