"""Provider-neutral LLM interface. Only adapters in this package import vendor SDKs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


class LLMError(Exception):
    """Any failure to get a valid, schema-conforming response."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    data: T
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMClient(Protocol):
    def generate_json[T: BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        model: str,
        timeout_seconds: float,
    ) -> LLMResult[T]:
        """Return output validated against `schema` or raise LLMError."""
        ...
