"""End-to-end Phase 2 flow: register -> workspace -> upload -> session -> chat,
with persistence and the deterministic validation gate. LLM fully mocked.
"""

from tests.conftest import (
    answer_hallucinated,
    make_session,
    make_workspace,
    register,
    upload_sample,
    wire_happy_path,
)


def _setup(c, provider):
    wire_happy_path(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    sid = make_session(c, headers, ws, ds)
    return headers, ws, sid


def test_upload_profiles_dataset(client):
    c, provider = client
    wire_happy_path(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    meta = c.get(f"/api/v1/workspaces/{ws}/datasets/{ds}", headers=headers).json()
    assert meta["row_count"] == 4
    assert meta["column_count"] == 3
    assert meta["data_quality_score"] >= 0
    assert meta["preview"]  # non-empty preview


def test_end_to_end_grounded_answer_and_persistence(client):
    c, provider = client
    headers, ws, sid = _setup(c, provider)

    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Total sales by region?"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "succeeded"
    assert body["validation"]["grounded"] is True
    assert "LIMIT" in (body["sql"] or "").upper()
    assert "250" in body["answer"]
    assert {row[0]: row[1] for row in body["rows"]} == {"North": 250, "South": 200, "West": 50}
    assert body["tokens_in"] > 0

    # persisted: user + assistant messages are retrievable
    msgs = c.get(f"/api/v1/workspaces/{ws}/sessions/{sid}/messages", headers=headers).json()
    roles = [m["role"] for m in msgs]
    assert roles == ["user", "assistant"]
    assert msgs[1]["run_id"] == body["run_id"]


def test_fabricated_numbers_are_blocked(client):
    c, provider = client
    headers, ws, sid = _setup(c, provider)
    provider.set_handler("answer", answer_hallucinated)  # always 9999

    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Total sales?"},
        headers=headers,
    )
    body = r.json()
    assert body["validation"]["grounded"] is False
    assert 9999.0 in body["validation"]["ungrounded"]
    assert "9999" not in body["answer"] or "could not ground" in body["answer"].lower()
    assert body["row_count"] == 3


def test_stream_emits_events(client):
    c, provider = client
    headers, ws, sid = _setup(c, provider)
    with c.stream(
        "POST",
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat/stream",
        json={"question": "Total sales by region?"},
        headers=headers,
    ) as resp:
        text = "".join(resp.iter_text())
    assert "event: run_started" in text
    assert "event: node_completed" in text
    assert "event: run_completed" in text


def test_chat_requires_dataset(client):
    c, provider = client
    wire_happy_path(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    # session with no dataset bound
    r = c.post(f"/api/v1/workspaces/{ws}/sessions", json={"title": "x"}, headers=headers)
    sid = r.json()["id"]
    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat", json={"question": "hi"}, headers=headers
    )
    assert r.status_code == 400
