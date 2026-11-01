"""Passwords and tokens.

KEPT from ResumeDOG `backend/app/security.py:46-71`: argon2id `hash_password` / `verify_password`, and the
"store only sha256(raw)" discipline for one-shot tokens (used here for refresh tokens).
NEW: JWT access + refresh (ResumeDOG used Redis cookie sessions, which the spec replaces).
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from .config import settings

_ph = PasswordHasher()  # argon2id defaults
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:  # noqa: BLE001
        return False


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _encode(claims: dict) -> str:
    return jwt.encode(claims, settings.effective_jwt_secret, algorithm=ALGORITHM)


def create_access_token(user_id: str, role: str) -> str:
    now = datetime.now(UTC)
    return _encode({"sub": user_id, "role": role, "typ": "access", "iat": now,
                    "exp": now + timedelta(minutes=settings.access_token_minutes)})


def create_refresh_token(user_id: str, family: str | None = None) -> tuple[str, str, datetime]:
    """(token, jti, expires_at). The jti's hash is stored server-side so a refresh token can be rotated once."""
    now = datetime.now(UTC)
    jti = secrets.token_urlsafe(24)
    exp = now + timedelta(days=settings.refresh_token_days)
    token = _encode({"sub": user_id, "typ": "refresh", "jti": jti, "fam": family or str(uuid.uuid4()),
                     "iat": now, "exp": exp})
    return token, jti, exp


def decode_token(token: str, expected_type: str) -> dict:
    claims = jwt.decode(token, settings.effective_jwt_secret, algorithms=[ALGORITHM])
    if claims.get("typ") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return claims
