from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DatasetSummary(BaseModel):
    id: str
    name: str
    row_count: int
    column_count: int
    data_quality_score: float
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetResponse(BaseModel):
    id: str
    workspace_id: str
    name: str
    row_count: int
    column_count: int
    data_quality_score: float
    schema_: dict[str, str]
    columns: dict[str, dict[str, Any]]
    duplicate_rows: int
    preview: list[dict[str, Any]]
    created_at: datetime

    model_config = {"populate_by_name": True}
