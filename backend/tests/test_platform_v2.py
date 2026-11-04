"""Registration with email verification, password reset, the complete profile and AI autofill, the skill-gap engine,
transferable (semantic) skills, personalised recommendations, the six-phase roadmap, language consistency checks, real
job search and the readiness v2 dashboard - end to end through the HTTP API (mock LLM, hash embeddings).
Needs TEST_DATABASE_URL."""
from __future__ import annotations

import os
import uuid

import pytest

from tests.fixtures.make_fixtures import cse_resume_pdf
from tests.test_scenarios import _role_id, _student, _upload, client  # noqa: F401

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


@pytest.fixture
def verify_on(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "require_email_verification", True)
    monkeypatch.setattr(settings, "email_dev_echo", True)


def _register(client, **over):  # noqa: F811
    body = {"email": f"v{uuid.uuid4().hex[:10]}@example.com", "password": "secret123", "confirm_password": "secret123",
            "full_name": "Priyanka Das", "preferred_lang": "en", "consent_ai_processing": True}
    body.update(over)
    return body, client.post("/api/v1/auth/register", json=body)


# ── auth ────────────────────────────────────────────────────────────────────
def test_register_validates_and_prevents_duplicates(client):  # noqa: F811
    _, r = _register(client, confirm_password="different1")
    assert r.status_code == 422 and r.json()["error"]["code"] == "password_mismatch"
    _, r = _register(client, password="onlyletters", confirm_password="onlyletters")
    assert r.json()["error"]["code"] == "weak_password"
    _, r = _register(client, email="not-an-email")
    assert r.status_code == 422
    body, r = _register(client)
    assert r.status_code == 201
    _, r2 = _register(client, email=body["email"].upper())        # citext: same address, other case
    assert r2.status_code == 409 and r2.json()["error"]["message_as"]


def test_email_verification_gates_the_app(client, verify_on):  # noqa: F811
    body, r = _register(client)
    t = r.json()
    h = {"Authorization": f"Bearer {t['access_token']}"}
    assert t["user"]["email_verified"] is False and t["verification"]["sent"]
    code = t["verification"]["dev_code"]
    # unverified: /me works (language switch, verify screen), features do not
    assert client.get("/api/v1/me", headers=h).status_code == 200
    blocked = client.get("/api/v1/profile", headers=h)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "email_unverified"
    wrong = client.post("/api/v1/auth/verify-email", headers=h, json={"code": "000000" if code != "000000" else "111111"})
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "code_invalid"
    # resend is rate limited (one per minute)
    assert client.post("/api/v1/auth/resend-verification", headers=h).json()["error"]["code"] == "code_cooldown"
    ok = client.post("/api/v1/auth/verify-email", headers=h, json={"code": code})
    assert ok.status_code == 200 and ok.json()["email_verified"] is True
    assert client.get("/api/v1/profile", headers=h).status_code == 200
    # the code is single use: the old one no longer verifies anything new, but verifying again is harmless
    assert client.post("/api/v1/auth/verify-email", headers=h, json={"code": code}).status_code == 200


def test_verification_code_attempt_limit(client, verify_on):  # noqa: F811
    _, r = _register(client)
    t = r.json()
    h = {"Authorization": f"Bearer {t['access_token']}"}
    code = t["verification"]["dev_code"]
    bad = "123456" if code != "123456" else "654321"
    for _ in range(5):
        client.post("/api/v1/auth/verify-email", headers=h, json={"code": bad})
    r = client.post("/api/v1/auth/verify-email", headers=h, json={"code": code})
    assert r.status_code == 429 and r.json()["error"]["code"] == "code_attempts"


