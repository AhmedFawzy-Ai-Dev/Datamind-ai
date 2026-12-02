"""Embedding abstraction.

A deterministic hashing embedder powers tests and offline dev (no API cost); the
Google/OpenAI embedders are lazy-imported for production. The embedder is a seam
so retrieval is identical regardless of provider.
"""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

from app.config import Settings
from app.obs import get_logger

log = get_logger("retrieval.embeddings")
_TOKEN = re.compile(r"[a-z0-9]+")


class Embedder(ABC):
    dim: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class MockEmbedder(Embedder):
    """Hashing bag-of-words → L2-normalized vector. Shared vocabulary raises
    cosine similarity, so retrieval behaves sensibly and deterministically."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dim
            for tok in _TOKEN.findall((text or "").lower()):
                h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "big")
                vec[h % self.dim] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class _LangChainEmbedder(Embedder):
    def __init__(self, model, dim: int) -> None:
        self._model = model
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.embed_documents(texts)


def get_embedder(settings: Settings) -> Embedder:
    provider = settings.embedding_provider.lower()
    if provider == "mock":
        return MockEmbedder()
    try:
        if provider == "google":
            if not settings.google_api_key:
                raise ValueError("GOOGLE_API_KEY not set")
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            model = GoogleGenerativeAIEmbeddings(
                model=settings.embedding_model or "models/gemini-embedding-001",
                google_api_key=settings.google_api_key,
            )
            # Probe the true dimension (model ids drift; dims differ per model).
            dim = len(model.embed_query("dimension probe"))
            return _LangChainEmbedder(model, dim=dim)
        if provider == "openai":
            if not settings.openai_api_key:
                raise ValueError("OPENAI_API_KEY not set")
            from langchain_openai import OpenAIEmbeddings

            model = OpenAIEmbeddings(
                model=settings.embedding_model or "text-embedding-3-small",
                api_key=settings.openai_api_key,
            )
            dim = len(model.embed_query("dimension probe"))
            return _LangChainEmbedder(model, dim=dim)
    except Exception as exc:  # noqa: BLE001
        log.warning("Embedding provider %r unavailable (%s); using mock embedder.", provider, exc)
    return MockEmbedder()
