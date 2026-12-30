"""An LLMClient wrapper that records every call (raw output, tokens, latency) for the evals.

It sits between the real client and `run_analysis`, so the production code path is measured
unchanged, while the evals can still see what the model said before verification removed anything.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.llm.base import LLMClient, LLMError, LLMResult


@dataclass
class CallRecord:
    schema: str
    model: str
    ok: bool
    latency_s: float
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    data: BaseModel | None = None


class Pacer:
    """Keeps a minimum gap between call starts, shared by every case, to respect rate limits."""

    def __init__(self, min_interval_s: float = 0.0) -> None:
        self.min_interval_s = min_interval_s
        self._lock = threading.Lock()
        self._last_start = 0.0

    def wait(self) -> None:
        if self.min_interval_s <= 0:
            return
        with self._lock:
            delay = self._last_start + self.min_interval_s - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self._last_start = time.monotonic()


@dataclass
class RecordingLLM:
    """One per case run, so its `calls` belong to exactly one analysis."""

    inner: LLMClient
    pacer: Pacer = field(default_factory=Pacer)
    calls: list[CallRecord] = field(default_factory=list)

    def generate_json[T: BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        model: str,
        timeout_seconds: float,
    ) -> LLMResult[T]:
        self.pacer.wait()
        started = time.monotonic()
        try:
            result = self.inner.generate_json(
                system=system,
                user=user,
                schema=schema,
                model=model,
                timeout_seconds=timeout_seconds,
            )
        except LLMError as exc:
            self.calls.append(
                CallRecord(
                    schema=schema.__name__,
                    model=model,
                    ok=False,
                    latency_s=time.monotonic() - started,
                    error=str(exc)[:300],
                )
            )
            raise
        self.calls.append(
            CallRecord(
                schema=schema.__name__,
                model=result.model,
                ok=True,
                latency_s=time.monotonic() - started,
                input_tokens=result.input_tokens or 0,
                output_tokens=result.output_tokens or 0,
                data=result.data,
            )
        )
        return result

    def last_ok(self, schema: str) -> BaseModel | None:
        for call in reversed(self.calls):
            if call.schema == schema and call.ok:
                return call.data
        return None
