from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    title: str = Field(default="New analysis", max_length=300)
    dataset_id: str | None = None


class SessionResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    dataset_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    run_id: str | None
    extra: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
