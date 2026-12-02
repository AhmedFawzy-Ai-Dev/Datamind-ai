"""Shared test fixtures. LLM is mocked; DB is an isolated temp SQLite file."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.schemas.llm import (
    AnalysisChoice,
    AnswerDraft,
    IntentDecision,
    MLChoice,
    NumericClaim,
    SQLGeneration,
)
from app.schemas.report import ReportDraft

SAMPLE_CSV = "region,sales,units\nNorth,100,10\nSouth,200,20\nNorth,150,15\nWest,50,5\n"


# ---- mock LLM handlers (deterministic) ----
def intent(capability: str):
    def handler(**_):
        return IntentDecision(capability=capability, needs_clarification=False, rationale="test")

    return handler


def sql_sales_by_region(*, user: str, **_):
    table = re.search(r"Table:\s*(\S+)", user).group(1)
    return SQLGeneration(
        sql=f"SELECT region, SUM(sales) AS total_sales FROM {table} "
        f"GROUP BY region ORDER BY total_sales DESC",
        explanation="Total sales per region, highest first.",
    )


def analysis_group_sum(**_):
    return AnalysisChoice(method="group_aggregate", group_by="region", metric="sales", agg="sum")


def ml_clustering(**_):
    return MLChoice(task="clustering", features=["sales", "units"], k=2)


def answer_grounded(**_):
    return AnswerDraft(
        answer="North leads with total sales of 250, then South at 200 and West at 50.",
        claims=[
            NumericClaim(label="North", value=250),
            NumericClaim(label="South", value=200),
            NumericClaim(label="West", value=50),
        ],
    )


def answer_no_numbers(**_):
    return AnswerDraft(answer="The data separates into two distinct clusters.", claims=[])


DOC_TEXT = (
    "Our refund policy allows customers to return items within 30 days of purchase. "
    "Standard shipping typically takes 5 business days to arrive."
)


def answer_doc(**_):
    return AnswerDraft(
        answer="Refunds are accepted within 30 days of purchase [1].",
        claims=[NumericClaim(label="refund_days", value=30)],
    )


def wire_rag(provider):
    provider.set_handler("intent", intent("document"))
    provider.set_handler("answer", answer_doc)


def report_grounded(**_):
    return ReportDraft(
        executive_summary="North leads total sales at 250, ahead of South at 200.",
        key_findings=["North is the top region with 250 in sales."],
        recommendations=["Prioritize inventory for the North region."],
        limitations="Based only on the uploaded dataset.",
    )


def report_hallucinated(**_):
    return ReportDraft(
        executive_summary="Overall revenue reached 9999 across the business.",
        key_findings=["A 9999 total was observed."],
    )


def answer_hallucinated(**_):
    return AnswerDraft(
        answer="Total sales across all regions were 9999.",
        claims=[NumericClaim(label="total", value=9999)],
    )


def wire_happy_path(provider):
    provider.set_handler("intent", intent("data_query"))
    provider.set_handler("sql", sql_sales_by_region)
    provider.set_handler("answer", answer_grounded)


def wire_stats(provider):
    provider.set_handler("intent", intent("statistics"))
    provider.set_handler("analysis", analysis_group_sum)
    provider.set_handler("answer", answer_grounded)


def wire_ml(provider):
    provider.set_handler("intent", intent("prediction"))
    provider.set_handler("ml", ml_clustering)
    provider.set_handler("answer", answer_no_numbers)


# ---- app / client fixtures ----
@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long-000")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")

    import app.config as cfg

    cfg._settings = None  # force re-read of env

    from app.deps import get_llm_provider
    from app.main import create_app
    from app.providers.mock import MockProvider

    application = create_app()
    provider = MockProvider(model="mock-model")
    application.dependency_overrides[get_llm_provider] = lambda: provider

    with TestClient(application) as c:
        yield c, provider
    cfg._settings = None


# ---- auth/workspace/session helpers ----
def register(c: TestClient, email="analyst@example.com", password="password123") -> dict[str, str]:
    r = c.post(
        "/api/v1/auth/register", json={"email": email, "password": password, "full_name": "A"}
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}


def make_workspace(c: TestClient, headers: dict[str, str], name="WS") -> str:
    r = c.post("/api/v1/workspaces", json={"name": name}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload_sample(c: TestClient, headers: dict[str, str], workspace_id: str) -> str:
    r = c.post(
        f"/api/v1/workspaces/{workspace_id}/datasets",
        files={"file": ("sales.csv", SAMPLE_CSV, "text/csv")},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload_document(
    c: TestClient,
    headers: dict[str, str],
    workspace_id: str,
    name: str = "policy.txt",
    content: str = DOC_TEXT,
) -> str:
    r = c.post(
        f"/api/v1/workspaces/{workspace_id}/documents",
        files={"file": (name, content, "text/plain")},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_session(c: TestClient, headers: dict[str, str], workspace_id: str, dataset_id: str) -> str:
    r = c.post(
        f"/api/v1/workspaces/{workspace_id}/sessions",
        json={"title": "Analysis", "dataset_id": dataset_id},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]
