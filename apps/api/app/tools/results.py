"""Unified result type for deterministic analysis/ML tools.

`numbers` is the set of every figure the tool computed; the validation gate
grounds the LLM's answer against it, so no agent can introduce a number that a
tool did not actually produce.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    summary: str  # human-readable, for the answer prompt
    numbers: list[float] = field(default_factory=list)  # groundable figures
    columns: list[str] = field(default_factory=list)  # optional tabular display
    rows: list[list[Any]] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)  # ML/stat metrics
    kind: str = "analysis"

    def add_numbers(self, *vals: float) -> None:
        for v in vals:
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if f == f:  # not NaN
                self.numbers.append(round(f, 6))
