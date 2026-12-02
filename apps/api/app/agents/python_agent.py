"""Python analysis agent: LLM selects one typed statistical tool; the tool runs
deterministically. No arbitrary code execution."""

from __future__ import annotations

import pandas as pd

from app.agents.prompts import ANALYSIS_SYSTEM
from app.agents.supervisor import schema_block
from app.providers.base import LLMProvider, Usage
from app.schemas.llm import AnalysisChoice
from app.tools import analysis_tools
from app.tools.analysis_tools import AnalysisError
from app.tools.results import ToolResult


def run_python_agent(
    provider: LLMProvider, df: pd.DataFrame, *, schema: dict[str, str], table: str, question: str
) -> tuple[ToolResult | None, Usage, str]:
    user = f"{schema_block(table, schema)}\n\nQuestion: {question}"
    sel = provider.structured(
        purpose="analysis", system=ANALYSIS_SYSTEM, user=user, schema=AnalysisChoice
    )
    c = sel.value
    try:
        if c.method == "describe":
            result = analysis_tools.describe(df, c.columns or None)
        elif c.method == "missing_values":
            result = analysis_tools.missing_values(df)
        elif c.method == "correlation":
            result = analysis_tools.correlation(df)
        elif c.method == "group_aggregate":
            result = analysis_tools.group_aggregate(df, c.group_by, c.metric, c.agg)
        elif c.method == "outliers":
            result = analysis_tools.outliers_iqr(df, c.column)
        elif c.method == "t_test":
            result = analysis_tools.t_test(df, c.column, c.group_col)
        else:  # pragma: no cover - schema-constrained
            raise AnalysisError(f"Unknown analysis method {c.method!r}")
    except AnalysisError as exc:
        return None, sel.usage, str(exc)
    return result, sel.usage, ""
