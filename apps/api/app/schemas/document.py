from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    id: str
    workspace_id: str
    name: str
    format: str
    status: str
    chunk_count: int
    version: int
    created_at: datetime

    model_config = {"from_attributes": True}
