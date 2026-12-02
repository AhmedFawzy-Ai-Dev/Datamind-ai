from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_app_settings, get_document_service
from app.ingestion.documents import SUPPORTED, DocumentError
from app.models import Document, User
from app.obs import get_logger, log_event, new_correlation_id
from app.schemas.document import DocumentResponse
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services.document_service import DocumentService

router = APIRouter(prefix="/workspaces/{workspace_id}/documents", tags=["documents"])
log = get_logger("api.documents")


@router.post("", response_model=DocumentResponse, status_code=201)
async def upload(
    workspace_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    docs: DocumentService = Depends(get_document_service),
    settings: Settings = Depends(get_app_settings),
) -> DocumentResponse:
    new_correlation_id()
    authorize_workspace(db, user, workspace_id)
    name = file.filename or "document.txt"
    ext = os.path.splitext(name)[1].lstrip(".").lower()
    if ext and ext not in SUPPORTED:
        raise HTTPException(400, f"Unsupported document type: .{ext}")
    data = await file.read()
    try:
        document = docs.ingest(db, workspace_id=workspace_id, data=data, name=name)
    except DocumentError as exc:
        raise HTTPException(400, str(exc)) from exc
    log_event(log, "document_ingested", document_id=document.id, chunks=document.chunk_count)
    return DocumentResponse.model_validate(document)


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    authorize_workspace(db, user, workspace_id)
    rows = db.scalars(
        select(Document)
        .where(Document.workspace_id == workspace_id)
        .order_by(Document.created_at.desc())
    )
    return [DocumentResponse.model_validate(d) for d in rows]
