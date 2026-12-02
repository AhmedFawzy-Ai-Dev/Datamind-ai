"""Document ingestion + retrieval (RAG).

Metadata in the relational DB, raw bytes in storage, chunk vectors in the vector
store (lazy re-indexed from storage per process). Retrieval is workspace-scoped.
"""

from __future__ import annotations

import os
import threading

from sqlalchemy.orm import Session

from app.config import Settings
from app.db.base import gen_id
from app.ingestion.documents import extract_text
from app.models import Document
from app.retrieval.chunking import chunk_text
from app.retrieval.embeddings import Embedder
from app.retrieval.vector_store import Chunk, Citation, VectorStore
from app.services.storage import Storage


class DocumentService:
    def __init__(
        self, storage: Storage, embedder: Embedder, store: VectorStore, settings: Settings
    ) -> None:
        self._storage = storage
        self._embedder = embedder
        self._store = store
        self._s = settings
        self._lock = threading.Lock()

    def ingest(self, db: Session, *, workspace_id: str, data: bytes, name: str) -> Document:
        ext = (os.path.splitext(name)[1].lstrip(".").lower()) or "txt"
        text = extract_text(data, filename=name, ext=ext, max_size_mb=self._s.max_upload_size_mb)
        doc_id = gen_id()
        key = f"{workspace_id}/docs/{doc_id}.{ext}"
        self._storage.save(key, data)
        n_chunks = self._index(workspace_id, doc_id, name, text)

        document = Document(
            id=doc_id,
            workspace_id=workspace_id,
            name=name,
            format=ext,
            storage_uri=key,
            status="ready",
            chunk_count=n_chunks,
            version=1,
        )
        db.add(document)
        db.commit()
        db.refresh(document)
        return document

    def ensure_workspace_indexed(self, db: Session, *, workspace_id: str) -> None:
        from sqlalchemy import select

        docs = db.scalars(select(Document).where(Document.workspace_id == workspace_id)).all()
        for doc in docs:
            if self._store.has_document(workspace_id, doc.id):
                continue
            try:
                data = self._storage.read(doc.storage_uri)
                text = extract_text(data, filename=doc.name, ext=doc.format)
                self._index(workspace_id, doc.id, doc.name, text)
            except Exception:  # noqa: BLE001 - a bad file shouldn't break retrieval
                continue

    def retrieve(self, workspace_id: str, query: str, *, k: int | None = None) -> list[Citation]:
        vec = self._embedder.embed_one(query)
        return self._store.search(workspace_id, vec, k or self._s.rag_top_k)

    def has_documents(self, db: Session, *, workspace_id: str) -> bool:
        from sqlalchemy import select

        return (
            db.scalar(select(Document.id).where(Document.workspace_id == workspace_id)) is not None
        )

    def _index(self, workspace_id: str, doc_id: str, name: str, text: str) -> int:
        pieces = chunk_text(text, size=self._s.chunk_size, overlap=self._s.chunk_overlap)
        if not pieces:
            return 0
        chunks = [
            Chunk(id=f"{doc_id}:{i}", document_id=doc_id, document_name=name, text=piece)
            for i, piece in enumerate(pieces)
        ]
        vectors = self._embedder.embed([c.text for c in chunks])
        with self._lock:
            self._store.upsert(workspace_id, chunks, vectors)
        return len(chunks)
