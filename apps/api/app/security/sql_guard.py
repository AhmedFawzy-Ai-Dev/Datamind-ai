"""AST-based SQL safety validation using SQLGlot.

Enforces: single statement, SELECT-only (CTEs allowed), no DDL/DML, table
allowlist, denied functions (incl. DuckDB file/system access), and a row LIMIT
(injected or clamped). Returns the normalized, safe SQL to execute.
"""

from __future__ import annotations

import re

import sqlglot
from sqlglot import exp

DIALECT = "duckdb"

# High-risk tokens blocked by a literal word-boundary backstop regardless of how
# the dialect parses them (defense in depth over the AST checks). Kept to names
# that are implausible as column identifiers to avoid false rejections.
_HIGH_RISK_BACKSTOP = re.compile(
    r"\b(read_csv(_auto)?|read_parquet|read_json(_auto)?|read_text|parquet_scan|csv_scan|"
    r"sniff_csv|install|pragma|getenv|current_setting)\b",
    re.IGNORECASE,
)

# Expression types that must never appear anywhere in the tree.
_FORBIDDEN_TYPES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.TruncateTable,
    exp.Command,  # e.g. PRAGMA/SET/CALL/COPY and other raw commands
    exp.Merge,
    exp.Grant,
)

# DuckDB functions that read files, touch the filesystem, or alter runtime state.
_DENIED_FUNCTIONS = {
    "read_csv",
    "read_csv_auto",
    "read_parquet",
    "read_json",
    "read_json_auto",
    "read_text",
    "glob",
    "copy",
    "install",
    "load",
    "pragma",
    "set",
    "call",
    "system",
    "sniff_csv",
    "parquet_scan",
    "csv_scan",
    "query",
    "getenv",
}


class SQLValidationError(ValueError):
    """Raised when generated SQL fails a safety check."""


def validate_sql(sql: str, *, allowed_tables: set[str], max_rows: int) -> str:
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql:
        raise SQLValidationError("Empty SQL.")

    if _HIGH_RISK_BACKSTOP.search(sql):
        raise SQLValidationError("SQL contains a disallowed file/system function.")

    try:
        statements = [s for s in sqlglot.parse(sql, read=DIALECT) if s is not None]
    except Exception as exc:  # noqa: BLE001
        raise SQLValidationError(f"Could not parse SQL: {exc}") from exc

    if len(statements) != 1:
        raise SQLValidationError("Exactly one statement is allowed.")

    stmt = statements[0]
    if not isinstance(stmt, exp.Select):
        raise SQLValidationError("Only read-only SELECT statements are allowed.")

    for node in stmt.walk():
        expr = node[0] if isinstance(node, tuple) else node
        if isinstance(expr, _FORBIDDEN_TYPES):
            raise SQLValidationError(f"Disallowed statement type: {type(expr).__name__}.")

    # Function denylist. Dangerous DuckDB file/system functions parse as
    # Anonymous (non-standard) expressions; standard funcs (SUM, COUNT, ...) are
    # fine and the regex backstop + forbidden-types cover command-style calls.
    for fn in stmt.find_all(exp.Anonymous):
        name = str(fn.name or "").lower()
        if name in _DENIED_FUNCTIONS:
            raise SQLValidationError(f"Disallowed function: {name}.")

    # Table allowlist (case-insensitive), ignoring CTE aliases.
    cte_names = {c.alias_or_name.lower() for c in stmt.find_all(exp.CTE)}
    allowed = {t.lower() for t in allowed_tables}
    for table in stmt.find_all(exp.Table):
        tname = table.name.lower()
        if tname in cte_names:
            continue
        if tname not in allowed:
            raise SQLValidationError(f"Access to table {table.name!r} is not authorized.")

    # Enforce a row LIMIT: inject if missing, clamp if too high.
    limit = stmt.args.get("limit")
    if limit is None:
        stmt = stmt.limit(max_rows)
    else:
        try:
            current = int(limit.expression.name)
        except (AttributeError, ValueError):
            current = max_rows + 1  # unparsable -> force clamp
        if current > max_rows:
            stmt = stmt.limit(max_rows)

    return stmt.sql(dialect=DIALECT)
