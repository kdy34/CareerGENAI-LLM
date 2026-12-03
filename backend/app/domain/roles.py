"""Role profiles (single source: data/roles.json)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache

from app.domain.taxonomy import DATA_DIR


@dataclass(frozen=True)
class RoleProfile:
    id: str
    name: str
    description: str
    aliases: tuple[str, ...]
    core: tuple[str, ...]
    nice: tuple[str, ...]


def _clean(text: str) -> str:
    return re.sub(r"[^a-z0-9+#/ ]+", " ", text.lower()).strip()


@lru_cache
def load_roles() -> tuple[RoleProfile, ...]:
    with (DATA_DIR / "roles.json").open(encoding="utf-8") as fh:
        raw: dict[str, dict[str, object]] = json.load(fh)
    return tuple(
        RoleProfile(
            id=rid,
            name=str(meta["name"]),
            description=str(meta["description"]),
            aliases=tuple(str(a) for a in meta["aliases"]),  # type: ignore[attr-defined]
            core=tuple(str(s) for s in meta["core"]),  # type: ignore[attr-defined]
            nice=tuple(str(s) for s in meta["nice"]),  # type: ignore[attr-defined]
        )
        for rid, meta in raw.items()
    )


def find_role(target_role: str) -> RoleProfile | None:
    """Exact name/alias match first, then the longest alias contained in the input."""
    wanted = " ".join(_clean(target_role).split())
    if not wanted:
        return None
    padded = f" {wanted} "
    best: tuple[int, RoleProfile] | None = None
    for role in load_roles():
        names = [_clean(role.name), *(_clean(a) for a in role.aliases)]
        for name in names:
            name = " ".join(name.split())
            if name == wanted:
                return role
            if f" {name} " in padded and (best is None or len(name) > best[0]):
                best = (len(name), role)
    return best[1] if best else None
