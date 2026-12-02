"""Deterministic mock provider for tests and offline development.

Handlers map a `purpose` to a callable returning a schema instance, so tests
script exact LLM behaviour with no network and no API cost. Without a handler,
a conservative default keeps the graph runnable.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel

from app.providers.base import ChatResult, LLMProvider, StructuredResult, Usage

T = TypeVar("T", bound=BaseModel)

Handler = Callable[..., BaseModel]


class MockProvider(LLMProvider):
    name = "mock"

    def __init__(
        self,
        handlers: dict[str, Handler] | None = None,
        *,
        model: str = "mock-model",
        usage: Usage | None = None,
    ) -> None:
        self.model = model
        self.handlers: dict[str, Handler] = handlers or {}
        self._usage_each = usage or Usage(50, 20, 0.0)
        self.calls: list[dict[str, str]] = []

    def set_handler(self, purpose: str, handler: Handler) -> None:
        self.handlers[purpose] = handler

    def structured(
        self, *, purpose: str, system: str, user: str, schema: type[T]
    ) -> StructuredResult[T]:
        self.calls.append({"purpose": purpose, "user": user})
        handler = self.handlers.get(purpose)
        if handler is not None:
            value = handler(system=system, user=user, schema=schema)
            if not isinstance(value, schema):
                raise TypeError(
                    f"mock handler for {purpose!r} returned {type(value)}, expected {schema}"
                )
        else:
            value = self._default(purpose, schema)
        return StructuredResult(value=value, usage=self._usage_each)

    def chat(self, *, purpose: str, system: str, user: str) -> ChatResult:
        self.calls.append({"purpose": purpose, "user": user})
        handler = self.handlers.get(purpose)
        text = handler(system=system, user=user, schema=str) if handler else f"[mock:{purpose}]"  # type: ignore[arg-type]
        return ChatResult(text=str(text), usage=self._usage_each)

    @staticmethod
    def _default(purpose: str, schema: type[T]) -> T:
        # Build a minimal valid instance from the schema's declared defaults.
        try:
            return schema()  # type: ignore[call-arg]
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"No mock handler registered for purpose {purpose!r} and schema "
                f"{schema.__name__} has no usable default."
            ) from exc
