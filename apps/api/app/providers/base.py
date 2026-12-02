"""Provider-agnostic LLM interface.

The interface deliberately avoids leaking any vendor/langchain types into its
signatures: inputs are plain strings + a Pydantic schema, outputs are plain
dataclasses. Real providers wrap LangChain models internally; the mock is pure
Python. This keeps the orchestration layer decoupled from provider churn.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

from app.providers.pricing import estimate_cost

T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            round(self.cost_usd + other.cost_usd, 8),
        )


@dataclass
class StructuredResult[T: BaseModel]:
    value: T
    usage: Usage


@dataclass
class ChatResult:
    text: str
    usage: Usage


class LLMProvider(ABC):
    """Chat + structured-output + (optional) embeddings, with token accounting."""

    name: str = "base"
    model: str = ""

    @abstractmethod
    def structured(
        self, *, purpose: str, system: str, user: str, schema: type[T]
    ) -> StructuredResult[T]:
        """Return a validated instance of `schema`. `purpose` labels the call
        (e.g. 'intent', 'sql', 'answer') for logging and for test mocking."""

    @abstractmethod
    def chat(self, *, purpose: str, system: str, user: str) -> ChatResult: ...

    def embed(self, texts: list[str]) -> list[list[float]]:  # pragma: no cover - Phase 3
        raise NotImplementedError("Embeddings arrive in Phase 3 (RAG).")

    def capabilities(self) -> dict[str, bool]:
        return {"structured_output": True, "tool_calling": True, "embeddings": False}

    def _usage(self, input_tokens: int, output_tokens: int) -> Usage:
        return Usage(
            input_tokens,
            output_tokens,
            estimate_cost(self.model, input_tokens, output_tokens),
        )
