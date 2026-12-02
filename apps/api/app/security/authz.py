"""Authentication + workspace authorization dependencies."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_app_settings
from app.models import User, Workspace, WorkspaceMember
from app.security.jwt_tokens import TokenError, decode_token


def get_db(request: Request) -> Session:  # dependency; yields a request-scoped session
    maker = request.app.state.sessionmaker
    db = maker()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_token(
            token,
            secret=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
            expected_type="access",
        )
    except TokenError as exc:
        raise HTTPException(401, str(exc)) from exc

    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(401, "User not found or inactive.")
    return user


def authorize_workspace(db: Session, user: User, workspace_id: str) -> Workspace:
    """Return the workspace iff the user is a member; else 404 (no existence leak)."""
    workspace = db.get(Workspace, workspace_id)
    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    if workspace is None or membership is None:
        raise HTTPException(404, "Workspace not found.")
    return workspace
