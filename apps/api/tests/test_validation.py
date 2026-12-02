from app.security.validation import (
    extract_numbers,
    grounded_value_set,
    validate_numeric_grounding,
)

COLUMNS = ["region", "total_sales"]
ROWS = [["North", 250], ["South", 200], ["West", 50]]


def test_extract_numbers_handles_commas_and_decimals():
    nums = extract_numbers("Revenue was 1,250.50 and growth 12.5")
    assert 1250.5 in nums
    assert 12.5 in nums


def test_grounded_answer_passes():
    report = validate_numeric_grounding(
        "North leads at 250, then South 200 and West 50.", COLUMNS, ROWS
    )
    assert report.grounded
    assert report.ungrounded == []


def test_fabricated_number_is_flagged():
    report = validate_numeric_grounding("Total sales were 9999.", COLUMNS, ROWS)
    assert not report.grounded
    assert 9999 in report.ungrounded


def test_derived_sum_is_grounded():
    # 500 is the column sum (250+200+50), not a raw cell — must still ground.
    report = validate_numeric_grounding("Combined total is 500.", COLUMNS, ROWS)
    assert report.grounded


def test_small_integers_treated_as_prose():
    report = validate_numeric_grounding("The top 3 regions are listed.", COLUMNS, ROWS)
    assert report.grounded  # '3' is not flagged


def test_grounded_set_includes_row_count():
    assert float(len(ROWS)) in grounded_value_set(COLUMNS, ROWS)
