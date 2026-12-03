"""FastAPI dependencies (overridable in tests)."""

from __future__ import annotations

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.llm.base import LLMClient
from app.llm.gemini import GeminiClient


@lru_cache
def _gemini(api_key: str, max_output_tokens: int, thinking_level: str | None) -> GeminiClient:
    return GeminiClient(api_key, max_output_tokens=max_output_tokens, thinking_level=thinking_level)


def get_llm() -> LLMClient | None:
    """None means AI is off (kill switch) or not configured: the deterministic path is used."""
    settings: Settings = get_settings()
    if not settings.llm_configured or settings.gemini_api_key is None:
        return None
    return _gemini(
        settings.gemini_api_key.get_secret_value(),
        settings.llm_max_output_tokens,
        settings.gemini_thinking_level,
    )
