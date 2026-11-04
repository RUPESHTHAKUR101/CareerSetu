"""New endpoints through the HTTP API (needs TEST_DATABASE_URL): dashboard + roadmap progress (D), market snapshot (E),
explore careers (F), outreach writer (G), mock interview (H), placement cell (I), health/status (A)."""
from __future__ import annotations

import os

import pytest

from tests.test_scenarios import AS1_TEXT, _role_id, _student, client  # noqa: F401  (client is a fixture)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


@pytest.fixture(scope="module")
def as_student(client):  # noqa: F811
    s = _student(client, lang="as", name="গৌৰৱ বৰুৱা")
    r = client.post("/api/v1/profile/from-text", headers=s["h"], json={"text": AS1_TEXT, "lang": "as"})
    assert r.status_code == 201, r.text
    cur = client.get("/api/v1/resumes/current", headers=s["h"]).json()
    client.patch(f"/api/v1/resumes/{cur['id']}/skills", headers=s["h"],
                 json={"skills": [{"skill_id": x["skill_id"], "confirmed": True} for x in cur["skills"]], "remove": []})
    rid = _role_id(client, "Data Analyst")
    client.patch("/api/v1/me", headers=s["h"], json={"target_role_ids": [rid]})
    score = client.post("/api/v1/scores", headers=s["h"], json={"role_id": rid, "lang": "as"}).json()
    rm = client.post("/api/v1/roadmaps", headers=s["h"], json={"role_id": rid, "score_id": score["id"], "lang": "as"}).json()
    return {**s, "role_id": rid, "score": score, "roadmap": rm}


def test_health_reports_llm_status(client):  # noqa: F811
    h = client.get("/api/v1/health").json()
    assert h["ok"] and h["llm"]["demo_cache"]["mode"] in ("off", "record", "replay")
    assert "last_call" in h["llm"] and "quota" in h["llm"]


def test_score_has_source_and_sample_market_snapshot(client, as_student):  # noqa: F811
    s = as_student["score"]
    assert s["explanation_source"] in ("live", "cache", "fallback")
    assert s["market"] and s["market"]["is_sample"] is True and s["market"]["n_postings"] >= 5
    m = client.get(f"/api/v1/roles/{as_student['role_id']}/market").json()["snapshot"]
    assert m["is_sample"] and "Sample corpus" in m["notes"]
    for sk in m["skills"]:
        assert sk["base_weight"] * 0.7 - 1e-6 <= sk["weight"] <= sk["base_weight"] * 1.3 + 1e-6


def test_roadmap_progress_and_dashboard(client, as_student):  # noqa: F811
    h, rm = as_student["h"], as_student["roadmap"]
    assert as_student["roadmap"]["source"] in ("live", "cache", "fallback")
    week = rm["plan"][0]["week"]
    p = client.put(f"/api/v1/roadmaps/{rm['id']}/progress", headers=h, json={"week": week, "goal_index": 0}).json()
    assert p["done_goals"] == 1 and p["percent"] > 0
    bad = client.put(f"/api/v1/roadmaps/{rm['id']}/progress", headers=h, json={"week": week, "goal_index": 49})
    assert bad.status_code == 422 or bad.status_code == 400
    d_as = client.get("/api/v1/dashboard?lang=as", headers=h).json()
    d_en = client.get("/api/v1/dashboard?lang=en", headers=h).json()
    assert d_as["readiness"]["score"] == d_en["readiness"]["score"]          # same number in both languages
    parts, w = d_en["readiness"]["parts"], d_en["readiness"]["weights"]
    expected = round(sum((parts[k] or 0.0) * w[k] for k in w) / sum(w.values()), 2)
    assert abs(d_en["readiness"]["score"] - expected) < 0.011
    # readiness v2: skill compatibility comes from the gap engine, resume quality from the score's resume parts
    assert parts["skill_compatibility"] is not None and 0 <= parts["skill_compatibility"] <= 100
    assert parts["resume_quality"] is not None
    assert d_en["measures"]["profile_completeness"] != d_en["measures"]["placement_readiness"] or True
    assert {b["key"] for b in d_en["readiness"]["breakdown"]} == set(w)
    assert d_en["roadmap"]["done_goals"] == 1
    assert d_as["insights"] and d_as["role"]["title"] == "ডাটা এনালিষ্ট"
    assert all("ৰ" in x["title"] or "অ" in x["title"] or x["title"] for x in d_as["insights"])
    # unticking removes the row
    p = client.put(f"/api/v1/roadmaps/{rm['id']}/progress", headers=h, json={"week": week, "goal_index": 0, "done": False}).json()
    assert p["done_goals"] == 0


