"""Vector store abstraction with hard workspace isolation.

InMemoryVectorStore (numpy cosine) powers tests/dev; QdrantVectorStore is the
production backend. Every operation is scoped to a workspace — vectors from one
workspace are never visible to another.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

# Fixed namespace for deriving deterministic Qdrant point UUIDs from chunk ids.
_POINT_NAMESPACE = uuid.UUID("6f4d6c3a-1b2c-4d5e-8f90-a1b2c3d4e5f6")


@dataclass
class Chunk:
    id: str
    document_id: str
    document_name: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Citation:
    document_id: str
    document_name: str
    chunk_id: str
    text: str
    score: float


class VectorStore(Protocol):
    def upsert(
        self, workspace_id: str, chunks: list[Chunk], vectors: list[list[float]]
    ) -> None: ...
    def search(self, workspace_id: str, query: list[float], k: int) -> list[Citation]: ...
    def delete_document(self, workspace_id: str, document_id: str) -> None: ...
    def has_document(self, workspace_id: str, document_id: str) -> bool: ...


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._data: dict[str, list[tuple[Chunk, np.ndarray]]] = {}
        self._lock = threading.Lock()

    def upsert(self, workspace_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        with self._lock:
            bucket = self._data.setdefault(workspace_id, [])
            for chunk, vec in zip(chunks, vectors, strict=True):
                bucket.append((chunk, np.asarray(vec, dtype="float64")))

    def search(self, workspace_id: str, query: list[float], k: int) -> list[Citation]:
        bucket = self._data.get(workspace_id, [])
        if not bucket:
            return []
        q = np.asarray(query, dtype="float64")
        qn = np.linalg.norm(q) or 1.0
        scored: list[tuple[float, Chunk]] = []
        for chunk, vec in bucket:
            denom = (np.linalg.norm(vec) or 1.0) * qn
            scored.append((float(np.dot(vec, q) / denom), chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            Citation(c.document_id, c.document_name, c.id, c.text, round(score, 4))
            for score, c in scored[:k]
        ]

    def delete_document(self, workspace_id: str, document_id: str) -> None:
        with self._lock:
            bucket = self._data.get(workspace_id)
            if bucket:
                self._data[workspace_id] = [
                    (c, v) for (c, v) in bucket if c.document_id != document_id
                ]

    def has_document(self, workspace_id: str, document_id: str) -> bool:
        return any(c.document_id == document_id for c, _ in self._data.get(workspace_id, []))


class QdrantVectorStore:  # pragma: no cover - exercised in prod, not in CI
    """Production backend. One collection per workspace; payload carries chunk
    text + document metadata. Lazy client import keeps dev/CI dependency-free."""

    def __init__(self, url: str, api_key: str, dim: int) -> None:
        from qdrant_client import QdrantClient

        self._client = QdrantClient(url=url, api_key=api_key or None)
        self._dim = dim

    def _collection(self, workspace_id: str) -> str:
        return f"ws_{workspace_id}"

    def _ensure(self, workspace_id: str) -> None:
        from qdrant_client.models import Distance, VectorParams

        name = self._collection(workspace_id)
        if not self._client.collection_exists(name):
            self._client.create_collection(
                name, vectors_config=VectorParams(size=self._dim, distance=Distance.COSINE)
            )

    def upsert(self, workspace_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        from qdrant_client.models import PointStruct

        self._ensure(workspace_id)
        # Qdrant point IDs must be an unsigned int or UUID; derive a deterministic
        # UUID from our "docid:index" chunk id and keep the original in the payload.
        points = [
            PointStruct(
                id=str(uuid.uuid5(_POINT_NAMESPACE, chunk.id)),
                vector=vec,
                payload={
                    "chunk_id": chunk.id,
                    "document_id": chunk.document_id,
                    "document_name": chunk.document_name,
                    "text": chunk.text,
                    **chunk.metadata,
                },
            )
            for chunk, vec in zip(chunks, vectors, strict=True)
        ]
        self._client.upsert(self._collection(workspace_id), points=points)

    def search(self, workspace_id: str, query: list[float], k: int) -> list[Citation]:
        name = self._collection(workspace_id)
        if not self._client.collection_exists(name):
            return []
        hits = self._client.query_points(name, query=query, limit=k).points
        return [
            Citation(
                h.payload["document_id"],
                h.payload["document_name"],
                h.payload.get("chunk_id", str(h.id)),
                h.payload["text"],
                round(float(h.score), 4),
            )
            for h in hits
        ]

    def delete_document(self, workspace_id: str, document_id: str) -> None:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        name = self._collection(workspace_id)
        if self._client.collection_exists(name):
            self._client.delete(
                name,
                points_selector=Filter(
                    must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
                ),
            )

    def has_document(self, workspace_id: str, document_id: str) -> bool:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        name = self._collection(workspace_id)
        if not self._client.collection_exists(name):
            return False
        res = self._client.count(
            name,
            count_filter=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
            ),
        )
        return res.count > 0
