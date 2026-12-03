"""Evidence verification: a claim about the résumé is only shown if its quote is really there."""

from __future__ import annotations

import re
import unicodedata

_QUOTES = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "•": " ",
        "●": " ",
        "▪": " ",
        " ": " ",
    }
)


def normalize_for_match(text: str) -> str:
    """Lowercase, unify quotes/dashes/bullets, collapse whitespace."""
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES).lower()
    return re.sub(r"\s+", " ", text).strip()


class EvidenceIndex:
    """Normalized résumé text, built once per analysis."""

    MIN_QUOTE_CHARS = 3

    def __init__(self, text: str) -> None:
        self.raw = text
        self.normalized = normalize_for_match(text)

    def contains(self, quote: str) -> bool:
        q = normalize_for_match(quote).strip(" .,;:-\"'")
        return len(q) >= self.MIN_QUOTE_CHARS and q in self.normalized

    def line_around(self, match_start: int, match_end: int, width: int = 160) -> str:
        """The résumé line containing a match, trimmed to `width` chars around it."""
        line_start = self.raw.rfind("\n", 0, match_start) + 1
        line_end = self.raw.find("\n", match_end)
        line_end = len(self.raw) if line_end == -1 else line_end
        line = self.raw[line_start:line_end]
        rel_start, rel_end = match_start - line_start, match_end - line_start
        if len(line) > width:
            half = max(0, (width - (rel_end - rel_start)) // 2)
            lo = max(0, rel_start - half)
            line = line[lo : lo + width]
        return re.sub(r"\s+", " ", line).strip(" •-*\t")


def clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
