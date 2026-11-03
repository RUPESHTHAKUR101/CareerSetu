"""Failure paths: wrong password, token refresh, bad uploads, empty resume, LLM quota errors (needs TEST_DATABASE_URL)."""
from __future__ import annotations

import os

import pytest

from tests.test_scenarios import _student, client  # noqa: F401  (client is a fixture)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


def _bilingual_error(r, code: str | None = None):
    e = r.json()["error"]
    assert e["message_en"] and e["message_as"] and "র" not in e["message_as"]
    if code:
        assert e["code"] == code
    return e


def test_wrong_password_is_rejected_in_both_languages(client):  # noqa: F811
    s = _student(client)
    r = client.post("/api/v1/auth/login", json={"email": s["email"], "password": "not-the-password"})
    assert r.status_code == 401
    _bilingual_error(r, "invalid_credentials")


def test_refresh_token_issues_new_access_and_rotates(client):  # noqa: F811
    s = _student(client)
    tok = client.post("/api/v1/auth/login", json={"email": s["email"], "password": "password123"}).json()
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    assert r.status_code == 200 and r.json()["access_token"]
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200
    # the old refresh token was rotated out: reusing it is refused
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]}).status_code == 401


def test_bad_access_token_is_401(client):  # noqa: F811
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_oversize_wrong_type_and_corrupt_uploads(client):  # noqa: F811
    s = _student(client)
    from app.core.config import settings
    big = b"%PDF-1.4\n" + b"0" * (settings.max_upload_mb * 1024 * 1024 + 10)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("big.pdf", big, "application/pdf")})
    assert r.status_code == 413 or r.status_code == 400
    _bilingual_error(r, "file_too_large")
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.txt", b"hello", "text/plain")})
    _bilingual_error(r, "unsupported_type")
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("broken.pdf", b"%PDF-1.4 this is not a pdf", "application/pdf")})
    assert r.status_code in (400, 422)
    _bilingual_error(r)


def test_empty_resume_is_explained_not_crashed(client):  # noqa: F811
    from io import BytesIO

    from docx import Document
    s = _student(client)
    buf = BytesIO()
    Document().save(buf)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("empty.docx", buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r.status_code in (400, 422)
    _bilingual_error(r)


def test_llm_quota_error_falls_back_and_says_so(client, monkeypatch):  # noqa: F811
    """A provider that is over quota: the request still succeeds, and the answer is labelled as a fallback."""
    from app.llm import gateway
    from app.llm.providers import ProviderError

    class OverQuota:
        name = "gemini"

        def complete(self, *a, **k):
            raise ProviderError("gemini: 429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel")

        def stream(self, *a, **k):
            raise ProviderError("gemini stream: 429 RESOURCE_EXHAUSTED")
            yield  # pragma: no cover

    monkeypatch.setattr(gateway, "get_provider", lambda: OverQuota())
    gateway._MEM_CACHE.clear()
    monkeypatch.setattr(gateway, "_db_cache_get", lambda k: None)
    s = _student(client, lang="as")
    assert client.post("/api/v1/profile/from-text", headers=s["h"],
                       json={"text": "মই পাইথন আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।", "lang": "as"}).status_code == 201
    rid = next(r["id"] for r in client.get("/api/v1/roles").json() if r["title_en"] == "Data Analyst")
    sc = client.post("/api/v1/scores", headers=s["h"], json={"role_id": rid, "lang": "as"})
    assert sc.status_code == 201 and sc.json()["explanation_source"] == "fallback"
    sess = client.post("/api/v1/chat/sessions", headers=s["h"], json={"lang": "as"}).json()
    done = client.post(f"/api/v1/chat/sessions/{sess['id']}/messages?stream=false", headers=s["h"],
                       json={"content": "মই কি শিকিম?", "lang": "as"}).json()
    assert done["source"] == "fallback" and done["text"]
