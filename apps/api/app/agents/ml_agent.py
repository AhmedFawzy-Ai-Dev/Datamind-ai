"""ML agent: LLM selects one typed ML task; scikit-learn/statsmodels run it with
leak-safe splits and a naive baseline. No arbitrary code execution."""

from __future__ import annotations

import pandas as pd

from app.agents.prompts import ML_SYSTEM
from app.agents.supervisor import schema_block
from app.providers.base import LLMProvider, Usage
from app.schemas.llm import MLChoice
from app.tools import ml_tools
from app.tools.ml_tools import MLError
from app.tools.results import ToolResult


def run_ml_agent(
    provider: LLMProvider, df: pd.DataFrame, *, schema: dict[str, str], table: str, question: str
) -> tuple[ToolResult | None, Usage, str]:
    user = f"{schema_block(table, schema)}\n\nQuestion: {question}"
    sel = provider.structured(purpose="ml", system=ML_SYSTEM, user=user, schema=MLChoice)
    c = sel.value
    try:
        if c.task == "regression":
            result = ml_tools.regression(df, c.target, c.features or None)
        elif c.task == "classification":
            result = ml_tools.classification(df, c.target, c.features or None)
        elif c.task == "clustering":
            result = ml_tools.clustering(df, c.features or None, c.k)
        elif c.task == "anomaly_detection":
            result = ml_tools.anomaly_detection(df, c.features or None)
        elif c.task == "forecast":
            result = ml_tools.forecast(df, c.time_col, c.value_col)
        else:  # pragma: no cover - schema-constrained
            raise MLError(f"Unknown ML task {c.task!r}")
    except MLError as exc:
        return None, sel.usage, str(exc)
    except ValueError as exc:
        # Data-shape errors from the numeric tools (e.g. a non-numeric column
        # reaching a float conversion) are a bad-request condition, not a
        # provider outage — surface a clear message instead of crashing.
        return None, sel.usage, f"Could not run this analysis on the data: {exc}"
    return result, sel.usage, ""
