"""Supervisor: capability classification (intent → which specialist runs)."""

from __future__ import annotations

from app.agents.prompts import INTENT_SYSTEM
from app.providers.base import LLMProvider, StructuredResult
from app.schemas.llm import IntentDecision


def schema_block(table: str, schema: dict[str, str]) -> str:
    cols = "\n".join(f"  - {col}: {typ}" for col, typ in schema.items())
    return f"Table: {table}\nColumns:\n{cols}"


def classify_intent(
    provider: LLMProvider, *, question: str, table: str, schema: dict[str, str]
) -> StructuredResult[IntentDecision]:
    user = f"{schema_block(table, schema)}\n\nUser question: {question}"
    return provider.structured(
        purpose="intent", system=INTENT_SYSTEM, user=user, schema=IntentDecision
    )
