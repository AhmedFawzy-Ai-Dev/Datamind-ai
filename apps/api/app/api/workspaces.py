from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services import workspace_service

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("", response_model=WorkspaceResponse, status_code=201)
def create(
    req: WorkspaceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkspaceResponse:
    ws = workspace_service.create_workspace(db, user=user, name=req.name)
    return WorkspaceResponse.model_validate(ws)


@router.get("", response_model=list[WorkspaceResponse])
def list_mine(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[WorkspaceResponse]:
    return [
        WorkspaceResponse.model_validate(w) for w in workspace_service.list_for_user(db, user=user)
    ]


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_one(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> WorkspaceResponse:
    ws = authorize_workspace(db, user, workspace_id)
    return WorkspaceResponse.model_validate(ws)
