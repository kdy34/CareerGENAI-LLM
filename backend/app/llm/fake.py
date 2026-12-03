"""Deterministic LLM double for tests: returns scripted outputs per schema, or raises."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.llm.base import LLMError, LLMResult

Responder = Callable[[str, str, str], dict[str, Any]]


@dataclass
class FakeLLMClient:
    """`responses` maps schema class name to a dict or a callable(system, user, model) -> dict."""

    responses: dict[str, dict[str, Any] | Responder] = field(default_factory=dict)
    fail_models: set[str] = field(default_factory=set)
    transient_failures: dict[str, int] = field(default_factory=dict)
    calls: list[dict[str, str]] = field(default_factory=list)

    def generate_json[T: BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        model: str,
        timeout_seconds: float,
    ) -> LLMResult[T]:
        self.calls.append({"schema": schema.__name__, "model": model, "user": user})
        if model in self.fail_models or "*" in self.fail_models:
            raise LLMError(f"{model}: simulated failure")
        if self.transient_failures.get(model, 0) > 0:
            self.transient_failures[model] -= 1
            raise LLMError(f"{model}: simulated 503", retryable=True)
        spec = self.responses.get(schema.__name__)
        if spec is None:
            raise LLMError(f"no scripted response for {schema.__name__}")
        payload = spec(system, user, model) if callable(spec) else spec
        return LLMResult(
            data=schema.model_validate(payload), model=model, input_tokens=100, output_tokens=50
        )
