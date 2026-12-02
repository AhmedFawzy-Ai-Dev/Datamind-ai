"""Deterministic SQL execution against DuckDB (read-only, bounded)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import duckdb


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    executed_sql: str


class QueryExecutionError(RuntimeError):
    """Raised when a validated query fails at execution time."""


def execute_select(con: duckdb.DuckDBPyConnection, sql: str, *, max_rows: int) -> QueryResult:
    """Execute an already-validated SELECT. The guard enforces LIMIT; this adds
    a hard fetch cap as defense in depth."""
    try:
        cur = con.cursor()
        cur.execute(sql)
        columns = [d[0] for d in cur.description] if cur.description else []
        fetched = cur.fetchmany(max_rows + 1)
    except duckdb.Error as exc:
        raise QueryExecutionError(str(exc)) from exc

    truncated = len(fetched) > max_rows
    rows = [list(r) for r in fetched[:max_rows]]
    result_sql = sql + (f"\n-- note: results truncated to {max_rows} rows" if truncated else "")
    return QueryResult(columns=columns, rows=rows, row_count=len(rows), executed_sql=result_sql)
