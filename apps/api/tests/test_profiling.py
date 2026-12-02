import pandas as pd

from app.ingestion.csv_ingest import IngestionError, load_csv
from app.ingestion.profiling import data_quality_score, profile_dataframe


def test_profile_basic_stats():
    df = pd.DataFrame({"region": ["N", "S", "N", None], "sales": [100, 200, 150, 50]})
    prof = profile_dataframe(df)
    assert prof["row_count"] == 4
    assert prof["column_count"] == 2
    assert prof["columns"]["sales"]["semantic_type"] == "integer"
    assert prof["columns"]["sales"]["min"] == 50
    assert prof["columns"]["sales"]["max"] == 200
    assert prof["columns"]["region"]["null_count"] == 1
    assert 0 <= prof["data_quality_score"] <= 100


def test_quality_score_penalizes_duplicates_and_nulls():
    clean = pd.DataFrame({"a": [1, 2, 3, 4], "b": [1, 2, 3, 4]})
    dirty = pd.DataFrame({"a": [1, 1, None, None], "b": [1, 1, None, None]})
    assert data_quality_score(clean, 0) > data_quality_score(dirty, 2)


def test_duplicate_detection():
    df = pd.DataFrame({"a": [1, 1, 2], "b": [1, 1, 2]})
    prof = profile_dataframe(df)
    assert prof["duplicate_rows"] == 1


def test_load_csv_rejects_empty():
    try:
        load_csv(b"")
        raise AssertionError("expected IngestionError")
    except IngestionError:
        pass