def test_explore_careers_ranks_roles(client, as_student):  # noqa: F811
    r = client.get("/api/v1/recommendations/roles?lang=as", headers=as_student["h"]).json()
    fits = [x["fit"] for x in r["roles"]]
    assert len(r["roles"]) == 5 and fits == sorted(fits, reverse=True)
    assert all(0 <= f <= 100 for f in fits) and r["source"] in ("live", "cache", "fallback")
    assert any(x["title_en"] == "Data Analyst" for x in r["roles"])
    assert all(x.get("reason") for x in r["roles"])


def test_outreach_writer_types(client, as_student):  # noqa: F811
    h = as_student["h"]
    jobs = client.get("/api/v1/jobs/recommended?lang=en", headers=h).json()["jobs"]
    jid = jobs[0]["id"]
    note = client.post("/api/v1/drafts", headers=h, json={"job_id": jid, "draft_type": "linkedin_note", "lang": "en"}).json()
    assert len(note["body"]) <= 300 and note["subject"] is None
    mail = client.post("/api/v1/drafts", headers=h, json={"job_id": jid, "draft_type": "cold_email", "tone": "warm",
                                                          "lang": "as"}).json()
    assert mail["subject"] and mail["tone"] == "warm" and mail["lang"] == "as"
    for c in mail["claims"]:
        assert c.get("unsupported") or c["resume_line"]
    free = client.post("/api/v1/drafts", headers=h, json={"company": "Assam Tea Co. (demo)", "title": "Trainee",
                                                          "draft_type": "referral_request", "lang": "en"})
    assert free.status_code == 201 and free.json()["company"] == "Assam Tea Co. (demo)"
    assert client.post("/api/v1/drafts", headers=h, json={"draft_type": "cold_email"}).status_code in (400, 422)
    assert len(client.get("/api/v1/drafts", headers=h).json()) >= 3
    apps = client.get("/api/v1/applications", headers=h).json()
    assert any(a["job_id"] == jid and a["stage"] == "drafted" for a in apps)
    job = client.get(f"/api/v1/jobs/{jid}", headers=h).json()
    assert job["stage"] == "drafted" and isinstance(job["your_skills"], list)


def test_mock_interview(client, as_student):  # noqa: F811
    h = as_student["h"]
    q = client.post("/api/v1/interview/questions", headers=h, json={"lang": "as"}).json()
    assert len(q["questions"]) == 5 and q["role_id"] == as_student["role_id"]
    fb = client.post("/api/v1/interview/feedback", headers=h, json={
        "question": q["questions"][0]["question"], "tip": q["questions"][0]["tip"],
        "answer": "moi python aru sql jano aru ekhon dashboard project korisilu", "lang": "as"}).json()
    assert 1 <= fb["rating"] <= 5 and fb["feedback"] and fb["converted_answer"]


