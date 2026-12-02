from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_app_settings
from app.models import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security.authz import get_current_user, get_db
from app.security.jwt_tokens import TokenError, decode_token
from app.services import auth_service
from app.services.auth_service import AuthError

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(
    req: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AuthResponse:
    try:
        user = auth_service.register(
            db, email=req.email, password=req.password, full_name=req.full_name
        )
    except AuthError as exc:
        raise HTTPException(409, str(exc)) from exc
    return AuthResponse(
        user=UserResponse.model_validate(user),
        tokens=TokenResponse(**auth_service.issue_tokens(user, settings)),
    )


@router.post("/login", response_model=AuthResponse)
def login(
    req: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AuthResponse:
    try:
        user = auth_service.authenticate(db, email=req.email, password=req.password)
    except AuthError as exc:
        raise HTTPException(401, str(exc)) from exc
    return AuthResponse(
        user=UserResponse.model_validate(user),
        tokens=TokenResponse(**auth_service.issue_tokens(user, settings)),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    req: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> TokenResponse:
    try:
        payload = decode_token(
            req.refresh_token,
            secret=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
            expected_type="refresh",
        )
    except TokenError as exc:
        raise HTTPException(401, str(exc)) from exc
    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(401, "User not found or inactive.")
    return TokenResponse(**auth_service.issue_tokens(user, settings))


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)
