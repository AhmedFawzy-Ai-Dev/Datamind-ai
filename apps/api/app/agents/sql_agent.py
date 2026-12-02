"""SQL agent: NL -> SQL -> AST validation -> read-only execution, with bounded
repair. Numbers never come from the model here — only from executed queries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import duckdb

from app.agents.prompts import SQL_SYSTEM
from app.providers.base import LLMProvider, Usage
from app.schemas.llm import SQLGeneration
from app.security.sql_guard import SQLValidationError, validate_sql
from app.tools.sql_tools import QueryExecutionError, execute_select


@dataclass
class SQLAgentResult:
    ok: bool
    executed_sql: str = ""
    explanation: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    row_count: int = 0
    attempts: int = 0
    usage: Usage = field(default_factory=Usage)
    error: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


def _schema_block(table: str, schema: dict[str, str]) -> str:
    cols = "\n".join(f"  - {col}: {typ}" for col, typ in schema.items())
    return f"Table: {table}\nColumns:\n{cols}"


def run_sql_agent(
    provider: LLMProvider,
    con: duckdb.DuckDBPyConnection,
    *,
    question: str,
    table_name: str,
    schema: dict[str, str],
    max_rows: int,
    max_retries: int,
) -> SQLAgentResult:
    allowed = {table_name}
    usage = Usage()
    tool_calls: list[dict[str, Any]] = []
    previous_error = ""

    for attempt in range(1, max_retries + 2):  # 1 initial + max_retries repairs
        user = f"{_schema_block(table_name, schema)}\n\nQuestion: {question}"
        if previous_error:
            user += f"\n\nThe previous query failed with this error. Fix it:\n{previous_error}"
        gen = provider.structured(purpose="sql", system=SQL_SYSTEM, user=user, schema=SQLGeneration)
        usage = usage + gen.usage
        raw_sql = gen.value.sql

        try:
            safe_sql = validate_sql(raw_sql, allowed_tables=allowed, max_rows=max_rows)
        except SQLValidationError as exc:
            previous_error = f"SQL rejected by safety validator: {exc}"
            tool_calls.append({"tool": "sql_guard", "status": "rejected", "detail": str(exc)})
            continue

        tool_calls.append({"tool": "sql_guard", "status": "ok", "sql": safe_sql})
        try:
            result = execute_select(con, safe_sql, max_rows=max_rows)
        except QueryExecutionError as exc:
            previous_error = f"Execution error: {exc}"
            tool_calls.append({"tool": "execute_select", "status": "error", "detail": str(exc)})
            continue

        tool_calls.append({"tool": "execute_select", "status": "ok", "row_count": result.row_count})
        return SQLAgentResult(
            ok=True,
            executed_sql=result.executed_sql,
            explanation=gen.value.explanation,
            columns=result.columns,
            rows=result.rows,
            row_count=result.row_count,
            attempts=attempt,
            usage=usage,
            tool_calls=tool_calls,
        )

    return SQLAgentResult(
        ok=False,
        attempts=max_retries + 1,
        usage=usage,
        error=previous_error or "SQL agent could not produce a valid query.",
        tool_calls=tool_calls,
    )
