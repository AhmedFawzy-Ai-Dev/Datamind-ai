"""Validated visualization specification (returned as data, never executable code)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ChartType = Literal["bar", "line", "scatter", "histogram", "box", "heatmap", "pie"]


class ChartSeries(BaseModel):
    name: str
    values: list[float]


class ChartSpec(BaseModel):
    type: ChartType
    title: str = ""
    x_label: str = ""
    y_label: str = ""
    categories: list[str] = Field(default_factory=list)
    series: list[ChartSeries] = Field(default_factory=list)
