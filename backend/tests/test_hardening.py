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


def test_another_address_can_still_log_in_during_a_lockout(monkeypatch):
    from app.core import ratelimit  # noqa: PLC0415
    from app.core.config import settings  # noqa: PLC0415
    monkeypatch.setattr(settings, "login_failures_allowed", 3)
    ratelimit.reset()
    for _ in range(3):
        ratelimit.note_login_failure("victim@example.com", "1.1.1.1")
    with pytest.raises(Exception) as e:
        ratelimit.check_login("victim@example.com", "1.1.1.1")
    assert e.value.code == "login_limited"
    ratelimit.check_login("victim@example.com", "2.2.2.2")   # the real owner, somewhere else


def test_one_address_cannot_guess_across_many_accounts(monkeypatch):
    from app.core import ratelimit  # noqa: PLC0415
    from app.core.config import settings  # noqa: PLC0415
    monkeypatch.setattr(settings, "login_failures_allowed", 2)
    ratelimit.reset()
    for i in range(10):
        ratelimit.note_login_failure(f"u{i}@example.com", "3.3.3.3")
    with pytest.raises(Exception):
        ratelimit.check_login("someone.else@example.com", "3.3.3.3")


def test_tokens_stop_working_after_logout(client):  # noqa: F811
    s = _student(client)
    tok = client.post("/api/v1/auth/login", json={"email": s["email"], "password": "password123"}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    assert client.get("/api/v1/me", headers=h).status_code == 200
    import time  # noqa: PLC0415
    time.sleep(1.1)   # tokens carry whole seconds
    assert client.post("/api/v1/auth/logout", json={"refresh_token": tok["refresh_token"]}).status_code == 200
    assert client.get("/api/v1/me", headers=h).status_code == 401
    again = client.post("/api/v1/auth/login", json={"email": s["email"], "password": "password123"}).json()
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {again['access_token']}"}).status_code == 200


def test_reset_password_does_not_reveal_who_has_an_account(client):  # noqa: F811
    s = _student(client)
    body = {"code": "123456", "new_password": "newpassword1", "confirm_password": "newpassword1"}
    known = client.post("/api/v1/auth/reset-password", json={"email": s["email"], **body})
    unknown = client.post("/api/v1/auth/reset-password", json={"email": "nobody.here@example.com", **body})
    assert known.status_code == unknown.status_code == 400
    assert known.json()["error"]["code"] == unknown.json()["error"]["code"] == "code_invalid"


def test_one_student_cannot_change_suggestions_for_everyone(client):  # noqa: F811
    s = _student(client)
    pair = {"roman": "zzqqx", "assamese": "\u09aa\u09f0\u09c0\u0995\u09cd\u09b7\u09be"}
    for _ in range(30):
        assert client.post("/api/v1/transliterate/accept", headers=s["h"], json=pair).status_code == 200
    other = _student(client)
    got = client.post("/api/v1/transliterate", headers=other["h"], json={"text": "zzqqx"}).json()
    assert pair["assamese"] not in got["candidates"]


def test_many_students_can_teach_a_suggestion(client):  # noqa: F811
    pair = {"roman": "yyvvk", "assamese": "\u09aa\u09f0\u09c0\u0995\u09cd\u09b7\u09be"}
    for _ in range(5):
        client.post("/api/v1/transliterate/accept", headers=_student(client)["h"], json=pair)
    got = client.post("/api/v1/transliterate", headers=_student(client)["h"], json={"text": "yyvvk"}).json()
    assert got["candidates"][0] == pair["assamese"]


@pytest.mark.parametrize("pair", [{"roman": "moi", "assamese": "<script>alert(1)</script>"}, {"roman": "moi", "assamese": "plain english"}])
def test_only_assamese_text_is_learned(client, pair):  # noqa: F811
    s = _student(client)
    for _ in range(6):
        client.post("/api/v1/transliterate/accept", headers=s["h"], json=pair)
    from sqlalchemy import select  # noqa: PLC0415

    from app.core.db import SessionLocal  # noqa: PLC0415
    from app.models import TranslitOverride  # noqa: PLC0415
    with SessionLocal() as db:
        assert db.execute(select(TranslitOverride).where(TranslitOverride.assamese == pair["assamese"])).first() is None


def test_oversized_json_is_refused(client):  # noqa: F811
    r = client.post("/api/v1/auth/login", content=b"x" * (2 * 1024 * 1024), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_api_answers_carry_a_content_security_policy(client):  # noqa: F811
    assert "default-src 'none'" in client.get("/api/v1/health").headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/openapi.json").headers


def test_project_links_must_be_safe(client):  # noqa: F811
    s = _student(client)
    bad = client.put("/api/v1/profile", headers=s["h"], json={"projects": [{"title": "X", "link": "javascript:alert(1)"}]})
    assert bad.status_code == 422
    good = client.put("/api/v1/profile", headers=s["h"], json={"projects": [{"title": "X", "link": "github.com/me/x"}]})
    assert good.status_code == 200


def test_old_demo_accounts_are_removed_and_named_ones_kept(client):  # noqa: F811
    from datetime import UTC, datetime, timedelta  # noqa: PLC0415

    from sqlalchemy import select, update  # noqa: PLC0415

    from app.core.db import SessionLocal  # noqa: PLC0415
    from app.models import User  # noqa: PLC0415
    old = client.post("/api/v1/auth/demo", json={"full_name": "Old Demo", "preferred_lang": "en"}).json()["user"]["email"]
    with SessionLocal() as db:
        db.execute(update(User).where(User.email == old).values(created_at=datetime.now(UTC) - timedelta(days=30)))
        db.commit()
    assert client.post("/api/v1/auth/demo", json={"full_name": "New Demo", "preferred_lang": "en"}).status_code == 201
    with SessionLocal() as db:
        assert db.execute(select(User).where(User.email == old)).first() is None
        assert db.execute(select(User).where(User.email == "officer@demo.careersetu.in")).first() is not None


def test_bad_role_filter_and_long_job_lists(client):  # noqa: F811
    s = _student(client)
    assert client.get("/api/v1/jobs/recommended?role_id=not-an-id&reasons=false", headers=s["h"]).status_code == 422
    assert client.get("/api/v1/jobs/recommended?limit=40&reasons=false", headers=s["h"]).status_code == 200


def test_listing_jobs_does_not_use_up_the_ai_limit(client, monkeypatch):  # noqa: F811
    from app.core.config import settings  # noqa: PLC0415
    s = _student(client)
    monkeypatch.setattr(settings, "ai_rate_limit_per_minute", 2)
    codes = {client.get("/api/v1/jobs/recommended?reasons=false", headers=s["h"]).status_code for _ in range(5)}
    assert codes == {200}


@pytest.mark.parametrize("title,meta,senior", [
    ("Director - Business Transformation", {}, True), ("Senior Software Engineer", {}, True), ("Tech Lead", {}, True),
    ("Engineering Manager", {}, True), ("Software Engineer", {"experience_years_min": 8}, True), ("Software Engineer", {"seniority": "senior"}, True),
    ("Junior Software Developer", {"seniority": "junior"}, False), ("Assistant Manager - Sales", {}, False), ("Relationship Manager", {}, False),
    ("Graduate Engineer Trainee", {}, False), ("Data Analyst", {"experience_years_min": 2}, False), ("Lead Generation Executive", {}, False),
    ("Software Engineer Intern", {"seniority": "intern"}, False), ("Management Trainee", {}, False),
])
def test_too_senior(title, meta, senior):
    from app.services.freehire import too_senior  # noqa: PLC0415
    assert too_senior(title, meta) is senior


def test_exam_roles_search_for_real_jobs():
    from types import SimpleNamespace  # noqa: PLC0415

    from app.services.freehire import role_query  # noqa: PLC0415
    assert role_query(SimpleNamespace(config={}, title_en="Oil India Graduate Trainee")) == "graduate engineer trainee"
    assert role_query(SimpleNamespace(config={"freehire_q": "custom"}, title_en="Oil India Graduate Trainee")) == "custom"
    assert role_query(SimpleNamespace(config={}, title_en="Data Analyst")) == "Data Analyst"


def test_uploading_again_uses_the_ai_once_it_is_back(client, monkeypatch):  # noqa: F811
    from app.llm import gateway  # noqa: PLC0415
    from app.parsers.resume_parser import ParsedResume  # noqa: PLC0415,F401
    from tests.test_resume_reading import sidebar_pdf  # noqa: PLC0415
    s = _student(client)
    real = gateway.generate

    def down(task, inputs, lang, **kw):
        out = real(task, inputs, lang, **kw)
        return gateway.GenResult(output=out.output, source="fallback", drift_flag=False, model="x", error="busy")
    monkeypatch.setattr(gateway, "generate", down)
    files = {"file": ("cv.pdf", sidebar_pdf(), "application/pdf")}
    first = client.post("/api/v1/resumes", headers=s["h"], files=files).json()
    assert first["ai_fallback"] is True
    monkeypatch.setattr(gateway, "generate", real)
    again = client.post("/api/v1/resumes", headers=s["h"], files=files).json()
    assert again["duplicate"] is True and again["id"] == first["id"] and again["ai_fallback"] is False


def test_upload_end_to_end_reads_the_sidebar(client):  # noqa: F811
    from tests.test_resume_reading import sidebar_pdf  # noqa: PLC0415
    s = _student(client)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", sidebar_pdf(), "application/pdf")})
    assert r.status_code == 201, r.text
    names = {x["name_en"] for x in r.json()["skills"]}
    assert {"Python", "SQL"} <= names and any("Tableau" in n or "Power BI" in n for n in names)


def _gateway_answering(monkeypatch, answer):
    """The AI 'answers' resume reading with this, or is down when answer is None."""
    from app.llm import gateway  # noqa: PLC0415
    real = gateway.generate

    def fake(task, inputs, lang, **kw):
        if task != "resume_extract":
            return real(task, inputs, lang, **kw)
        if answer is None:
            return gateway.GenResult(output=gateway.fallbacks.FALLBACKS[task](inputs, lang), source="fallback", error="busy")
        return gateway.GenResult(output=answer, source="llm")
    monkeypatch.setattr(gateway, "generate", fake)


RESUME_TEXT = ("Rahul Gogoi | rahul@example.com | +91 9876543210\nEducation\nB.Tech in Computer Science, Dibrugarh University, 2026, CGPA 8.2\nSkills\nPython, SQL\n"
               "Projects\nLibrary API: built in Flask for 300 users\n")


def test_ai_down_the_engine_still_reads_the_upload(client, monkeypatch):  # noqa: F811
    _gateway_answering(monkeypatch, None)
    s = _student(client)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")}).json()
    assert r["read_by"] == ["engine"] and r["ai_fallback"] is True
    assert {"Python", "SQL"} <= {x["name_en"] for x in r["skills"]}
    fill = client.post("/api/v1/profile/autofill", headers=s["h"], json={}).json()
    assert "cgpa" in str(fill) and "8.2" in str(fill)


def test_ai_up_both_read_the_upload(client, monkeypatch):  # noqa: F811
    _gateway_answering(monkeypatch, {"skills": [{"name": "Flask", "line": 8, "level": 3}], "education": [{"degree": "B.Tech", "cgpa": 9.9, "line": 3}],
                                     "projects": [{"title": "Library API", "description": "Flask API", "technologies": ["Flask"], "line": 8}], "target_roles": ["Data Analyst"]})
    s = _student(client)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")}).json()
    assert r["read_by"] == ["engine", "ai"] and r["ai_fallback"] is False
    names = {x["name_en"] for x in r["skills"]}
    assert {"Python", "SQL"} <= names, "skills the engine found stay"
    assert "Flask" in names, "skills only the AI found are added"
    assert r["parsed"]["education"][0]["cgpa"] == 8.2, "the figure printed in the resume wins"


def test_ai_returning_rubbish_cannot_add_a_skill_without_evidence(client, monkeypatch):  # noqa: F811
    _gateway_answering(monkeypatch, {"skills": [{"name": "Kubernetes", "line": 999}, {"name": "Rust", "line": None}]})
    s = _student(client)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")}).json()
    names = {x["name_en"] for x in r["skills"]}
    assert "Kubernetes" not in names and "Rust" not in names and "Python" in names


def _text_pdf(text: str) -> bytes:
    import io  # noqa: PLC0415

    from reportlab.lib.pagesizes import A4  # noqa: PLC0415
    from reportlab.pdfgen import canvas  # noqa: PLC0415
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 800
    for ln in text.splitlines():
        c.drawString(50, y, ln)
        y -= 18
    c.save()
    return b.getvalue()


def test_a_science_degree_is_not_the_general_science_skill(client):  # noqa: F811
    s = _student(client)
    r = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")}).json()
    assert "General Science" not in {x["name_en"] for x in r["skills"]}
    r2 = client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv2.pdf", _text_pdf(RESUME_TEXT + "Subjects: General Science, Reasoning"), "application/pdf")}).json()
    assert "General Science" in {x["name_en"] for x in r2["skills"]}, "named in full, it still counts"
