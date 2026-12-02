"""Report agent e2e (mocked LLM): run an analysis, then generate a report,
export it, and confirm the grounding gate guards the report narrative too."""

from tests.conftest import (
    make_session,
    make_workspace,
    register,
    report_grounded,
    report_hallucinated,
    upload_sample,
    wire_happy_path,
)


def _run_one_analysis(c, provider):
    wire_happy_path(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    sid = make_session(c, headers, ws, ds)
    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "Total sales by region?"},
        headers=headers,
    )
    assert r.json()["status"] == "succeeded"
    return headers, ws, sid


def test_generate_report_with_provenance(client):
    c, provider = client
    headers, ws, sid = _run_one_analysis(c, provider)
    provider.set_handler("report", report_grounded)

    r = c.post(f"/api/v1/workspaces/{ws}/sessions/{sid}/report", headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["run_count"] == 1
    assert body["grounded"] is True
    md = body["body_markdown"]
    assert "# Analytics Report" in md
    assert "## Executive summary" in md
    assert "Observed facts" in md  # capability-labeled section
    assert "250" in md  # grounded figure carried through


def test_export_markdown_and_pdf(client):
    c, provider = client
    headers, ws, sid = _run_one_analysis(c, provider)
    provider.set_handler("report", report_grounded)
    rid = c.post(f"/api/v1/workspaces/{ws}/sessions/{sid}/report", headers=headers).json()["id"]

    md = c.get(f"/api/v1/workspaces/{ws}/reports/{rid}/export?format=md", headers=headers)
    assert md.status_code == 200
    assert md.headers["content-type"].startswith("text/markdown")
    assert md.text.startswith("# Analytics Report")

    pdf = c.get(f"/api/v1/workspaces/{ws}/reports/{rid}/export?format=pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:5] == b"%PDF-"


def test_report_narrative_is_grounded(client):
    c, provider = client
    headers, ws, sid = _run_one_analysis(c, provider)
    provider.set_handler("report", report_hallucinated)  # 9999 not in the analysis

    body = c.post(f"/api/v1/workspaces/{ws}/sessions/{sid}/report", headers=headers).json()
    assert body["grounded"] is False  # LLM narrative rejected
    assert "9999" not in body["body_markdown"]  # fell back to validated findings only
    assert "validated analyses" in body["body_markdown"]


def test_report_requires_an_analysis(client):
    c, provider = client
    wire_happy_path(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    sid = make_session(c, headers, ws, ds)  # no chat run yet
    r = c.post(f"/api/v1/workspaces/{ws}/sessions/{sid}/report", headers=headers)
    assert r.status_code == 409
