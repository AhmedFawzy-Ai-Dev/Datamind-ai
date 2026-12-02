"""Aggregated /api/v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    auth,
    chat,
    datasets,
    documents,
    evaluations,
    health,
    reports,
    sessions,
    workspaces,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(datasets.router)
api_router.include_router(documents.router)
api_router.include_router(sessions.router)
api_router.include_router(chat.router)
api_router.include_router(reports.router)
api_router.include_router(evaluations.router)