def test_password_reset_flow_revokes_sessions(client):  # noqa: F811
    body, r = _register(client)
    refresh = r.json()["refresh_token"]
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody-here@example.com"})
    assert unknown.status_code == 200 and "dev_code" not in unknown.json()      # no account enumeration
    f = client.post("/api/v1/auth/forgot-password", json={"email": body["email"]}).json()
    assert f["sent"] and f["dev_code"]
    bad = client.post("/api/v1/auth/reset-password", json={"email": body["email"], "code": f["dev_code"],
                                                           "new_password": "newpass123", "confirm_password": "nope12345"})
    assert bad.json()["error"]["code"] == "password_mismatch"
    ok = client.post("/api/v1/auth/reset-password", json={"email": body["email"], "code": f["dev_code"],
                                                          "new_password": "newpass123", "confirm_password": "newpass123"})
    assert ok.status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": body["email"], "password": "secret123"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": body["email"], "password": "newpass123"}).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401   # old session gone
    again = client.post("/api/v1/auth/reset-password", json={"email": body["email"], "code": f["dev_code"],
                                                             "new_password": "other1234", "confirm_password": "other1234"})
    assert again.status_code == 400                                                                  # single use


def test_logout_revokes_refresh(client):  # noqa: F811
    _, r = _register(client)
    t = r.json()
    client.post("/api/v1/auth/logout", json={"refresh_token": t["refresh_token"]})
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401


# ── profile ─────────────────────────────────────────────────────────────────
def test_complete_profile_persists_and_validates(client):  # noqa: F811
    s = _student(client)
    da = _role_id(client, "Data Analyst")
    body = {"phone": "+91 98765 43210", "location": "Jorhat, Assam", "university": "Jorhat Engineering College",
            "degree": "B.Tech", "branch": "Computer Science", "current_semester": 6, "grad_year": 2027, "cgpa": 8.1,
            "cgpa_scale": 10, "backlogs": 0, "programming_languages": ["Python", "SQL", "python"],
            "frameworks": ["Pandas"], "tools": ["Microsoft Excel"], "domains": ["Data Analytics"],
            "projects": [{"title": "Tea price dashboard", "description": "Power BI dashboard of auction prices",
                          "technologies": ["Power BI", "Excel"]}],
            "internships": [{"organization": "ONGC", "role": "Summer intern", "duration": "6 weeks"}],
            "certifications": [{"name": "NPTEL Python for Data Science", "issuer": "NPTEL", "year": 2025}],
            "hackathons": [{"name": "Smart India Hackathon", "result": "Finalist", "year": 2025}],
            "achievements": ["College quiz winner"], "preferred_roles": ["Data Analyst"], "target_role_ids": [da],
            "industries": ["IT"], "companies": ["Oil India Limited"], "job_type": "both", "work_locations": ["Guwahati"]}
    r = client.put("/api/v1/profile", headers=s["h"], json=body)
    assert r.status_code == 200, r.text
    p = client.get("/api/v1/profile", headers=s["h"]).json()                      # persisted, re-read from DB
    assert p["cgpa"] == 8.1 and p["programming_languages"] == ["Python", "SQL"]     # de-duplicated
    assert p["projects"][0]["title"] == "Tea price dashboard" and p["target_roles"][0]["title_en"] == "Data Analyst"
    assert p["completeness"]["percent"] > 70 and p["completed_at"]
    assert client.get("/api/v1/me", headers=s["h"]).json()["profile"]["location_pref"] == "Guwahati"
    assert client.put("/api/v1/profile", headers=s["h"], json={"cgpa": 11, "cgpa_scale": 10}).status_code == 422
    assert client.put("/api/v1/profile", headers=s["h"], json={"phone": "call me"}).status_code == 422
    assert client.put("/api/v1/profile", headers=s["h"], json={"target_role_ids": [str(uuid.uuid4())]}).status_code == 422


def test_resume_autofill_suggests_never_overwrites_and_flags(client):  # noqa: F811
    s = _student(client)
    client.put("/api/v1/profile", headers=s["h"], json={"degree": "BCA"})          # an existing, different value
    up = _upload(client, s, cse_resume_pdf())
    r = client.post("/api/v1/profile/autofill", headers=s["h"], json={"resume_id": up["id"]})
    assert r.status_code == 200, r.text
    a = r.json()
    by = {f["key"]: f for f in a["fields"]}
    assert by["degree"]["status"] == "conflict" and by["degree"]["current"] == "BCA"
    # every technical suggestion comes from a skill found on the resume with its evidence line
    for key in ("programming_languages", "tools", "frameworks", "technical_skills"):
        for item in (by.get(key) or {}).get("suggested", []):
            assert item["evidence"] and item["proficiency"] in ("unknown", "beginner", "intermediate", "advanced")
    # nothing was written yet
    assert client.get("/api/v1/profile", headers=s["h"]).json()["degree"] == "BCA"
    # projects and other items carry the resume line they came from
    for key in ("projects", "internships", "certifications"):
        for item in (by.get(key) or {}).get("suggested", []):
            assert "uncertain" in item
    other = _student(client)
    assert client.post("/api/v1/profile/autofill", headers=other["h"], json={"resume_id": up["id"]}).status_code == 404


