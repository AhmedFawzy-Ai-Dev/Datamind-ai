"""Deterministic numeric grounding — the gate that prevents fabricated numbers.

Every number stated in an answer must match a value that actually appears in the
query result, or a simple aggregate deterministically derived from it (count,
sum, mean, min, max per numeric column). An LLM is never the sole judge of
numeric correctness.

Known MVP limitation: single-digit integers (0–9) are treated as prose (ordinals
like "top 3") and not flagged, unless explicitly declared as a claim. This avoids
false positives; it is documented and revisited when claims coverage improves.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

_NUMBER_RE = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")


@dataclass
class ValidationReport:
    grounded: bool
    checked: int
    ungrounded: list[float] = field(default_factory=list)
    detail: str = ""


def extract_numbers(text: str) -> list[float]:
    out: list[float] = []
    for m in _NUMBER_RE.findall(text or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            continue
    return out


def _numeric_values(columns: list[str], rows: list[list[Any]]) -> list[float]:
    vals: list[float] = []
    for row in rows:
        for cell in row:
            if isinstance(cell, bool):
                continue
            if isinstance(cell, (int, float)) and not (
                isinstance(cell, float) and math.isnan(cell)
            ):
                vals.append(float(cell))
    return vals


def grounded_value_set(columns: list[str], rows: list[list[Any]]) -> list[float]:
    """Raw cell values + derived aggregates per numeric column + row count."""
    grounded: set[float] = set()
    grounded.add(float(len(rows)))  # row_count is a legitimate groundable figure

    n_cols = len(columns)
    per_col: list[list[float]] = [[] for _ in range(n_cols)]
    for row in rows:
        for i in range(min(n_cols, len(row))):
            cell = row[i]
            if isinstance(cell, bool):
                continue
            if isinstance(cell, (int, float)) and not (
                isinstance(cell, float) and math.isnan(cell)
            ):
                v = float(cell)
                grounded.add(v)
                per_col[i].append(v)

    for col_vals in per_col:
        if not col_vals:
            continue
        grounded.add(float(len(col_vals)))
        grounded.add(float(sum(col_vals)))
        grounded.add(round(sum(col_vals) / len(col_vals), 6))
        grounded.add(float(min(col_vals)))
        grounded.add(float(max(col_vals)))
    return sorted(grounded)


def _matches(value: float, grounded: list[float], *, tol_rel: float, tol_abs: float) -> bool:
    for g in grounded:
        if abs(value - g) <= tol_abs:
            return True
        denom = max(abs(value), abs(g), 1e-9)
        if abs(value - g) / denom <= tol_rel:
            return True
    return False


def validate_numeric_grounding(
    answer: str,
    columns: list[str],
    rows: list[list[Any]],
    *,
    declared: list[float] | None = None,
    grounded_numbers: list[float] | None = None,
    tol_rel: float = 0.01,
    tol_abs: float = 0.5,
    ignore_small_integers: bool = True,
) -> ValidationReport:
    # The grounded set is derived ONLY from actual tool output: tabular results
    # plus any explicit figures the agent's deterministic tools computed. Declared
    # claims are numbers to verify, never numbers to trust.
    grounded = grounded_value_set(columns, rows)
    if grounded_numbers:
        grounded = sorted(set(grounded) | {round(float(n), 6) for n in grounded_numbers})

    to_check: list[float] = list(declared or [])  # declared claims always checked
    for num in extract_numbers(answer):
        if ignore_small_integers and float(num).is_integer() and 0 <= abs(num) <= 9:
            continue
        to_check.append(num)

    ungrounded: list[float] = []
    seen: set[float] = set()
    checked = 0
    for num in to_check:
        if num in seen:
            continue
        seen.add(num)
        checked += 1
        if not _matches(num, grounded, tol_rel=tol_rel, tol_abs=tol_abs):
            ungrounded.append(num)

    grounded_ok = not ungrounded
    detail = (
        "all numeric claims grounded in query results"
        if grounded_ok
        else f"ungrounded numbers not found in results: {ungrounded}"
    )
    return ValidationReport(
        grounded=grounded_ok, checked=checked, ungrounded=ungrounded, detail=detail
    )
