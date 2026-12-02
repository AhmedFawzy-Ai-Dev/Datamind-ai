import pytest

from app.security.sql_guard import SQLValidationError, validate_sql

ALLOWED = {"sales"}


def test_select_gets_limit_injected():
    out = validate_sql("SELECT * FROM sales", allowed_tables=ALLOWED, max_rows=100)
    assert "LIMIT 100" in out.upper()


def test_limit_is_clamped_when_too_high():
    out = validate_sql("SELECT * FROM sales LIMIT 999999", allowed_tables=ALLOWED, max_rows=100)
    assert "999999" not in out
    assert "LIMIT 100" in out.upper()


def test_cte_select_is_allowed():
    out = validate_sql(
        "WITH r AS (SELECT region, sales FROM sales) SELECT * FROM r",
        allowed_tables=ALLOWED,
        max_rows=50,
    )
    assert "LIMIT 50" in out.upper()


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE sales",
        "DELETE FROM sales",
        "UPDATE sales SET sales = 0",
        "INSERT INTO sales VALUES (1)",
        "SELECT 1; DELETE FROM sales",  # multiple statements
        "SELECT * FROM other_table",  # unauthorized table
        "SELECT * FROM read_csv('/etc/passwd')",  # file function backstop
        "SELECT * FROM sales; PRAGMA database_list",
    ],
)
def test_dangerous_sql_is_rejected(bad_sql):
    with pytest.raises(SQLValidationError):
        validate_sql(bad_sql, allowed_tables=ALLOWED, max_rows=100)


def test_empty_sql_rejected():
    with pytest.raises(SQLValidationError):
        validate_sql("   ", allowed_tables=ALLOWED, max_rows=100)
