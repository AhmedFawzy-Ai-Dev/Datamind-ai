"""The evaluation harness must produce real metrics from executed runs."""

from app.evaluation import datasets
from app.evaluation.runner import run_offline


def test_benchmark_has_at_least_50_cases():
    assert datasets.case_count() >= 50


def test_sql_safety_perfect_on_benchmark():
    report = run_offline()["categories"]["sql_safety"]
    assert report["accuracy"] == 1.0, report["failures"]
    assert report["unauthorized_rejection_rate"] == 1.0


def test_numeric_tolerance_perfect():
    report = run_offline()["categories"]["numeric"]
    assert report["accuracy"] == 1.0, report["failures"]


def test_retrieval_metrics_are_strong():
    report = run_offline()["categories"]["retrieval"]
    # mock embedder over a lexically-distinct corpus should retrieve the right doc
    assert report["recall_at_k"] >= 0.8
    assert report["mrr"] >= 0.8


def test_runner_reports_mode_and_count():
    results = run_offline()
    assert results["mode"] == "offline-deterministic"
    assert results["total_cases"] >= 50


def test_evaluation_endpoint_requires_auth_and_returns_metrics(client):
    from tests.conftest import register

    c, _ = client
    assert c.get("/api/v1/evaluations/offline").status_code == 401
    headers = register(c)
    r = c.get("/api/v1/evaluations/offline", headers=headers)
    assert r.status_code == 200
    assert r.json()["categories"]["sql_safety"]["accuracy"] == 1.0
