"""Dataset profiling: schema inference, column statistics, data-quality score.

Pure/deterministic (no LLM). Used by the ingestion path and tested directly.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _semantic_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    # try to detect date-like / numeric-like object columns
    non_null = series.dropna()
    if non_null.empty:
        return "unknown"
    sample = non_null.astype(str).head(50)
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    if parsed.notna().mean() >= 0.9:
        return "datetime"
    return "categorical" if non_null.nunique() <= max(20, int(0.5 * len(non_null))) else "text"


def profile_column(series: pd.Series) -> dict[str, Any]:
    n = len(series)
    null_count = int(series.isna().sum())
    non_null = series.dropna()
    info: dict[str, Any] = {
        "dtype": str(series.dtype),
        "semantic_type": _semantic_type(series),
        "null_count": null_count,
        "null_pct": round(100 * null_count / n, 2) if n else 0.0,
        "unique_count": int(non_null.nunique()),
    }
    if pd.api.types.is_numeric_dtype(series) and not non_null.empty:
        info.update(
            {
                "min": float(np.nanmin(non_null.to_numpy(dtype="float64", na_value=np.nan))),
                "max": float(np.nanmax(non_null.to_numpy(dtype="float64", na_value=np.nan))),
                "mean": round(float(non_null.mean()), 6),
                "std": round(float(non_null.std(ddof=0)), 6) if len(non_null) > 1 else 0.0,
            }
        )
    else:
        info["sample_values"] = [str(v) for v in non_null.unique()[:5]]
    return info


def data_quality_score(df: pd.DataFrame, duplicate_rows: int) -> float:
    """0–100. Penalizes missing values and duplicate rows. Simple + explainable."""
    if df.empty:
        return 0.0
    total_cells = df.shape[0] * df.shape[1]
    completeness = 1 - (int(df.isna().sum().sum()) / total_cells) if total_cells else 0
    uniqueness = 1 - (duplicate_rows / df.shape[0]) if df.shape[0] else 0
    score = 100 * (0.7 * completeness + 0.3 * uniqueness)
    return round(max(0.0, min(100.0, score)), 2)


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    duplicate_rows = int(df.duplicated().sum())
    columns = {col: profile_column(df[col]) for col in df.columns}
    schema = {col: columns[col]["semantic_type"] for col in df.columns}
    return {
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
        "duplicate_rows": duplicate_rows,
        "schema": schema,
        "columns": columns,
        "data_quality_score": data_quality_score(df, duplicate_rows),
    }