def test_autofill_flags_items_whose_line_does_not_show_them(client):  # noqa: F811
    from app.services.profile import _evidence
    lines = ["Rahul Gogoi", "Projects", "Built a sales dashboard in Power BI"]
    assert _evidence(lines, 3, "sales dashboard") == ("Built a sales dashboard in Power BI", True)
    assert _evidence(lines, 3, "Kubernetes cluster")[1] is False        # not on the cited line -> uncertain
    assert _evidence(lines, None, "anything") == (None, False)           # no line -> uncertain


def test_profile_declared_skills_get_half_credit_not_full(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    da = _role_id(client, "Data Analyst")
    before = client.post("/api/v1/scores", headers=s["h"], json={"role_id": da}).json()
    client.put("/api/v1/profile", headers=s["h"], json={"tools": ["Power BI", "Tableau"]})
    after = client.post("/api/v1/scores", headers=s["h"], json={"role_id": da}).json()
    declared = [m for m in after["matched_skills"] if m.get("how") == "declared"]
    assert declared and after["total"] >= before["total"]
    lv = {x["name_en"]: x["level"] for x in after["skill_levels"]["skills"]}
    assert all(lv[m["name_en"]] == "beginner" for m in declared)        # no evidence -> never above beginner


# ── skill gap and semantic matching ─────────────────────────────────────────
def test_transferable_skills_are_partial_not_possessed(client):  # noqa: F811
    from app.core.db import SessionLocal
    from app.models import SkillTaxonomy
    from app.services.semantic import transferable
    from sqlalchemy import select
    with SessionLocal() as db:
        ids = {n: str(i) for n, i in db.execute(select(SkillTaxonomy.name_en, SkillTaxonomy.id)).all()}
        t = transferable(db, [ids["Tableau"], ids["MySQL"]], [ids["Power BI"], ids["SQL"], ids["Java"]])
    assert t[ids["Power BI"]]["via"] == "Tableau" and t[ids["SQL"]]["via"] == "MySQL"
    assert ids["Java"] not in t


def test_skill_gap_groups_priorities_and_persistence(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    da = _role_id(client, "Data Analyst")
    g = client.get(f"/api/v1/skill-gap/{da}?lang=en", headers=s["h"])
    assert g.status_code == 200, g.text
    g = g.json()
    groups = g["groups"]
    names = [x["name_en"] for k in groups for x in groups[k]]
    assert len(names) == len(set(names))                                  # each role skill in exactly one group
    assert all(x["must_have"] for x in groups["missing"]) and not any(x["must_have"] for x in groups["optional"])
    assert 0 <= g["skill_compatibility"] <= 100 and g["estimate"]["hours_per_week"] == 10
    assert g["priorities"] and g["priorities"][0]["priority"] in ("high", "medium")
    assert g["ai"]["summary"] and g["ai"]["source"] in ("live", "cache", "fallback")
    assert all(x["skill"] in names for x in g["ai"]["strategy"])           # AI may only talk about real gap skills
    # stored: the same analysis comes back until the student's skills change
    again = client.get(f"/api/v1/skill-gap/{da}?lang=en", headers=s["h"]).json()
    assert again["id"] == g["id"]
    client.put("/api/v1/profile", headers=s["h"], json={"tools": ["Power BI"]})
    changed = client.get(f"/api/v1/skill-gap/{da}?lang=en", headers=s["h"]).json()
    assert changed["id"] != g["id"]
    assert any(x["name_en"] == "Power BI" and x["why"] == "declared_only" for x in changed["groups"]["partial"])
    # different students get different gaps (nothing hard-coded)
    s2 = _student(client)
    client.post("/api/v1/profile/from-text", headers=s2["h"], json={"text": "I know Microsoft Excel, SQL and Power BI."})
    g2 = client.get(f"/api/v1/skill-gap/{da}?lang=en", headers=s2["h"]).json()
    assert {x["name_en"] for x in g2["groups"]["missing"]} != {x["name_en"] for x in groups["missing"]}


def test_skill_gap_in_assamese(client):  # noqa: F811
    s = _student(client, lang="as")
    client.post("/api/v1/profile/from-text", headers=s["h"], json={"text": "মই পাইথন আৰু SQL জানো।", "lang": "as"})
    g = client.get(f"/api/v1/skill-gap/{_role_id(client, 'Data Analyst')}", headers=s["h"]).json()
    assert g["lang"] == "as" and any("ঀ" <= ch <= "৿" for ch in g["ai"]["summary"])
    assert "র" not in g["ai"]["summary"]


def test_recommendations_are_justified_and_stored(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    r = client.get("/api/v1/recommendations/roles?lang=en", headers=s["h"]).json()
    assert len(r["roles"]) == 5
    for x in r["roles"]:
        assert x["advice"]["why"] and x["advice"]["learn_next"]
        assert set(x["advice"]["learn_next"]) <= set(x["priorities"])       # learn-next only from computed gaps
        assert x["weeks_to_ready"] is not None and 0 <= x["skill_compatibility"] <= 100
    cached = client.get("/api/v1/recommendations/roles?lang=en&cached=true", headers=s["h"]).json()
    assert cached["id"] == r["id"]


# ── roadmap ─────────────────────────────────────────────────────────────────
def test_six_phase_roadmap_progress_and_adaptation(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    da = _role_id(client, "Data Analyst")
    rm = client.post("/api/v1/roadmaps", headers=s["h"], json={"role_id": da, "lang": "en", "hours_per_week": 10})
    assert rm.status_code == 201, rm.text
    rm = rm.json()
    assert rm["format"] == "phases_v2" and len(rm["plan"]) == 6 and rm["total_weeks"] >= 6
    allowed = set()
    from app.core.db import SessionLocal
    from app.models import SkillTaxonomy
    with SessionLocal() as db:
        for sk in db.query(SkillTaxonomy).all():
            allowed |= {r["url"] for r in sk.resources or []}
    for ph in rm["plan"]:
        assert ph["goals"] and ph["duration_weeks"] >= 1 and all(r["url"] in allowed for r in ph["resources"])
    put = client.put(f"/api/v1/roadmaps/{rm['id']}/progress", headers=s["h"], json={"week": 2, "goal_index": 0})
    assert put.json()["done_goals"] == 1
    assert client.get(f"/api/v1/roadmaps/{rm['id']}/progress", headers=s["h"]).json()["done_goals"] == 1   # persisted
    assert rm["outdated"] is False
    client.put("/api/v1/profile", headers=s["h"], json={"tools": ["Power BI"]})
    assert client.get(f"/api/v1/roadmaps/{rm['id']}", headers=s["h"]).json()["outdated"] is True
    d = client.get("/api/v1/dashboard", headers=s["h"]).json()
    assert d["career_progress"]["done"] == 1 and d["career_progress"]["current_phase"]["n"] == 1


# ── language ────────────────────────────────────────────────────────────────
def test_language_checks_catch_english_in_assamese_and_the_reverse():
    from app.llm.language import language_problem
    assert language_problem("আপোনাৰ Python আৰু SQL ৰ জ্ঞান ভাল। Power BI শিকক।", "as") is None
    assert language_problem("You should learn SQL and Power BI because the role needs them for the work.", "as") == "english"
    assert language_problem("আপোনাৰ জন্য এটা ভাল সুযোগ আছে, এবং আপনি শিখতে পারেন।", "as") == "bengali"
    assert language_problem("Learn SQL next. It is the most asked skill for analysts.", "en") is None
    assert language_problem("Learn SQL next. আপোনাৰ Python ৰ জ্ঞান ভাল আৰু আপুনি Power BI শিকিব পাৰে।", "en") == "assamese"


def test_strict_regeneration_fixes_english_drift(monkeypatch):
    from app.llm import gateway, providers

    class Fake:
        name = "fake"
        calls: list = []

        def complete(self, system, user, **kw):
            self.calls.append(system)
            text = ("You already know Python well, and you should learn SQL next for the analyst role." if len(self.calls) == 1
                    else "আপুনি Python ভালদৰে জানে। Data Analyst পদৰ বাবে এতিয়া SQL শিকক।")
            return providers.Completion(text=text, model="fake")

    fake = Fake()
    monkeypatch.setattr(gateway, "get_provider", lambda: fake)
    out = gateway.generate("score_explain", {"x": uuid.uuid4().hex}, "as", use_cache=False)
    assert out.source == "llm" and not out.drift_flag and "SQL শিকক" in out.output
    assert "too much of it was in English letters" in fake.calls[1]


# ── jobs ────────────────────────────────────────────────────────────────────
def test_jobs_are_real_ranked_searchable_and_explained(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    client.put("/api/v1/profile", headers=s["h"], json={"target_role_ids": [_role_id(client, "Data Analyst")]})
    r = client.get("/api/v1/jobs/recommended?limit=10&sort=best", headers=s["h"]).json()
    assert r["jobs"] and all(not j["is_demo"] and j["source"] in ("freehire", "employer") for j in r["jobs"])
    for j in r["jobs"]:   # every match % is the documented weighted sum of its factors (no arbitrary numbers)
        assert abs(sum(x["score"] * x["weight"] for x in j["factors"]) - j["fit"]) < 0.11
    q = client.get("/api/v1/jobs/recommended?q=Oil%20India&limit=10", headers=s["h"]).json()
    assert q["jobs"] and all("Oil India" in (j["company"] or "") or "Oil India" in j["title"] for j in q["jobs"])
    by_fit = client.get("/api/v1/jobs/recommended?sort=fit&limit=10", headers=s["h"]).json()["jobs"]
    assert [j["fit"] for j in by_fit] == sorted([j["fit"] for j in by_fit], reverse=True)
    page2 = client.get("/api/v1/jobs/recommended?sort=fit&limit=2&offset=2", headers=s["h"]).json()
    assert page2["offset"] == 2 and [j["id"] for j in page2["jobs"]] == [j["id"] for j in by_fit[2:4]]
    none = client.get("/api/v1/jobs/recommended?q=zzzz-no-such-job", headers=s["h"]).json()
    assert none["jobs"] == [] and none["empty_reason"] == "no_match"


def test_transferable_skill_raises_job_fit_but_stays_missing(client):  # noqa: F811
    from app.services.jobs import _fit
    skills = [{"skill_id": "a", "name_en": "Power BI", "must_have": True},
              {"skill_id": "b", "name_en": "SQL", "must_have": True}]
    plain, _, missing = _fit({"b"}, skills)
    with_t, _, missing_t = _fit({"b"}, skills, {"a": {"via": "Tableau", "strength": 0.7}})
    assert plain == 50.0 and with_t == 70.0 and missing == missing_t == ["Power BI"]


def test_discover_uses_profile_queries_and_reports_failures(client, monkeypatch):  # noqa: F811
    from app.services import freehire
    from tests.test_freehire import FakeFreeHire, fake_client, posting
    monkeypatch.setattr(freehire, "_recent", {})
    s = _student(client)
    r = client.post("/api/v1/jobs/discover", headers=s["h"], json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "no_target_role"
    client.put("/api/v1/profile", headers=s["h"], json={"preferred_roles": ["Business Analyst"], "job_type": "internship"})
    fake = FakeFreeHire([posting("pref-1", title="Business Analyst Intern")])
    monkeypatch.setattr(freehire, "Client", lambda: fake_client(fake))
    out = client.post("/api/v1/jobs/discover", headers=s["h"], json={}).json()
    assert out["queries"] == ["Business Analyst"] and out["kind"] == "internship" and out["fetched"] >= 1
    assert all(q.url.params["employment_type"] == "internship" for q in fake.requests)

    class Down(FakeFreeHire):
        def __call__(self, request):
            import httpx
            return httpx.Response(503, json={"error": "down"})
    monkeypatch.setattr(freehire, "_recent", {})
    monkeypatch.setattr(freehire, "Client", lambda: fake_client(Down([])))
    bad = client.post("/api/v1/jobs/discover", headers=s["h"], json={"force": True})
    assert bad.status_code == 503 and bad.json()["error"]["code"] == "jobs_unavailable"


# ── dashboard ───────────────────────────────────────────────────────────────
def test_dashboard_measures_are_separate_and_update(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    da = _role_id(client, "Data Analyst")
    client.put("/api/v1/profile", headers=s["h"], json={"target_role_ids": [da]})
    client.post("/api/v1/scores", headers=s["h"], json={"role_id": da})
    d1 = client.get("/api/v1/dashboard?lang=en", headers=s["h"]).json()
    m = d1["measures"]
    assert set(m) == {"profile_completeness", "skill_compatibility", "resume_quality", "role_fit_score",
                      "placement_readiness"}
    assert d1["readiness"]["parts"]["academics"] is None and d1["readiness"]["coverage"] < 100
    assert d1["technical"]["skills"] and d1["resume"]["scored"] and d1["insights"]
    assert d1["market"]["jobs_considered"] >= 1 and d1["market"]["most_demanded"]
    # profile change -> readiness changes (academics measured now)
    client.put("/api/v1/profile", headers=s["h"], json={"cgpa": 9.0, "cgpa_scale": 10, "backlogs": 0})
    d2 = client.get("/api/v1/dashboard?lang=en", headers=s["h"]).json()
    assert d2["readiness"]["parts"]["academics"] == 80.0
    assert d2["readiness"]["score"] > d1["readiness"]["score"] and d2["readiness"]["coverage"] > d1["readiness"]["coverage"]
    # filling unrelated profile fields (location, phone) moves completeness but not readiness
    client.put("/api/v1/profile", headers=s["h"], json={"location": "Tezpur", "phone": "9876543210"})
    d3 = client.get("/api/v1/dashboard?lang=en", headers=s["h"]).json()
    assert d3["profile"]["percent"] > d2["profile"]["percent"] and d3["readiness"]["score"] == d2["readiness"]["score"]


def test_counsellor_context_has_the_whole_file(client):  # noqa: F811
    s = _student(client)
    _upload(client, s, cse_resume_pdf())
    da = _role_id(client, "Data Analyst")
    client.put("/api/v1/profile", headers=s["h"], json={"target_role_ids": [da], "cgpa": 7.5, "cgpa_scale": 10,
                                                         "projects": [{"title": "Flood map of Assam"}]})
    from app.core.db import SessionLocal
    from app.models import ChatSession, User
    from app.services.guidance import _context
    sid = client.post("/api/v1/chat/sessions", headers=s["h"], json={"lang": "en"}).json()["id"]
    with SessionLocal() as db:
        user = db.get(User, uuid.UUID(s["user"]["id"]))
        ctx = _context(db, user, "en", db.get(ChatSession, uuid.UUID(sid)))
    assert ctx["profile"]["cgpa"] == "7.5/10.0" and ctx["profile"]["projects"][0]["title"] == "Flood map of Assam"
    assert ctx["skill_gap"]["missing_essential"] is not None and ctx["readiness"]["score"] >= 0
    done = client.post(f"/api/v1/chat/sessions/{sid}/messages?stream=false", headers=s["h"],
                       json={"content": "Should I pursue Data Science or Web Development?", "lang": "en"}).json()
    assert done["text"] and "skill_gap" in done["used"]


def test_demo_account_is_verified_private_and_domain_reserved(client, verify_on):  # noqa: F811
    r = client.post("/api/v1/auth/demo", json={"full_name": "Demo student", "preferred_lang": "as"})
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["user"]["email_verified"] is True and t["user"]["email"].endswith("@demo.careersetu.in")
    h = {"Authorization": f"Bearer {t['access_token']}"}
    assert client.get("/api/v1/profile", headers=h).status_code == 200          # usable at once (no inbox to verify)
    other = client.post("/api/v1/auth/demo", json={}).json()
    assert other["user"]["id"] != t["user"]["id"]                              # every visitor gets their own
    _, taken = _register(client, email="someone@demo.careersetu.in")            # sign-up may not claim the demo domain
    assert taken.status_code == 422
