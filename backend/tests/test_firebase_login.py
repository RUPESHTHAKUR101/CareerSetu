"""Continue with Google. Tokens are really signed and really checked here; only the fetch of Google's certificates is faked."""
from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core import firebase
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models import User

PROJECT = "test-project"
KID = "key-1"


def _keypair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "securetoken")])
    now = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256()))
    return key, cert.public_bytes(serialization.Encoding.PEM).decode()


KEY, CERT = _keypair()
OTHER_KEY, _ = _keypair()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "firebase_project_id", PROJECT)
    monkeypatch.setattr(firebase, "_request", lambda url, method="GET", **kw: SimpleNamespace(status=200, data=json.dumps({KID: CERT}).encode()))
    return TestClient(app)


def _email():
    return f"g{uuid.uuid4().hex[:10]}@gmail.com"


def _token(email=None, key=KEY, drop=(), **over):
    now = int(time.time())
    claims = {"iss": f"https://securetoken.google.com/{PROJECT}", "aud": PROJECT, "sub": uuid.uuid4().hex, "iat": now - 5, "exp": now + 3600,
              "email": email or _email(), "email_verified": True, "name": "Google Student", "firebase": {"sign_in_provider": "google.com"}}
    claims.update(over)
    return jwt.encode({k: v for k, v in claims.items() if k not in drop}, key, "RS256", headers={"kid": KID})


def _post(client, token, **body):
    return client.post("/api/v1/auth/firebase", json={"id_token": token, **body})


def _user(email):
    with SessionLocal() as db:
        return db.execute(select(User).where(User.email == email)).scalar_one_or_none()


def _make_user(email, role="student", verified=True):
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=hash_password("password123"), full_name="Existing Person", role=role, preferred_lang="en",
                    email_verified_at=datetime.now(UTC) if verified else None))
        db.commit()


def test_new_student_with_consent_gets_a_session_and_their_consents(client):
    email = _email()
    r = _post(client, _token(email), consent_ai_processing=True, preferred_lang="as")
    assert r.status_code == 200
    me = r.json()["user"]
    assert me["email"] == email and me["full_name"] == "Google Student" and me["preferred_lang"] == "as" and me["email_verified"]
    assert me["consents"] == {"ai_processing": True, "share_with_placement_cell": False}
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer " + r.json()["access_token"]}).status_code == 200


def test_new_student_without_consent_is_sent_to_sign_up_and_nothing_is_created(client):
    email = _email()
    r = _post(client, _token(email))
    assert r.status_code == 409 and r.json()["error"]["code"] == "google_signup_needed" and _user(email) is None


def test_returning_student_needs_no_consent_again(client):
    email = _email()
    first = _post(client, _token(email), consent_ai_processing=True).json()["user"]
    again = _post(client, _token(email))
    assert again.status_code == 200 and again.json()["user"]["id"] == first["id"]


@pytest.mark.parametrize("change", [
    {"key": OTHER_KEY},                                      # forged signature
    {"aud": "another-project"},                              # token from someone else's Firebase project
    {"iss": "https://accounts.google.com"},                  # wrong issuer
    {"exp": int(time.time()) - 3600, "iat": int(time.time()) - 7200},   # expired
    {"email_verified": False},
    {"drop": ("email",)},
    {"firebase": {"sign_in_provider": "password"}},          # not a Google sign-in
])
def test_bad_tokens_are_refused(client, change):
    r = _post(client, _token(**change), consent_ai_processing=True)
    assert r.status_code == 401 and r.json()["error"]["code"] == "google_invalid"


def test_garbage_is_refused(client):
    assert _post(client, "x" * 40, consent_ai_processing=True).json()["error"]["code"] == "google_invalid"


def test_unsigned_token_is_refused(client):
    now = int(time.time())
    forged = jwt.encode({"iss": f"https://securetoken.google.com/{PROJECT}", "aud": PROJECT, "sub": "x", "iat": now, "exp": now + 60, "email": _email(),
                         "email_verified": True, "firebase": {"sign_in_provider": "google.com"}}, None, algorithm="none")
    assert _post(client, forged, consent_ai_processing=True).status_code == 401


def test_staff_accounts_cannot_use_google(client):
    email = _email()
    _make_user(email, role="placement_officer")
    r = _post(client, _token(email))
    assert r.status_code == 403 and r.json()["error"]["code"] == "google_not_for_staff"
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "password123"}).status_code == 200


def test_a_password_set_before_the_address_was_proven_stops_working(client):
    """Someone signs up first with another person's address and waits. When the real owner arrives, that access must end."""
    email = _email()
    _make_user(email, verified=False)
    squatter = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"}).json()
    r = _post(client, _token(email))
    assert r.status_code == 200 and r.json()["user"]["email"] == email
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "password123"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": squatter["refresh_token"]}).status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer " + r.json()["access_token"]}).status_code == 200


def test_a_proven_account_keeps_its_password(client, monkeypatch):
    monkeypatch.setattr(settings, "require_email_verification", True)
    email = _email()
    _make_user(email, verified=True)
    assert _post(client, _token(email)).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "password123"}).status_code == 200


def test_email_case_does_not_make_a_second_account(client):
    email = _email()
    _make_user(email.replace("g", "G", 1))
    assert _post(client, _token(email)).json()["user"]["email"].lower() == email


def test_deleted_account_stays_deleted(client):
    email = _email()
    _make_user(email)
    with SessionLocal() as db:
        db.execute(select(User).where(User.email == email)).scalar_one().deleted_at = datetime.now(UTC)
        db.commit()
    assert _post(client, _token(email)).status_code == 403


def test_off_without_a_project_id(client, monkeypatch):
    monkeypatch.setattr(settings, "firebase_project_id", "")
    r = _post(client, _token(), consent_ai_processing=True)
    assert r.status_code == 503 and r.json()["error"]["code"] == "google_unavailable"


def test_google_certificates_out_of_reach_is_not_a_bad_token(client, monkeypatch):
    monkeypatch.setattr(firebase, "_request", lambda url, method="GET", **kw: SimpleNamespace(status=503, data=b"{}"))
    r = _post(client, _token(), consent_ai_processing=True)
    assert r.status_code == 503 and r.json()["error"]["code"] == "google_unavailable"
