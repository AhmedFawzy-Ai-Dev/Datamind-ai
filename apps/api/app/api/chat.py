from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import (
    get_app_settings,
    get_dataset_service,
    get_document_service,
    get_llm_provider,
)
from app.models import User
from app.obs import get_logger, log_event, new_correlation_id
from app.providers.base import LLMProvider
from app.schemas.chat import ChatRequest, ChatResponse, ValidationInfo
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services import run_service, session_service
from app.services.dataset_service import DatasetService
from app.services.document_service import DocumentService

router = APIRouter(prefix="/workspaces/{workspace_id}/sessions/{session_id}", tags=["chat"])
log = get_logger("api.chat")


def _resolve(db, svc, user, workspace_id, session_id, req):
    authorize_workspace(db, user, workspace_id)
    session = session_service.get_scoped(db, workspace_id=workspace_id, session_id=session_id)
    if session is None:
        raise HTTPException(404, "Session not found.")
    dataset_id = req.dataset_id or session.dataset_id
    if not dataset_id:
        raise HTTPException(400, "No dataset selected for this session.")
    try:
        dataset = svc.resolve_for_query(db, workspace_id=workspace_id, dataset_id=dataset_id)
    except LookupError as exc:
        raise HTTPException(404, "Dataset not found.") from exc
    return session, dataset


def _retriever(db, docs: DocumentService, workspace_id: str):
    """Build a workspace-scoped retriever if any documents exist, else None."""
    if not docs.has_documents(db, workspace_id=workspace_id):
        return None
    docs.ensure_workspace_indexed(db, workspace_id=workspace_id)
    return lambda q: docs.retrieve(workspace_id, q)


@router.post("/chat", response_model=ChatResponse)
def chat(
    workspace_id: str,
    session_id: str,
    req: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    svc: DatasetService = Depends(get_dataset_service),
    docs: DocumentService = Depends(get_document_service),
    provider: LLMProvider = Depends(get_llm_provider),
    settings: Settings = Depends(get_app_settings),
) -> ChatResponse:
    new_correlation_id()
    session, dataset = _resolve(db, svc, user, workspace_id, session_id, req)
    retriever = _retriever(db, docs, workspace_id)

    try:
        final = run_service.run_graph(
            provider,
            svc.connection(),
            schema=dataset.schema_json,
            table_name=dataset.table_name,
            settings=settings,
            question=req.question,
            retriever=retriever,
        )
    except Exception as exc:  # noqa: BLE001 - LLM provider / tool failure -> degrade gracefully
        # A provider outage, rate limit (429), or server error (5xx) must not 500
        # the request; return a clear, retriable message and record a failed run.
        log_event(log, "run_error", error=type(exc).__name__, detail=str(exc)[:200])
        final = {
            "run_id": uuid4().hex,
            "status": "failed",
            "final_answer": (
                "The AI provider is temporarily unavailable (it may be busy or rate-limited). "
                "No answer was generated — please try again in a moment."
            ),
            "capability": None,
            "needs_clarification": False,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "validation": None,
            "citations": [],
            "metrics": {},
            "tokens_in": 0,
            "tokens_out": 0,
            "cost_usd": 0.0,
        }
    run = session_service.persist_turn(
        db, session=session, user_id=user.id, question=req.question, final=final
    )
    validation = final.get("validation")
    log_event(
        log,
        "run_completed",
        run_id=run.id,
        status=run.status,
        grounded=(validation or {}).get("grounded"),
    )

    return ChatResponse(
        run_id=run.id,
        status=final.get("status", "failed"),
        answer=final.get("final_answer", ""),
        intent=final.get("capability"),
        needs_clarification=final.get("needs_clarification", False),
        sql=final.get("sql") or None,
        sql_explanation=final.get("sql_explanation") or None,
        columns=final.get("columns", []),
        rows=final.get("rows", []),
        row_count=final.get("row_count", 0),
        validation=ValidationInfo(**validation) if validation else None,
        citations=final.get("citations", []),
        metrics=final.get("metrics", {}),
        chart_spec=final.get("chart_spec"),
        tokens_in=final.get("tokens_in", 0),
        tokens_out=final.get("tokens_out", 0),
        cost_usd=final.get("cost_usd", 0.0),
    )


@router.post("/chat/stream")
def chat_stream(
    workspace_id: str,
    session_id: str,
    req: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    svc: DatasetService = Depends(get_dataset_service),
    docs: DocumentService = Depends(get_document_service),
    provider: LLMProvider = Depends(get_llm_provider),
    settings: Settings = Depends(get_app_settings),
) -> StreamingResponse:
    new_correlation_id()
    _session, dataset = _resolve(db, svc, user, workspace_id, session_id, req)
    retriever = _retriever(db, docs, workspace_id)
    generator = run_service.stream_graph(
        provider,
        svc.connection(),
        schema=dataset.schema_json,
        table_name=dataset.table_name,
        settings=settings,
        question=req.question,
        retriever=retriever,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
