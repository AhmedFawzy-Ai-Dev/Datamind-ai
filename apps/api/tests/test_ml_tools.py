import numpy as np
import pandas as pd
import pytest

from app.tools import ml_tools as ml
from app.tools.ml_tools import MLError

rng = np.random.default_rng(0)
N = 120
_x1 = rng.normal(size=N)
_x2 = rng.normal(size=N)
REG_DF = pd.DataFrame(
    {"x1": _x1, "x2": _x2, "y": 3 * _x1 - 2 * _x2 + rng.normal(scale=0.1, size=N)}
)
CLS_DF = pd.DataFrame({"x1": _x1, "x2": _x2, "label": (_x1 + _x2 > 0).astype(int)})


def test_regression_reports_baseline_and_model():
    r = ml.regression(REG_DF, "y")
    models = r.metrics["models"]
    assert "baseline_mean" in models and "linear_regression" in models
    # a strong linear signal should beat the mean baseline on MAE
    assert models["linear_regression"]["MAE"] < models["baseline_mean"]["MAE"]


def test_classification_reports_metrics():
    r = ml.classification(CLS_DF, "label")
    models = r.metrics["models"]
    assert "baseline_majority" in models
    assert 0.0 <= models["logistic_regression"]["f1"] <= 1.0


def test_clustering_silhouette_in_range():
    r = ml.clustering(REG_DF[["x1", "x2"]], k=3)
    assert -1.0 <= r.metrics["silhouette"] <= 1.0
    assert sum(r.metrics["cluster_sizes"]) == len(REG_DF)


def test_anomaly_detection_counts():
    r = ml.anomaly_detection(REG_DF[["x1", "x2"]])
    assert 0 <= r.metrics["anomalies"] <= len(REG_DF)


def test_forecast_compares_to_naive():
    ts = pd.DataFrame({"t": range(40), "v": [i * 2.0 + 1 for i in range(40)]})
    r = ml.forecast(ts, "t", "v")
    assert "naive" in r.metrics and "linear_trend" in r.metrics
    # a perfect linear series: trend model should beat naive carry-forward
    assert r.metrics["linear_trend"]["MAE"] < r.metrics["naive"]["MAE"]


def test_regression_needs_enough_rows():
    with pytest.raises(MLError):
        ml.regression(REG_DF.head(5), "y")
