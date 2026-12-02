"""Provider selection from settings.

Never silently falls back to a paid provider: an explicit `fallback_provider`
must be configured, and a missing key raises rather than switching vendors.
OpenAI and Anthropic share the same abstraction and arrive as thin wrappers;
for Phase 1 the implemented live provider is Google (Gemini), plus the mock.
"""

from __future__ import annotations

from app.config import Settings, get_settings
from app.providers.base import LLMProvider
from app.providers.mock import MockProvider


def get_provider(settings: Settings | None = None) -> LLMProvider:
    settings = settings or get_settings()
    provider = settings.llm_provider.lower()

    if provider == "mock":
        return MockProvider(model=settings.llm_model or "mock-model")

    if provider == "google":
        from app.providers.google import GoogleProvider

        return GoogleProvider(
            model=settings.llm_model,
            api_key=settings.google_api_key,
            timeout=settings.llm_request_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    if provider in {"openai", "anthropic"}:
        raise NotImplementedError(
            f"Provider {provider!r} is defined in the abstraction but its live wrapper "
            "lands in a later phase. Set LLM_PROVIDER=google or mock for now."
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")
