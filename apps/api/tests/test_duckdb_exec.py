import duckdb

from app.ingestion.csv_ingest import load_csv
from app.security.sql_guard import validate_sql
from app.tools.sql_tools import execute_select
from tests.conftest import SAMPLE_CSV


def _load(table: str) -> duckdb.DuckDBPyConnection:
    df = load_csv(SAMPLE_CSV.encode())
    con = duckdb.connect()
    con.register("tmp", df)
    con.execute(f'CREATE TABLE "{table}" AS SELECT * FROM tmp')
    con.unregister("tmp")
    return con


def test_register_and_query_roundtrip():
    con = _load("sales")
    sql = validate_sql(
        "SELECT region, SUM(sales) AS total FROM sales GROUP BY region",
        allowed_tables={"sales"},
        max_rows=1000,
    )
    result = execute_select(con, sql, max_rows=1000)
    totals = {row[0]: row[1] for row in result.rows}
    assert totals == {"North": 250, "South": 200, "West": 50}


def test_row_cap_enforced():
    con = _load("sales")
    sql = validate_sql("SELECT * FROM sales", allowed_tables={"sales"}, max_rows=2)
    result = execute_select(con, sql, max_rows=2)
    assert result.row_count == 2
