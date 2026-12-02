"""FastAPI dependency providers (overridable in tests)."""

from __future__ import annotations

from fastapi import Request

from app.config import Settings, get_settings
from app.providers.base import LLMProvider
from app.providers.factory import get_provider
from app.services.dataset_service import DatasetService


def get_dataset_service(request: Request) -> DatasetService:
    return request.app.state.dataset_service


def get_document_service(request: Request):
    return request.app.state.document_service


def get_llm_provider() -> LLMProvider:
    # Default to settings-configured provider; tests override this dependency.
    return get_provider(get_settings())


def get_app_settings() -> Settings:
    return get_settings()
