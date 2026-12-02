"""JWT access/refresh token creation and verification (PyJWT)."""

from __future__ import annotations

from datetime import timedelta

import jwt

from app.db.base import utcnow


class TokenError(ValueError):
    pass


def create_token(
    subject: str, *, secret: str, algorithm: str, ttl: timedelta, token_type: str
) -> str:
    now = utcnow()
    payload = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_token(
    token: str, *, secret: str, algorithm: str, expected_type: str | None = None
) -> dict:
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid token.") from exc
    if expected_type and payload.get("type") != expected_type:
        raise TokenError(f"Expected a {expected_type} token.")
    return payload
