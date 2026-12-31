"""Gemini adapter (google-genai SDK) with native JSON-schema output."""

from __future__ import annotations

import logging
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMError, LLMResult

logger = logging.getLogger(__name__)


def inline_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve local $refs so the schema works with every structured-output implementation."""
    defs: dict[str, Any] = schema.get("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                return resolve(defs[ref.split("/")[-1]])
            out: dict[str, Any] = {}
            for key, value in node.items():
                if key in ("$defs", "title"):  # schema keywords, not data
                    continue
                if key == "properties" and isinstance(value, dict):
                    # Keys here are field names (a field may be called "title").
                    out[key] = {name: resolve(sub) for name, sub in value.items()}
                else:
                    out[key] = resolve(value)
            return out
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    result: dict[str, Any] = resolve(schema)
    return result


class GeminiClient:
    def __init__(
        self,
        api_key: str,
        *,
        max_output_tokens: int,
        thinking_level: str | None = None,
    ) -> None:
        self._client = genai.Client(api_key=api_key)
        self._max_output_tokens = max_output_tokens
        self._thinking_level = thinking_level

    def generate_json[T: BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        model: str,
        timeout_seconds: float,
    ) -> LLMResult[T]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.2,
            max_output_tokens=self._max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=inline_schema(schema.model_json_schema()),
            http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
        )
        if self._thinking_level:
            config.thinking_config = types.ThinkingConfig(thinking_level=self._thinking_level)

        try:
            response = self._client.models.generate_content(
                model=model, contents=user, config=config
            )
        except genai_errors.APIError as exc:
            # Provider messages describe the request/schema problem, never the user's text.
            detail = " ".join(str(exc.message or exc.status or "").split())[:300]
            raise LLMError(
                f"{model}: API error {exc.code}: {detail}",
                retryable=exc.code in (429, 500, 502, 503, 504),
            ) from exc
        except Exception as exc:  # network errors, timeouts
            raise LLMError(f"{model}: {type(exc).__name__}") from exc

        text = response.text or ""
        if not text.strip():
            raise LLMError(f"{model}: empty response")
        try:
            data = schema.model_validate_json(text)
        except ValidationError as exc:
            raise LLMError(f"{model}: output failed schema validation") from exc

        usage = response.usage_metadata
        return LLMResult(
            data=data,
            model=model,
            input_tokens=usage.prompt_token_count if usage else None,
            output_tokens=usage.candidates_token_count if usage else None,
        )
