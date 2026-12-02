import pandas as pd
import pytest

from app.tools import analysis_tools as a
from app.tools.analysis_tools import AnalysisError

DF = pd.DataFrame(
    {
        "region": ["N", "S", "N", "W", "S"],
        "sales": [100, 200, 150, 50, 250],
        "units": [10, 20, 15, 5, 25],
        "grp": ["a", "b", "a", "b", "a"],
    }
)


def test_describe_numbers_are_real():
    r = a.describe(DF, ["sales"])
    assert r.rows[0][0] == "sales"
    assert min(DF["sales"]) in r.numbers
    assert max(DF["sales"]) in r.numbers


def test_group_aggregate_sums():
    r = a.group_aggregate(DF, "region", "sales", "sum")
    totals = {row[0]: row[1] for row in r.rows}
    assert totals == {"N": 250, "S": 450, "W": 50}
    assert 450 in r.numbers


def test_correlation_runs():
    r = a.correlation(DF)
    assert any("sales" in row[0] for row in r.rows)
    assert all(-1.0 <= n <= 1.0 for n in r.numbers)


def test_outliers_reports_bounds():
    r = a.outliers_iqr(DF, "sales")
    assert "lower" in r.metrics and "upper" in r.metrics


def test_t_test_requires_two_groups():
    r = a.t_test(DF, "sales", "grp")
    assert "p_value" in r.metrics
    with pytest.raises(AnalysisError):
        a.t_test(DF, "sales", "region")  # 3 groups


def test_missing_values_counts():
    df = DF.copy()
    df.loc[0, "sales"] = None
    r = a.missing_values(df)
    sales_row = next(row for row in r.rows if row[0] == "sales")
    assert sales_row[1] == 1
