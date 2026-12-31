"""Skill taxonomy: canonical names, aliases, categories, implications (single source)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class SkillDef:
    canonical: str
    category: str
    aliases: tuple[str, ...] = ()
    norm_only: tuple[str, ...] = ()
    implies: tuple[str, ...] = ()
    deterministic: bool = True
    named: bool = False
    """A named product or language (AWS, PyTorch, Excel). A claim of it must quote its name."""
    patterns: tuple[re.Pattern[str], ...] = field(default=(), compare=False)

    def mentioned_in(self, text: str) -> bool:
        return any(p.search(text) for p in self.patterns)


def _key(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def _pattern(term: str) -> re.Pattern[str]:
    # Word-boundary match that also works for terms like "C++", "C#", ".NET", "CI/CD".
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9+#])", re.IGNORECASE)


class Taxonomy:
    def __init__(self, raw: dict[str, dict[str, object]]) -> None:
        self._by_canonical: dict[str, SkillDef] = {}
        self._lookup: dict[str, str] = {}
        for key, meta in raw.items():
            canonical = str(meta["canonical"])
            aliases = tuple(str(a) for a in meta.get("aliases", []))  # type: ignore[attr-defined]
            norm_only = tuple(str(a) for a in meta.get("norm_only", []))  # type: ignore[attr-defined]
            deterministic = bool(meta.get("deterministic", True))
            # Generic words ("Security") can opt out of matching their own name in free text,
            # so "security questionnaires" is not read as a security skill; aliases still match.
            own = (canonical,) if meta.get("match_canonical", True) else ()
            terms = (*own, *aliases) if deterministic else ()
            skill = SkillDef(
                canonical=canonical,
                category=str(meta.get("category", "other")),
                aliases=aliases,
                norm_only=norm_only,
                implies=tuple(str(i) for i in meta.get("implies", [])),  # type: ignore[attr-defined]
                deterministic=deterministic,
                named=bool(meta.get("named", False)),
                patterns=tuple(_pattern(t) for t in terms),
            )
            self._by_canonical[canonical] = skill
            for name in (key, canonical, *aliases, *norm_only):
                self._lookup.setdefault(_key(name), canonical)

    def normalize(self, name: str) -> str | None:
        """Canonical name for a known skill (by name or alias), else None."""
        return self._lookup.get(_key(name))

    def display_name(self, name: str) -> str:
        """Canonical name if known, otherwise the cleaned original."""
        cleaned = re.sub(r"\s+", " ", name.strip())[:60]
        return self.normalize(cleaned) or cleaned

    def get(self, canonical: str) -> SkillDef | None:
        return self._by_canonical.get(canonical)

    def category(self, name: str) -> str:
        skill = self._by_canonical.get(self.display_name(name))
        return skill.category if skill else "other"

    def implied_by(self, canonical: str) -> tuple[str, ...]:
        skill = self._by_canonical.get(canonical)
        return skill.implies if skill else ()

    def all(self) -> list[SkillDef]:
        return list(self._by_canonical.values())

    def __contains__(self, canonical: object) -> bool:
        return canonical in self._by_canonical


def skill_key(name: str) -> str:
    """Comparison key for skills that are not in the taxonomy."""
    return _key(name)


@lru_cache
def get_taxonomy() -> Taxonomy:
    with (DATA_DIR / "skills_taxonomy.json").open(encoding="utf-8") as fh:
        return Taxonomy(json.load(fh))
