"""What the whole-software audit found: bad input must get a clear refusal, never a 500, and unsafe links must never be
saved. Needs TEST_DATABASE_URL."""
from __future__ import annotations

import os
import uuid

import pytest

from tests.test_scenarios import _student, client  # noqa: F401  (client is a fixture)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


def _officer(client):  # noqa: F811
    pw = os.environ.get("SEED_DEMO_PASSWORD")
    if not pw:
        pytest.skip("SEED_DEMO_PASSWORD not set")
    tok = client.post("/api/v1/auth/login", json={"email": "officer@demo.careersetu.in", "password": pw}).json()
    return {"Authorization": f"Bearer {tok['access_token']}"}


def _job(link="https://example.org/careers"):
    return {"title": "Graduate Trainee", "company": "Audit Partner", "description": "A sample opening to test the link check.",
            "original_url": link}


@pytest.mark.parametrize("patch", [{"institution_id": "not-a-uuid"}, {"target_role_ids": ["not-a-uuid"]}])
def test_bad_ids_on_profile_are_refused(client, patch):  # noqa: F811
    s = _student(client)
    r = client.patch("/api/v1/me", headers=s["h"], json=patch)
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_bad_institution_at_signup_is_refused(client):  # noqa: F811
    r = client.post("/api/v1/auth/register", json={
        "email": f"t{uuid.uuid4().hex[:10]}@example.com", "password": "password123", "full_name": "Test",
        "preferred_lang": "en", "institution_id": "not-a-uuid", "consent_ai_processing": True})
    assert r.status_code == 422


def test_blank_name_is_refused(client):  # noqa: F811
    r = client.post("/api/v1/auth/register", json={
        "email": f"t{uuid.uuid4().hex[:10]}@example.com", "password": "password123", "full_name": "   ",
        "preferred_lang": "en", "consent_ai_processing": True})
    assert r.status_code == 422


@pytest.mark.parametrize("link", ["javascript:alert(1)//x", "data:text/html,hello", "vbscript:msgbox(1)", "not a link at all", "https://"])
def test_unsafe_job_links_are_refused(client, link):  # noqa: F811
    r = client.post("/api/v1/admin/jobs", headers=_officer(client), json=_job(link))
    assert r.status_code == 422, r.text


def test_real_job_link_works_and_bad_deadline_is_refused(client):  # noqa: F811
    h = _officer(client)
    post = client.post("/api/v1/admin/jobs", headers=h, json=_job())
    assert post.status_code == 201, post.text
    s = _student(client)
    bad = client.post("/api/v1/applications", headers=s["h"], json={"job_id": post.json()["id"], "deadline": "next tuesday"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "validation_error"
    good = client.post("/api/v1/applications", headers=s["h"], json={"job_id": post.json()["id"], "deadline": "2027-01-31"})
    assert good.status_code == 201, good.text
    out = client.get("/api/v1/me/export", headers=s["h"]).json()
    assert [a["deadline"] for a in out["applications"]] == ["2027-01-31"]
    assert out["consents"] and {"purpose", "granted", "policy_version"} <= set(out["consents"][0])


def test_login_stops_after_too_many_wrong_passwords(client, monkeypatch):  # noqa: F811
    from app.core.config import settings  # noqa: PLC0415
    monkeypatch.setattr(settings, "login_failures_allowed", 3)
    s = _student(client)
    wrong = {"email": s["email"], "password": "wrong-password"}
    assert [client.post("/api/v1/auth/login", json=wrong).status_code for _ in range(3)] == [401, 401, 401]
    blocked = client.post("/api/v1/auth/login", json={"email": s["email"], "password": "password123"})
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "login_limited"
    # someone else's account is not affected
    other = _student(client)
    assert client.post("/api/v1/auth/login", json={"email": other["email"], "password": "password123"}).status_code == 200


def test_normal_logins_are_never_limited(client, monkeypatch):  # noqa: F811
    from app.core.config import settings  # noqa: PLC0415
    monkeypatch.setattr(settings, "login_failures_allowed", 2)
    s = _student(client)
    good = {"email": s["email"], "password": "password123"}
    assert {client.post("/api/v1/auth/login", json=good).status_code for _ in range(5)} == {200}


def test_signups_from_one_address_are_limited(client, monkeypatch):  # noqa: F811
    from app.core import ratelimit  # noqa: PLC0415
    from app.core.config import settings  # noqa: PLC0415
    monkeypatch.setattr(settings, "register_rate_limit_per_minute", 2)
    ratelimit.reset()
    codes = [client.post("/api/v1/auth/register", json={
        "email": f"t{uuid.uuid4().hex[:10]}@example.com", "password": "password123", "full_name": "Test",
        "preferred_lang": "en", "consent_ai_processing": True}).status_code for _ in range(3)]
    assert codes == [201, 201, 429]


def test_security_headers_on_every_answer(client):  # noqa: F811
    for r in (client.get("/api/v1/health"), client.get("/api/v1/me")):
        assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"


def test_top_fixes_do_not_repeat_the_projects_advice(monkeypatch):
    from app.scoring.engine import ScoringEngine  # noqa: PLC0415
    engine = ScoringEngine()
    monkeypatch.setattr(engine, "_candidates", lambda *_: [
        {"code": "complete_projects"}, {"code": "add_signal", "signal": "projects", "label_en": "Projects", "label_as": "Projects"},
        {"code": "complete_links"}, {"code": "complete_summary"}])
    monkeypatch.setattr(engine, "_apply", lambda r, *_: r)
    monkeypatch.setattr(engine, "total_only", lambda *_: 60.0)
    titles = [f["title_en"] for f in engine._top_fixes(None, None, {}, 50.0)]
    assert len(titles) == 3 and sum("projects" in t.lower() for t in titles) == 1
