from app.tools.viz_tools import build_chart_spec, validate_chart_spec

COLUMNS = ["region", "total"]
ROWS = [["North", 250], ["South", 200], ["West", 50]]


def test_build_spec_from_tabular():
    spec = build_chart_spec(COLUMNS, ROWS)
    assert spec is not None
    assert spec.type == "bar"
    assert spec.categories == ["North", "South", "West"]
    assert spec.series[0].values == [250, 200, 50]


def test_spec_values_must_be_grounded():
    spec = build_chart_spec(COLUMNS, ROWS)
    assert spec is not None
    ok, bad = validate_chart_spec(spec, grounded=[250, 200, 50, 3])
    assert ok and bad == []

    ok2, bad2 = validate_chart_spec(spec, grounded=[1, 2, 3])  # none match
    assert not ok2 and 250 in bad2


def test_no_chart_when_no_numeric_column():
    assert build_chart_spec(["a", "b"], [["x", "y"]]) is None
