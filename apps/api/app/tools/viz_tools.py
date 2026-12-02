"""Deterministic chart-spec construction + validation.

The visualization agent emits a validated JSON spec (not executable code); every
plotted value must trace to the underlying result, checked against the grounded
number set, so a chart can never depict a figure the analysis did not produce.
"""

from __future__ import annotations

from typing import Any

from app.schemas.viz import ChartSeries, ChartSpec
from app.security.validation import _matches


def build_chart_spec(
    columns: list[str], rows: list[list[Any]], *, title: str = ""
) -> ChartSpec | None:
    """Pick a categorical label column + numeric column(s) → bar chart. None if no fit."""
    if not columns or not rows:
        return None
    numeric_idx = [
        i
        for i in range(len(columns))
        if all(
            isinstance(r[i], (int, float)) and not isinstance(r[i], bool)
            for r in rows
            if i < len(r)
        )
    ]
    if not numeric_idx:
        return None
    label_idx = next((i for i in range(len(columns)) if i not in numeric_idx), None)
    if label_idx is None:
        return None
    if len(rows) > 50:  # keep charts legible
        rows = rows[:50]
    categories = [str(r[label_idx]) for r in rows]
    series = [ChartSeries(name=columns[i], values=[float(r[i]) for r in rows]) for i in numeric_idx]
    return ChartSpec(
        type="bar",
        title=title or f"{columns[numeric_idx[0]]} by {columns[label_idx]}",
        x_label=columns[label_idx],
        y_label=columns[numeric_idx[0]],
        categories=categories,
        series=series,
    )


def validate_chart_spec(
    spec: ChartSpec, grounded: list[float], *, tol_rel: float = 0.01, tol_abs: float = 0.5
) -> tuple[bool, list[float]]:
    """Return (ok, ungrounded_values). Every series value must be grounded."""
    ungrounded: list[float] = []
    for s in spec.series:
        for v in s.values:
            if not _matches(float(v), grounded, tol_rel=tol_rel, tol_abs=tol_abs):
                ungrounded.append(float(v))
    return (not ungrounded, ungrounded)
