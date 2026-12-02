"""User registration / authentication / token issuance."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User
from app.security.jwt_tokens import create_token
from app.security.passwords import hash_password, verify_password


class AuthError(ValueError):
    pass


def register(db: Session, *, email: str, password: str, full_name: str = "") -> User:
    email = email.strip().lower()
    exists = db.scalar(select(User).where(func.lower(User.email) == email))
    if exists is not None:
        raise AuthError("An account with this email already exists.")
    user = User(email=email, password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, *, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("Invalid email or password.")
    if not user.is_active:
        raise AuthError("Account is disabled.")
    return user


def issue_tokens(user: User, settings: Settings) -> dict[str, str]:
    access = create_token(
        user.id,
        secret=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        ttl=timedelta(minutes=settings.jwt_access_ttl_minutes),
        token_type="access",
    )
    refresh = create_token(
        user.id,
        secret=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        ttl=timedelta(days=settings.jwt_refresh_ttl_days),
        token_type="refresh",
    )
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}
