from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.session import MessageResponse, SessionCreate, SessionResponse
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services import session_service

router = APIRouter(prefix="/workspaces/{workspace_id}/sessions", tags=["sessions"])


@router.post("", response_model=SessionResponse, status_code=201)
def create(
    workspace_id: str,
    req: SessionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionResponse:
    authorize_workspace(db, user, workspace_id)
    session = session_service.create_session(
        db, workspace_id=workspace_id, user_id=user.id, title=req.title, dataset_id=req.dataset_id
    )
    return SessionResponse.model_validate(session)


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[SessionResponse]:
    authorize_workspace(db, user, workspace_id)
    return [
        SessionResponse.model_validate(s)
        for s in session_service.list_sessions(db, workspace_id=workspace_id)
    ]


@router.get("/{session_id}/messages", response_model=list[MessageResponse])
def messages(
    workspace_id: str,
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MessageResponse]:
    authorize_workspace(db, user, workspace_id)
    session = session_service.get_scoped(db, workspace_id=workspace_id, session_id=session_id)
    if session is None:
        raise HTTPException(404, "Session not found.")
    return [
        MessageResponse.model_validate(m)
        for m in session_service.list_messages(db, session_id=session_id)
    ]