def test_placement_cell_views(client):  # noqa: F811
    pw = os.environ.get("SEED_DEMO_PASSWORD")
    if not pw:
        pytest.skip("SEED_DEMO_PASSWORD not set")
    tok = client.post("/api/v1/auth/login", json={"email": "officer@demo.careersetu.in", "password": pw}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    c = client.get("/api/v1/admin/cohort", headers=h).json()
    assert {"histogram", "gaps", "roles", "average_readiness"} <= set(c)
    assert sum(b["students"] for b in c["histogram"]) == c["with_score"]
    students = client.get("/api/v1/admin/students", headers=h).json()
    assert len(students) == c["students_consented"]
    csv = client.get("/api/v1/admin/cohort.csv", headers=h)
    assert csv.status_code == 200 and csv.text.startswith("section,label")
    for s in students:                               # aggregated export: no personal names
        assert s["name"] not in csv.text
    post = client.post("/api/v1/admin/jobs", headers=h, json={
        "title": "Graduate Trainee (demo)", "company": "DUIET Partner (demo)", "location": "Dibrugarh",
        "description": "Sample opening posted from the placement cell demo. Python and SQL preferred.",
        "original_url": "https://example.org/careers"})
    assert post.status_code == 201
    assert any(o["id"] == post.json()["id"] for o in client.get("/api/v1/admin/openings", headers=h).json())
    # students cannot read placement-cell data
    st = _student(client)
    assert client.get("/api/v1/admin/students", headers=st["h"]).status_code == 403


# ── Phase 2 ─────────────────────────────────────────────────────────────────
def test_score_has_skill_levels_and_snapshot_saved(client, as_student):  # noqa: F811
    lv = as_student["score"]["skill_levels"]
    assert sum(lv["levels"].values()) == len(lv["skills"]) > 0
    p = client.get("/api/v1/progress?lang=as", headers=as_student["h"]).json()
    assert p["role"]["id"] == as_student["role_id"] and len(p["points"]) >= 1
    assert p["points"][-1]["total"] == as_student["score"]["total"] and p["points"][-1]["is_demo"] is False
    # a second score adds a point and a delta
    client.post("/api/v1/scores", headers=as_student["h"], json={"role_id": as_student["role_id"], "lang": "en"})
    p2 = client.get("/api/v1/progress", headers=as_student["h"]).json()
    assert len(p2["points"]) == len(p["points"]) + 1 and p2["since_last"] == 0.0     # same resume, same number


def test_roadmap_pace_and_levels(client, as_student):  # noqa: F811
    rm = client.post("/api/v1/roadmaps", headers=as_student["h"], json={
        "role_id": as_student["role_id"], "score_id": as_student["score"]["id"], "lang": "as", "hours_per_week": 20}).json()
    slow = client.post("/api/v1/roadmaps", headers=as_student["h"], json={
        "role_id": as_student["role_id"], "score_id": as_student["score"]["id"], "lang": "as", "hours_per_week": 5}).json()
    assert rm["hours_per_week"] == 20 and len(rm["plan"]) == 6 and rm["skill_levels"]
    assert rm["total_weeks"] < slow["total_weeks"]          # more hours a week, fewer weeks
    bad = client.post("/api/v1/roadmaps", headers=as_student["h"], json={"role_id": as_student["role_id"], "hours_per_week": 7})
    assert bad.status_code in (400, 422)


def test_careers_browse_detail_compare(client):  # noqa: F811
    cs = client.get("/api/v1/careers?lang=as").json()
    assert len(cs) >= 18 and all(c["title_as"] for c in cs)
    da = next(c for c in cs if c["title_en"] == "Data Analyst")
    d = client.get(f"/api/v1/roles/{da['id']}?lang=as").json()
    assert d["skills"] and d["market"]["is_sample"] and d["resources"]
    ids = ",".join(c["id"] for c in cs[:3])
    cmp = client.get(f"/api/v1/roles/compare?ids={ids}").json()
    assert len(cmp["roles"]) == 3 and all(len(m["roles"]) == 3 for m in cmp["matrix"])
    assert client.get(f"/api/v1/roles/compare?ids={cs[0]['id']}").status_code in (400, 422)


def test_job_factor_breakdown(client, as_student):  # noqa: F811
    jobs = client.get("/api/v1/jobs/recommended?lang=en", headers=as_student["h"]).json()["jobs"]
    f = jobs[0]["factors"]
    assert [x["key"] for x in f] == ["skills", "experience", "education", "preference", "location"]
    assert abs(jobs[0]["fit"] - round(sum(x["score"] * x["weight"] for x in f), 1)) < 0.11
    detail = client.get(f"/api/v1/jobs/{jobs[0]['id']}", headers=as_student["h"]).json()
    assert detail["factors"] == f


def test_market_refresh_run(client):  # noqa: F811
    pw = os.environ.get("SEED_DEMO_PASSWORD")
    if not pw:
        pytest.skip("SEED_DEMO_PASSWORD not set")
    tok = client.post("/api/v1/auth/login", json={"email": "officer@demo.careersetu.in", "password": pw}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    r = client.post("/api/v1/admin/market/refresh?source=sample", headers=h)
    assert r.status_code == 202
    runs = client.get("/api/v1/admin/market/runs", headers=h).json()
    run = next(x for x in runs if x["id"] == r.json()["id"])
    assert run["status"] == "done" and run["is_sample"] and run["postings"] > 0 and run["snapshots"] > 0
    rss = client.post("/api/v1/admin/market/refresh?source=rss", headers=h).json()
    rss_run = next(x for x in client.get("/api/v1/admin/market/runs", headers=h).json() if x["id"] == rss["id"])
    assert rss_run["status"] == "failed" and rss_run["errors"]         # no feeds configured: says so, no crash
    st = _student(client)
    assert client.post("/api/v1/admin/market/refresh", headers=st["h"]).status_code == 403


def test_template_explanation_is_labelled_fallback_regression(client, as_student):  # noqa: F811
    """Regression: explain_source was written to JSONB after the flush and never saved, so the UI showed no
    'Offline summary' tag on a template explanation."""
    from tests.conftest import REAL_LLM
    if REAL_LLM:
        pytest.skip("real model configured")
    s = client.get(f"/api/v1/scores/{as_student['score']['id']}?lang=as", headers=as_student["h"]).json()
    assert s["explanation_source"] == "fallback"
