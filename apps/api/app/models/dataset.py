from __future__ import annotations

from typing import Any

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, PKMixin, TimestampMixin


class Dataset(Base, PKMixin, TimestampMixin):
    __tablename__ = "datasets"

    workspace_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(300))
    format: Mapped[str] = mapped_column(String(16), default="csv")
    table_name: Mapped[str] = mapped_column(String(64))  # DuckDB table id
    storage_uri: Mapped[str] = mapped_column(String(1024))  # local/object-store key
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    data_quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    schema_json: Mapped[dict[str, Any]] = mapped_column("schema_json", JSONType, default=dict)
    profile_json: Mapped[dict[str, Any]] = mapped_column("profile_json", JSONType, default=dict)
