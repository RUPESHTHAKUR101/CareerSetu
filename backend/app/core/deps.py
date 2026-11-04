"""Request dependencies: current user, role checks, AI consent, language resolution, audit log."""
from __future__ import annotations

import uuid

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditLog, Consent, User
from .db import get_db
from .errors import AppError
from .security import decode_token


def any_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    """The logged-in user, verified or not (for /me, language and email-verification endpoints)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError("unauthorized")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = decode_token(token, "access")
    except jwt.ExpiredSignatureError as exc:
        raise AppError("token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("unauthorized") from exc
    user = db.get(User, uuid.UUID(claims["sub"]))
    if not user or user.deleted_at is not None:
        raise AppError("unauthorized")
    # Logging out or resetting the password ends tokens issued before that moment.
    if user.tokens_valid_from and claims.get("iat", 0) < int(user.tokens_valid_from.timestamp()):
        raise AppError("unauthorized")
    return user


def current_user(user: User = Depends(any_user)) -> User:
    """A logged-in user whose email address is verified (when REQUIRE_EMAIL_VERIFICATION is on)."""
    from .config import settings
    if settings.require_email_verification and user.email_verified_at is None:
        raise AppError("email_unverified")
    return user


def require_role(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise AppError("forbidden")
        return user
    return dep


def latest_consent(db: Session, user_id, purpose: str) -> bool:
    row = db.execute(select(Consent).where(Consent.user_id == user_id, Consent.purpose == purpose)
                     .order_by(Consent.created_at.desc()).limit(1)).scalar_one_or_none()
    return bool(row and row.granted)


def ai_user(user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
    """A user who has granted the 'ai_processing' consent (withdrawal takes effect immediately)."""
    if not latest_consent(db, user.id, "ai_processing"):
        raise AppError("consent_required")
    return user


def resolve_lang(requested: str | None, user: User) -> str:
    """Explicit lang on the request wins; otherwise the user's preferred_lang (spec 11)."""
    if requested in ("as", "en"):
        return requested
    return user.preferred_lang or "en"


def audit(db: Session, actor_id, action: str, target: str | None = None, meta: dict | None = None) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, target=target, meta=meta or {}))
