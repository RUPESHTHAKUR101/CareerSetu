"""Checks the ID token Firebase gives the browser after "Continue with Google". Only the public project id is needed: the
signature is checked against Google's published certificates, so no service account or secret is kept here."""
from __future__ import annotations

import logging

from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from .config import settings
from .errors import AppError

logger = logging.getLogger(__name__)


def _request(url, method="GET", **kw):
    return Request()(url, method=method, timeout=10, **kw)


def verify_google_token(token: str) -> dict:
    """The token's claims, once proven: signed by Google for this project, unexpired, Google sign-in, verified email."""
    project = settings.firebase_project_id
    if not project:
        raise AppError("google_unavailable")
    try:
        claims = id_token.verify_firebase_token(token, _request, audience=project, clock_skew_in_seconds=10)
    except TransportError as exc:
        logger.warning("could not fetch Google's certificates: %s", type(exc).__name__)
        raise AppError("google_unavailable") from exc
    except (GoogleAuthError, ValueError) as exc:
        raise AppError("google_invalid") from exc
    good = (claims.get("iss") == f"https://securetoken.google.com/{project}" and claims.get("sub")
            and (claims.get("firebase") or {}).get("sign_in_provider") == "google.com"
            and claims.get("email") and claims.get("email_verified") is True)
    if not good:
        raise AppError("google_invalid")
    return claims
