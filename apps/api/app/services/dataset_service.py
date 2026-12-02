"""Persistent dataset service: metadata in the relational DB, raw bytes in
storage, analytical data in a process-global DuckDB connection (lazy-loaded).
"""

from __future__ import annotations

import threading
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import gen_id
from app.ingestion.csv_ingest import load_csv
from app.ingestion.profiling import profile_dataframe
from app.models import Dataset
from app.services.storage import Storage


def _json_safe(value: Any) -> Any:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _table_name(dataset_id: str) -> str:
    return "ds_" + dataset_id[:16]


class DatasetService:
    """One instance per process; holds the DuckDB connection + storage."""

    def __init__(
        self, storage: Storage, *, max_upload_mb: int = 50, preview_rows: int = 20
    ) -> None:
        self._con = duckdb.connect(database=":memory:")
        self._storage = storage
        self._max_upload_mb = max_upload_mb
        self._preview_rows = preview_rows
        self._loaded: set[str] = set()
        self._lock = threading.Lock()

    def connection(self) -> duckdb.DuckDBPyConnection:
        return self._con

    def register_csv(self, db: Session, *, workspace_id: str, data: bytes, name: str) -> Dataset:
        df = load_csv(data, max_size_mb=self._max_upload_mb)
        profile = profile_dataframe(df)
        dataset_id = gen_id()
        table = _table_name(dataset_id)
        key = f"{workspace_id}/{dataset_id}.csv"
        self._storage.save(key, data)
        self._load_df(df, table)

        dataset = Dataset(
            id=dataset_id,
            workspace_id=workspace_id,
            name=name,
            format="csv",
            table_name=table,
            storage_uri=key,
            row_count=profile["row_count"],
            column_count=profile["column_count"],
            data_quality_score=profile["data_quality_score"],
            schema_json=profile["schema"],
            profile_json=profile,
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return dataset

    def resolve_for_query(self, db: Session, *, workspace_id: str, dataset_id: str) -> Dataset:
        dataset = db.scalar(
            select(Dataset).where(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id)
        )
        if dataset is None:
            raise LookupError(dataset_id)
        self._ensure_loaded(dataset)
        return dataset

    def preview(self, dataset: Dataset, limit: int | None = None) -> list[dict[str, Any]]:
        self._ensure_loaded(dataset)
        n = limit or self._preview_rows
        df = self._con.execute(f'SELECT * FROM "{dataset.table_name}" LIMIT {n}').fetchdf()
        return [{c: _json_safe(df.iloc[i][c]) for c in df.columns} for i in range(len(df))]

    def _ensure_loaded(self, dataset: Dataset) -> None:
        if dataset.table_name in self._loaded:
            return
        data = self._storage.read(dataset.storage_uri)
        df = load_csv(data, max_size_mb=self._max_upload_mb)
        self._load_df(df, dataset.table_name)

    def _load_df(self, df: pd.DataFrame, table: str) -> None:
        with self._lock:
            tmp = f"_tmp_{table}"
            self._con.register(tmp, df)
            self._con.execute(f'CREATE OR REPLACE TABLE "{table}" AS SELECT * FROM "{tmp}"')
            self._con.unregister(tmp)
            self._loaded.add(table)
