"""Versioned prompt files. Each file has a `version` header plus `## system` and `## user` parts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent
_DATA_TAGS = re.compile(r"</?\s*(resume|job_posting)\s*>", re.IGNORECASE)


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    user: str

    def render(self, **values: str) -> tuple[str, str]:
        return self.system.format(**values), self.user.format(**values)


def neutralize(data: str) -> str:
    """Stop user data from closing or opening our delimiter tags."""
    return _DATA_TAGS.sub(lambda m: m.group(0).replace("<", "‹").replace(">", "›"), data)


_PROMPT_NAME = re.compile(r"^[a-z][a-z_]*_v\d+$")


def parse_prompt(text: str, name: str = "prompt") -> Prompt:
    """Parse a prompt file: a `version` header, then `## system` and `## user` sections."""
    header = re.search(r"^---\s*\nversion:\s*(\S+)\s*\n---\s*\n", text)
    if not header:
        raise ValueError(f"prompt {name} has no version header")
    body = text[header.end() :]
    parts = re.split(r"^## (system|user)\s*$", body, flags=re.MULTILINE)
    sections = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    return Prompt(version=header.group(1), system=sections["system"], user=sections["user"])


@lru_cache
def load_prompt(name: str, directory: Path = PROMPT_DIR) -> Prompt:
    if not _PROMPT_NAME.match(name):
        raise ValueError(f"invalid prompt name: {name!r}")
    return parse_prompt((directory / f"{name}.md").read_text(encoding="utf-8"), name)
