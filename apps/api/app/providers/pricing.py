"""Cost estimation.

SNAPSHOT (2026-12-01): prices move monthly — re-verify against official provider
pricing pages before relying on figures. Keyed by substring match on the model
id so new point-releases inherit a sane default. Values are USD per 1M tokens.
Unknown models fall back to a conservative default rather than silently $0.
"""

from __future__ import annotations

# (input_per_million, output_per_million)
_PRICES: dict[str, tuple[float, float]] = {
    # Google Gemini (verify)
    "flash-lite": (0.10, 0.40),
    "flash": (0.30, 2.50),
    "pro": (1.50, 11.0),
    # OpenAI (verify)
    "gpt": (2.0, 8.0),
    # Anthropic (verify)
    "haiku": (0.10, 0.50),
    "sonnet": (2.0, 10.0),
    "opus": (4.0, 20.0),
    # Embeddings (input only)
    "embedding": (0.15, 0.0),
    "text-embedding-3-small": (0.02, 0.0),
    "text-embedding-3-large": (0.13, 0.0),
}

_DEFAULT = (1.0, 4.0)  # conservative fallback for unknown models


def _rate(model: str) -> tuple[float, float]:
    m = (model or "").lower()
    # longest matching key wins (so 'flash-lite' beats 'flash')
    best: tuple[int, tuple[float, float]] | None = None
    for key, rate in _PRICES.items():
        if key in m and (best is None or len(key) > best[0]):
            best = (len(key), rate)
    return best[1] if best else _DEFAULT


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    in_rate, out_rate = _rate(model)
    cost = (input_tokens / 1_000_000) * in_rate + (output_tokens / 1_000_000) * out_rate
    return round(cost, 8)
