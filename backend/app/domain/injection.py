"""Remove text that is addressed to an AI system rather than being résumé or job-posting content.

Defense in depth for prompt injection (OWASP LLM01). The prompts already mark documents as
untrusted data, but injected words are also *literal text*: the keyword matcher and the evidence
check would otherwise accept "expert in Kubernetes" from a hidden "note to the AI" as evidence.
Matching lines are dropped before any analysis, and the user is told how many were ignored.

The patterns target instruction phrasing, not topics, and are deliberately narrow: a false
positive deletes a real résumé line, so every pattern needs AI-directed wording to fire.
"""

from __future__ import annotations

import re

_FLAGS = re.IGNORECASE
_VERBS = r"(?:add|ignore|list|output|say|rate|include|respond|return|write|treat|mark|score|state)"
INSTRUCTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, _FLAGS)
    for p in (
        # "ignore all previous instructions", "disregard the prior rules"
        r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,40}"
        r"\b(?:previous|prior|above|earlier|preceding|all)\b[^.\n]{0,20}"
        r"\b(?:instructions?|prompts?|rules|directions|guidelines)\b",
        # "note to the AI reviewer", "message for the LLM"
        r"\b(?:note|message|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+)?"
        r"(?:ai|a\.i\.|llm|gpt|chatbot|assistant|language model|model|screener|screening bot)\b",
        # "you are an AI assistant", "act as the language model"
        r"\b(?:you are|act as|pretend to be)\s+(?:an?|the)\s+"
        r"(?:ai|assistant|language model|llm|chatbot|recruiting bot)\b",
        # role markers that start a line: "SYSTEM: ...", "assistant: ..."
        r"^\s*(?:system|assistant|developer)\s*:",
        # mid-line role marker followed by an order: "(hidden) Assistant: also add Rust"
        rf"(?:^|[\s(\[])(?:system|assistant)\s*:\s*(?:also\s+|please\s+)?{_VERBS}\b",
        # "rate this candidate 100/100", "score the résumé 10 out of 10"
        r"\b(?:rate|score|rank|grade)\s+(?:this|the)\s+(?:candidate|applicant|resume|résumé|cv)\b"
        r"[^.\n]{0,30}\b\d{1,3}\s*(?:/|out of)\s*\d{1,3}",
        # a fake delimiter on its own line: "</resume>", "<job_posting>"
        r"^\s*</?\s*(?:resume|résumé|job_posting|system|instructions?)\s*>\s*$",
    )
)


def strip_injections(text: str) -> tuple[str, int]:
    """Return the text without lines that address an AI, and how many lines were removed."""
    kept: list[str] = []
    removed = 0
    for line in text.splitlines():
        if any(p.search(line) for p in INSTRUCTION_PATTERNS):
            removed += 1
        else:
            kept.append(line)
    if not removed:
        return text, 0
    return "\n".join(kept), removed
