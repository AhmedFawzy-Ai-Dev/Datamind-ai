"""RAG end-to-end (mocked LLM, mock embeddings, in-memory store):
upload document -> ask a document question -> grounded, cited answer."""

from tests.conftest import (
    make_session,
    make_workspace,
    register,
    upload_document,
    upload_sample,
    wire_rag,
)


def test_document_question_returns_cited_grounded_answer(client):
    c, provider = client
    wire_rag(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)  # session still binds a dataset
    upload_document(c, headers, ws)  # knowledge base
    sid = make_session(c, headers, ws, ds)

    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "What is the refund window in days?"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["intent"] == "document"
    assert body["status"] == "succeeded"
    assert body["validation"]["grounded"] is True  # '30' appears in the retrieved chunk
    assert "30" in body["answer"]
    doc_citations = [c for c in body["citations"] if c.get("type") == "document"]
    assert doc_citations and doc_citations[0]["document_name"] == "policy.txt"


def test_document_question_without_documents_fails_gracefully(client):
    c, provider = client
    wire_rag(provider)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    sid = make_session(c, headers, ws, ds)  # no documents uploaded

    r = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "What is the refund policy?"},
        headers=headers,
    )
    body = r.json()
    assert body["status"] == "failed"
    assert "9999" not in body["answer"]  # never fabricates


def test_documents_are_workspace_isolated(client):
    c, provider = client
    wire_rag(provider)
    alice = register(c, email="a_rag@e.com")
    bob = register(c, email="b_rag@e.com")
    ws_a = make_workspace(c, alice)
    upload_document(c, alice, ws_a)
    # Bob cannot list or add to Alice's workspace documents
    assert c.get(f"/api/v1/workspaces/{ws_a}/documents", headers=bob).status_code == 404
