"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__, models  # noqa: F401 - registers tables on Base
from app.api.routes import api_router
from app.config import get_settings
from app.db.base import Base, build_engine, make_sessionmaker
from app.obs import configure_logging
from app.retrieval.embeddings import get_embedder
from app.retrieval.vector_store import InMemoryVectorStore
from app.services.dataset_service import DatasetService
from app.services.document_service import DocumentService
from app.services.storage import LocalStorage


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="DataMind AI API",
        version=__version__,
        description="Autonomous multi-agent data analytics backend.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    engine = build_engine(settings.database_url, echo=settings.db_echo)
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    # SQLite (dev/test) has no migration tooling in the loop; Postgres uses Alembic.
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)

    storage = LocalStorage(settings.local_storage_dir)
    app.state.storage = storage
    app.state.dataset_service = DatasetService(storage, max_upload_mb=settings.max_upload_size_mb)

    embedder = get_embedder(settings)
    if settings.qdrant_url:
        from app.retrieval.vector_store import QdrantVectorStore

        store = QdrantVectorStore(settings.qdrant_url, settings.qdrant_api_key, embedder.dim)
    else:
        store = InMemoryVectorStore()
    app.state.document_service = DocumentService(storage, embedder, store, settings)

    app.include_router(api_router)
    return app


app = create_app()
