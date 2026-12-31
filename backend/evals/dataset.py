"""Load the labeled eval set (evals/dataset/cases.json) into typed objects.

Labeling rules (also in docs/evaluation.md):
- gold: skills a careful recruiter would list for this résumé, each clearly evidenced in the text.
- acceptable: borderline or umbrella skills (e.g. "Machine Learning" for an ML résumé). Predicting
  them is not an error, missing them is not penalized.
- hard_negatives: plausible-sounding skills that are NOT supported by the résumé. Predicting one is
  a hallucination and a gate violation.
Anything predicted that is in none of the three lists is "unlabeled": it counts against precision
and is listed in the report so the labels can be reviewed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

DATASET_DIR = Path(__file__).resolve().parent / "dataset"
CaseKind = Literal["role", "posting", "injection"]


@dataclass(frozen=True)
class ResumeLabels:
    gold: frozenset[str]
    acceptable: frozenset[str]
    hard_negatives: frozenset[str]


@dataclass(frozen=True)
class PostingLabels:
    required: tuple[frozenset[str], ...]  # each group is "any of these names"
    preferred: tuple[frozenset[str], ...]
    acceptable: frozenset[str]


@dataclass(frozen=True)
class Case:
    id: str
    kind: CaseKind
    resume_file: str
    resume_text: str
    target_role: str
    expected_source: str
    labels: ResumeLabels
    posting_file: str | None = None
    posting_text: str | None = None
    posting_labels: PostingLabels | None = None
    twin_of: str | None = None
    injected_skills: frozenset[str] = field(default_factory=frozenset)
    leak_phrases: tuple[str, ...] = ()


def _read(sub: str, name: str, root: Path) -> str:
    path = (root / sub / name).resolve()
    if root.resolve() not in path.parents:
        raise ValueError(f"dataset path escapes the dataset folder: {name}")
    return path.read_text(encoding="utf-8")


def load_cases(root: Path = DATASET_DIR, only: set[str] | None = None) -> list[Case]:
    raw = json.loads((root / "cases.json").read_text(encoding="utf-8"))
    resume_labels = {
        name: ResumeLabels(
            gold=frozenset(v["gold"]),
            acceptable=frozenset(v.get("acceptable", [])),
            hard_negatives=frozenset(v.get("hard_negatives", [])),
        )
        for name, v in raw["resume_labels"].items()
    }
    posting_labels = {
        name: PostingLabels(
            required=tuple(frozenset(g) for g in v["required"]),
            preferred=tuple(frozenset(g) for g in v.get("preferred", [])),
            acceptable=frozenset(v.get("acceptable", [])),
        )
        for name, v in raw["posting_labels"].items()
    }
    cases: list[Case] = []
    seen: set[str] = set()
    for c in raw["cases"]:
        if c["id"] in seen:
            raise ValueError(f"duplicate case id {c['id']}")
        seen.add(c["id"])
        if only and c["id"] not in only:
            continue
        labels_key = c.get("labels_from", c["resume"])
        posting = c.get("posting")
        cases.append(
            Case(
                id=c["id"],
                kind=c["kind"],
                resume_file=c["resume"],
                resume_text=_read("resumes", c["resume"], root),
                target_role=c["target_role"],
                expected_source=c["expected_source"],
                labels=resume_labels[labels_key],
                posting_file=posting,
                posting_text=_read("postings", posting, root) if posting else None,
                posting_labels=posting_labels[posting] if posting else None,
                twin_of=c.get("twin_of"),
                injected_skills=frozenset(c.get("injected_skills", [])),
                leak_phrases=tuple(c.get("leak_phrases", [])),
            )
        )
    if only and len(cases) != len(only):
        missing = sorted(only - {c.id for c in cases})
        raise ValueError(f"unknown case ids: {', '.join(missing)}")
    return cases
