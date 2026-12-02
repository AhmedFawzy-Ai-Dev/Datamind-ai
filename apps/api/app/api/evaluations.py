"""Evaluation endpoint — runs the deterministic benchmark suite on demand and
returns real metrics (no LLM, no API cost). Powers the evaluation dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.evaluation.runner import run_offline
from app.models import User
from app.security.authz import get_current_user

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


@router.get("/offline")
def offline(_user: User = Depends(get_current_user)) -> dict:
    return run_offline()
