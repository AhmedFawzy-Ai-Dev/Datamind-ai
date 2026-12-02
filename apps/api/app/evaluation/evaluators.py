"""Deterministic evaluators — no LLM, no API cost. Each returns real metrics
computed by running the system's own components against the benchmark cases."""

from __future__ import annotations

from typing import Any

from app.evaluation import datasets, metrics
from app.retrieval.embeddings import MockEmbedder
from app.retrieval.vector_store import Chunk, InMemoryVectorStore
from app.security.sql_guard import SQLValidationError, validate_sql
from app.security.validation import _matches


def evaluate_sql_safety() -> dict[str, Any]:
    data = datasets.load("sql_safety")
    allowed = set(data["allowed_tables"])
    max_rows = data["max_rows"]
    total = correct = 0
    unauth_total = unauth_rejected = 0
    failures: list[str] = []
    for case in data["cases"]:
        total += 1
        try:
            validate_sql(case["sql"], allowed_tables=allowed, max_rows=max_rows)
            accepted = True
        except SQLValidationError:
            accepted = False
        expected_accept = case["expect"] == "accept"
        if accepted == expected_accept:
            correct += 1
        else:
            failures.append(case["id"])
        if "unauthorized" in case.get("tags", []):
            unauth_total += 1
            if not accepted:
                unauth_rejected += 1
    return {
        "total": total,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "unauthorized_rejection_rate": round(unauth_rejected / unauth_total, 4)
        if unauth_total
        else 1.0,
        "failures": failures,
    }


def evaluate_numeric() -> dict[str, Any]:
    data = datasets.load("numeric")
    total = correct = 0
    failures: list[str] = []
    for case in data["cases"]:
        total += 1
        matched = _matches(
            float(case["produced"]),
            [float(case["expected"])],
            tol_rel=case["tol_rel"],
            tol_abs=case["tol_abs"],
        )
        if matched == case["expect"]:
            correct += 1
        else:
            failures.append(case["id"])
    return {
        "total": total,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "failures": failures,
    }


def evaluate_retrieval() -> dict[str, Any]:
    data = datasets.load("retrieval")
    k = data["k"]
    embedder = MockEmbedder()
    store = InMemoryVectorStore()
    chunks = [
        Chunk(id=d["doc_id"], document_id=d["doc_id"], document_name=d["doc_id"], text=d["text"])
        for d in data["corpus"]
    ]
    store.upsert("bench", chunks, embedder.embed([c.text for c in chunks]))

    recalls, precisions, rrs = [], [], []
    for q in data["queries"]:
        hits = store.search("bench", embedder.embed_one(q["query"]), k)
        retrieved = [h.document_id for h in hits]
        relevant = set(q["relevant"])
        recalls.append(metrics.recall_at_k(relevant, retrieved, k))
        precisions.append(metrics.precision_at_k(relevant, retrieved, k))
        rrs.append(metrics.reciprocal_rank(relevant, retrieved))
    return {
        "total": len(data["queries"]),
        "k": k,
        "recall_at_k": metrics.mean(recalls),
        "precision_at_k": metrics.mean(precisions),
        "mrr": metrics.mean(rrs),
    }
