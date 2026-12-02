"""Multi-agent routing e2e (mocked LLM): statistics -> Python agent,
prediction -> ML agent, each behind the deterministic validation gate."""

from tests.conftest import (
    make_session,
    make_workspace,
    register,
    upload_sample,
    wire_ml,
    wire_stats,
)


def _session(c, provider, wire):
    wire(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    sid = make_session(c, headers, ws, ds)
    return headers, ws, sid


def test_statistics_routes_to_python_agent(client):
    c, provider = client
    headers, ws, sid = _session(c, provider, wire_stats)
    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Sum of sales by region?"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["intent"] == "statistics"
    assert body["status"] == "succeeded"
    assert body["validation"]["grounded"] is True
    # group_aggregate produced a chart spec grounded in the results
    assert body["chart_spec"] and body["chart_spec"]["type"] == "bar"
    assert "250" in body["answer"]


def test_prediction_routes_to_ml_agent(client):
    c, provider = client
    headers, ws, sid = _session(c, provider, wire_ml)
    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Cluster the customers."},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["intent"] == "prediction"
    assert body["status"] == "succeeded"
    assert body["metrics"].get("task") == "clustering"
    assert "silhouette" in body["metrics"]


def test_stats_answer_still_blocks_fabrication(client):
    c, provider = client
    from tests.conftest import answer_hallucinated

    headers, ws, sid = _session(c, provider, wire_stats)
    provider.set_handler("answer", answer_hallucinated)  # 9999 not in grouped sums
    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Sum of sales by region?"},
        headers=headers,
    )
    body = r.json()
    assert body["validation"]["grounded"] is False
    assert 9999.0 in body["validation"]["ungrounded"]
