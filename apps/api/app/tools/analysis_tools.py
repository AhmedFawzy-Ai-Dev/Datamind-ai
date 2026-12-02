"""Typed, deterministic statistical analysis tools over a pandas DataFrame.

Preferred over arbitrary LLM-generated Python: every operation is a reviewed
function with known behaviour and a bounded output.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from app.tools.results import ToolResult


class AnalysisError(ValueError):
    pass


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def describe(df: pd.DataFrame, columns: list[str] | None = None) -> ToolResult:
    cols = columns or _numeric_columns(df)
    cols = [c for c in cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if not cols:
        raise AnalysisError("No numeric columns to describe.")
    res = ToolResult(summary="", columns=["column", "count", "mean", "std", "min", "max"])
    lines = []
    for c in cols:
        s = df[c].dropna()
        count, mean, std = (
            float(len(s)),
            float(s.mean()),
            float(s.std(ddof=1) if len(s) > 1 else 0.0),
        )
        mn, mx = float(s.min()), float(s.max())
        res.rows.append([c, count, round(mean, 4), round(std, 4), mn, mx])
        res.add_numbers(count, mean, std, mn, mx)
        lines.append(
            f"{c}: mean={mean:.4g}, std={std:.4g}, min={mn:.4g}, max={mx:.4g}, n={int(count)}"
        )
    res.summary = "Descriptive statistics:\n" + "\n".join(lines)
    return res


def missing_values(df: pd.DataFrame) -> ToolResult:
    res = ToolResult(summary="", columns=["column", "missing", "missing_pct"])
    n = len(df)
    lines = []
    for c in df.columns:
        miss = int(df[c].isna().sum())
        pct = round(100 * miss / n, 2) if n else 0.0
        res.rows.append([c, miss, pct])
        res.add_numbers(miss, pct)
        if miss:
            lines.append(f"{c}: {miss} missing ({pct}%)")
    res.summary = "Missing values:\n" + ("\n".join(lines) if lines else "no missing values found")
    return res


def correlation(df: pd.DataFrame, method: str = "pearson") -> ToolResult:
    cols = _numeric_columns(df)
    if len(cols) < 2:
        raise AnalysisError("Need at least two numeric columns for correlation.")
    corr = df[cols].corr(
        method=method if method in ("pearson", "spearman", "kendall") else "pearson"
    )
    res = ToolResult(summary="", columns=["pair", "correlation"])
    lines = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = float(corr.iloc[i, j])
            if np.isnan(val):
                continue
            res.rows.append([f"{cols[i]} ~ {cols[j]}", round(val, 4)])
            res.add_numbers(val)
            lines.append(f"{cols[i]} ~ {cols[j]}: r={val:.4f}")
    res.summary = f"Pairwise {method} correlation:\n" + "\n".join(lines)
    return res


def group_aggregate(df: pd.DataFrame, group_by: str, metric: str, agg: str = "sum") -> ToolResult:
    if group_by not in df.columns or metric not in df.columns:
        raise AnalysisError("Unknown column for grouping/metric.")
    if agg not in {"sum", "mean", "min", "max", "count", "median"}:
        raise AnalysisError(f"Unsupported aggregation: {agg}")
    grouped = getattr(df.groupby(group_by)[metric], agg)().sort_values(ascending=False)
    res = ToolResult(summary="", columns=[group_by, f"{agg}_{metric}"])
    lines = []
    for key, val in grouped.items():
        fv = float(val)
        res.rows.append([str(key), round(fv, 4)])
        res.add_numbers(fv)
        lines.append(f"{key}: {fv:.4g}")
    res.summary = f"{agg}({metric}) by {group_by}:\n" + "\n".join(lines)
    return res


def outliers_iqr(df: pd.DataFrame, column: str) -> ToolResult:
    if column not in df.columns or not pd.api.types.is_numeric_dtype(df[column]):
        raise AnalysisError("Column must be numeric for outlier detection.")
    s = df[column].dropna()
    q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    count = int(((s < low) | (s > high)).sum())
    res = ToolResult(
        summary="", metrics={"q1": q1, "q3": q3, "lower": low, "upper": high, "outliers": count}
    )
    res.add_numbers(q1, q3, low, high, count)
    res.summary = (
        f"IQR outliers in {column}: {count} outside [{low:.4g}, {high:.4g}] "
        f"(Q1={q1:.4g}, Q3={q3:.4g})"
    )
    return res


def t_test(df: pd.DataFrame, column: str, group_col: str) -> ToolResult:
    if column not in df.columns or group_col not in df.columns:
        raise AnalysisError("Unknown column(s) for t-test.")
    groups = df[group_col].dropna().unique()
    if len(groups) != 2:
        raise AnalysisError(f"Two-sample t-test needs exactly 2 groups; found {len(groups)}.")
    a = df[df[group_col] == groups[0]][column].dropna()
    b = df[df[group_col] == groups[1]][column].dropna()
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    t_stat, p_val = float(t_stat), float(p_val)
    res = ToolResult(
        summary="",
        metrics={
            "t_statistic": round(t_stat, 4),
            "p_value": round(p_val, 6),
            "group_a": str(groups[0]),
            "group_b": str(groups[1]),
            "mean_a": round(float(a.mean()), 4),
            "mean_b": round(float(b.mean()), 4),
        },
    )
    res.add_numbers(t_stat, p_val, float(a.mean()), float(b.mean()))
    sig = "significant" if p_val < 0.05 else "not significant"
    res.summary = (
        f"Welch t-test of {column} between {groups[0]} and {groups[1]}: "
        f"t={t_stat:.4f}, p={p_val:.4g} ({sig} at α=0.05)."
    )
    return res
