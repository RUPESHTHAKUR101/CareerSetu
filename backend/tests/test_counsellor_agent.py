"""The counsellor agent and the language contract. Needs TEST_DATABASE_URL; the AI is the mock or a scripted fake."""
from __future__ import annotations

import json
import os

import pytest

from app.llm import gateway
from app.llm.language import MIN_ASSAMESE_SHARE, allow_latin, assamese_share, language_problem, output_lang
from app.services.agent import navigate_target, plan_for
from tests.test_hardening import RESUME_TEXT, _text_pdf
from tests.test_scenarios import _student, client  # noqa: F401  (client is a fixture)

needs_db = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")

# Thirty Assamese questions across every feature. The contract must hold for each.
ASSAMESE_PROMPTS = [
    "মোৰ ৰিজিউম বিশ্লেষণ কৰক", "মোৰ বাবে কোনটো কেৰিয়াৰ ভাল হ'ব?", "মোৰ স্ক'ৰ কিমান?", "মোৰ দক্ষতাৰ অভাৱ কি কি?", "মোৰ বাবে চাকৰি বিচাৰি দিয়ক",
    "ডেটা এনালিষ্ট হ'বলৈ কি শিকিব লাগিব?", "মোৰ পথ-নক্সা বনাই দিয়ক", "মোৰ প্ৰস্তুতি কেনে?", "এটা আবেদন পত্ৰ লিখি দিয়ক", "চাকৰিৰ বজাৰত কোনটো দক্ষতাৰ চাহিদা বেছি?",
    "Python শিকিবলৈ কিমান সময় লাগিব?", "SQL আৰু Excel ৰ ভিতৰত কোনটো আগতে শিকিম?", "মই APSC পৰীক্ষা দিব বিচাৰো", "বেংকৰ চাকৰিৰ বাবে কেনেকৈ প্ৰস্তুত হ'ম?", "মোৰ প্ৰকল্পবোৰ ভাল নে?",
    "ইণ্টাৰ্ণশ্বিপ নোহোৱাকৈ চাকৰি পাম নে?", "মোৰ CGPA কম, কি কৰিম?", "গুৱাহাটীত কেনে চাকৰি আছে?", "মই সপ্তাহত আঠ ঘণ্টা পঢ়িব পাৰিম", "মোৰ ৰিজিউমত কি সলনি কৰিম?",
    "চাহ বাগিচাৰ ব্যৱস্থাপক হ'বলৈ কি লাগে?", "শিক্ষক হ'বলৈ মোৰ কি যোগ্যতা লাগিব?", "মই কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ", "সাক্ষাৎকাৰৰ বাবে কেনেকৈ প্ৰস্তুত হ'ম?", "মোৰ প্ৰ'ফাইল পূৰণ কৰি দিয়ক",
    "ৱেব ডেভেলপাৰৰ বাবে কি শিকিম?", "মোৰ দুৰ্বল দিশবোৰ কি?", "এই সপ্তাহত মই কি কৰিম?", "মোৰ ডেশ্বব'ৰ্ড বুজাই দিয়ক", "অসমত আইটি চাকৰি পোৱা যায় নে?",
]


def test_there_are_at_least_thirty_prompts():
    assert len(ASSAMESE_PROMPTS) >= 30


@pytest.mark.parametrize("prompt", ASSAMESE_PROMPTS)
def test_assamese_input_means_assamese_output_even_on_an_english_screen(prompt):
    assert output_lang(prompt, "en") == "as"


@pytest.mark.parametrize("text,ui,want", [("What should I learn first?", "en", "en"), ("What should I learn first?", "as", "as"), ("moi kenekoi prostuti lom", "en", "as"),
                                          ("mur score kiman ase", "en", "as"), ("Python শিকিম নে", "en", "as")])
def test_language_choice(text, ui, want):
    assert output_lang(text, ui) == want


def test_script_share_allows_names_but_not_english_sentences():
    allow_latin(["sql", "excel"])
    assert assamese_share("আপোনাৰ Python আৰু sql দক্ষতা ভাল, এতিয়া Power BI শিকক https://example.com/x") >= MIN_ASSAMESE_SHARE
    assert assamese_share("you should learn this next because it matters আপোনাৰ") < MIN_ASSAMESE_SHARE
    assert language_problem("আপোনাৰ দক্ষতা ভাল কিন্তু you should really learn more things for this job soon", "as") == "english"
    assert language_problem("আপোনাৰ Python দক্ষতা ভাল। এতিয়া এটা প্ৰকল্প কৰি ৰিজিউমত যোগ কৰক আৰু পিছত আবেদন কৰক।", "as") is None


class _Fake:
    name = "fake"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0

    def complete(self, system, user, *, tier, want_json, max_tokens):
        from app.llm.providers import Completion
        self.calls += 1
        return Completion(text=self.answers[min(self.calls - 1, len(self.answers) - 1)], model="fake")

    def stream(self, system, user, *, tier, max_tokens):
        self.calls += 1
        text = self.answers[min(self.calls - 1, len(self.answers) - 1)]
        yield from (text[i:i + 40] for i in range(0, len(text), 40))


ENGLISH = "You should learn SQL first because it is what most employers in this field ask for, and then build a small project. " * 3
ASSAMESE = "আপোনাৰ বাবে আগতে SQL শিকাটো ভাল হ'ব, কাৰণ বেছিভাগ নিয়োগকৰ্তাই ইয়াক বিচাৰে। তাৰ পিছত এটা সৰু প্ৰকল্প কৰক। " * 3


def _stream(fake, monkeypatch, lang="as"):
    monkeypatch.setattr(gateway, "get_provider", lambda: fake)
    monkeypatch.setattr(gateway, "_replay", lambda *a, **k: None)
    return list(gateway.stream("counsellor", {"question": "মোৰ কি শিকা উচিত?"}, lang))


def test_english_stream_is_stopped_and_regenerated_in_assamese(monkeypatch):
    fake = _Fake([ENGLISH, ASSAMESE])
    events = _stream(fake, monkeypatch)
    assert fake.calls == 2
    assert assamese_share(events[-1]["text"]) >= MIN_ASSAMESE_SHARE and events[-1]["source"] == "llm"
    assert any(e["type"] == "replace" for e in events), "the English start must be replaced on screen"


def test_english_twice_gets_the_localized_template_labelled_as_fallback(monkeypatch):
    events = _stream(_Fake([ENGLISH, ENGLISH]), monkeypatch)
    assert events[-1]["source"] == "fallback" and assamese_share(events[-1]["text"]) >= MIN_ASSAMESE_SHARE


def test_good_assamese_needs_no_retry(monkeypatch):
    fake = _Fake([ASSAMESE])
    events = _stream(fake, monkeypatch)
    assert fake.calls == 1 and events[-1]["source"] == "llm"


def test_english_question_stays_english(monkeypatch):
    fake = _Fake([ENGLISH])
    assert _stream(fake, monkeypatch, "en")[-1]["text"].startswith("You should")


@pytest.mark.parametrize("text,tools", [("Analyze my resume", ["quality", "recommend_roles", "role_fit", "skill_gap", "jobs"]), ("মোৰ ৰিজিউম বিশ্লেষণ কৰক", ["quality", "recommend_roles", "role_fit", "skill_gap", "jobs"]),
                                        ("find me live jobs", ["jobs"]), ("মোৰ বাবে চাকৰি বিচাৰি দিয়ক", ["jobs"]), ("build my roadmap", ["roadmap"]), ("মোৰ পথ-নক্সা বনাই দিয়ক", ["roadmap"]),
                                        ("explain my dashboard", ["dashboard"]), ("draft a cover letter", ["draft"]), ("what is my skill gap", ["skill_gap"]), ("how do I stay motivated", [])])
def test_plans(text, tools):
    assert plan_for(text) == tools


def test_a_file_runs_the_full_plan_and_navigation_is_recognised():
    assert plan_for("", upload=True) == ["propose_profile", "quality", "recommend_roles", "role_fit", "skill_gap", "jobs", "roadmap_preview"]
    assert navigate_target("open my dashboard") == "/dashboard" and navigate_target("what is a dashboard") is None


def _events(resp):
    return [json.loads(ln[6:]) for ln in resp.text.split(chr(10)) if ln.startswith("data: ")]


@needs_db
def test_upload_in_chat_runs_the_plan_and_writes_nothing_to_the_profile(client):  # noqa: F811
    s = _student(client)
    before = client.get("/api/v1/profile", headers=s["h"]).json()
    r = client.post("/api/v1/counsellor/upload", headers=s["h"], data={"lang": "en"}, files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")})
    assert r.status_code == 200, r.text
    ev = _events(r)
    done = [e["step"] for e in ev if e["type"] == "status" and e["state"] == "done"]
    failed = [e for e in ev if e["type"] == "status" and e["state"] == "failed"]
    assert not failed, failed
    assert done[:2] == ["read_resume", "propose_profile"] and {"quality", "recommend_roles", "role_fit", "skill_gap", "jobs", "roadmap_preview", "answer"} <= set(done)
    kinds = [e["card"]["kind"] for e in ev if e["type"] == "card"]
    assert {"resume", "profile_proposal", "quality", "roles", "role_fit", "skill_gap", "jobs", "roadmap_preview"} <= set(kinds)
    assert ev[-1]["type"] == "done" and ev[-1]["text"]
    after = client.get("/api/v1/profile", headers=s["h"]).json()
    for key in ("phone", "cgpa", "degree", "projects"):
        assert before.get(key) == after.get(key), f"{key} changed without confirmation"
    assert not client.get("/api/v1/history", headers=s["h"]).json()["roadmaps"], "no roadmap is saved until asked for"
    saved = client.get(f"/api/v1/chat/sessions/{ev[0]['id']}", headers=s["h"]).json()
    assert saved["messages"][-1]["meta"]["cards"], "cards come back with the history"


@needs_db
def test_assamese_message_gets_assamese_answer_on_an_english_screen(client):  # noqa: F811
    s = _student(client)
    r = client.post("/api/v1/counsellor/stream", headers=s["h"], json={"content": "মই কি শিকিম?", "lang": "en"})
    ev = _events(r)
    assert ev[0]["lang"] == "as" and ev[-1]["lang"] == "as" and assamese_share(ev[-1]["text"]) >= MIN_ASSAMESE_SHARE


@needs_db
def test_no_resume_points_to_the_next_step_instead_of_failing(client):  # noqa: F811
    s = _student(client)
    ev = _events(client.post("/api/v1/counsellor/stream", headers=s["h"], json={"content": "what is my skill gap", "lang": "en"}))
    assert any(e["type"] == "card" and e["card"]["kind"] == "next_step" for e in ev) and ev[-1]["type"] == "done"
    assert not [e for e in ev if e["type"] == "status" and e["state"] == "failed"]


@needs_db
def test_asking_for_a_roadmap_saves_one(client):  # noqa: F811
    s = _student(client)
    client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")})
    ev = _events(client.post("/api/v1/counsellor/stream", headers=s["h"], json={"content": "build my roadmap", "lang": "en"}))
    assert any(e["type"] == "card" and e["card"]["kind"] == "roadmap" for e in ev), [e for e in ev if e["type"] == "status"]
    assert client.get("/api/v1/history", headers=s["h"]).json()["roadmaps"]


@needs_db
def test_other_students_cannot_use_a_session(client):  # noqa: F811
    a, b = _student(client), _student(client)
    sid = _events(client.post("/api/v1/counsellor/stream", headers=a["h"], json={"content": "hello there friend", "lang": "en"}))[0]["id"]
    r = client.post("/api/v1/counsellor/stream", headers=b["h"], json={"content": "hello", "lang": "en", "session_id": sid})
    assert r.status_code == 404


def test_quality_is_rule_based_repeatable_and_language_neutral():
    from app.services.quality import assess_text
    weak = "Rahul\nI am a student looking for a job"
    strong = ("Rahul Gogoi\nrahul@example.com | +91 9876543210\nEducation\nB.Tech Computer Science, 2026\nSkills\nPython, SQL\nProjects\n"
              "Built a REST API used by 300 students and reduced search time by 40%\nExperience\nDeveloped reports for 12 clients and improved accuracy by 15%\n")
    a, b = assess_text(strong), assess_text(strong)
    assert a == b
    assert a["total"] > assess_text(weak)["total"]
    m = {x["key"]: x for x in a["metrics"]}
    assert m["impact"]["score"] == 100.0 and m["impact"]["evidence"]
    assert sum(x["weight"] for x in a["metrics"]) == pytest.approx(1.0)


def test_assamese_digits_are_read_as_numbers():
    from app.llm.fallbacks import resume_extract
    from app.parsers.resume_parser import parse_plain_text
    assert parse_plain_text("রাহুল rahul@example.com ফোন ৯৮১২৩৪৫৬৭৮ আৰু আন কথাবোৰ ইয়াত আছে").contact["phones"]
    out = resume_extract({"lines": ["1: শিক্ষা", "2: বি.টেক, কম্পিউটাৰ বিজ্ঞান, ২০২৬, CGPA ৮.৪"]}, "en")
    assert out["education"][0]["year"] == 2026 and out["education"][0]["cgpa"] == 8.4


def test_text_in_an_old_font_is_refused_not_passed_on():
    from app.parsers.resume_parser import ParseError, ResumeParser
    garbled = ("AÉÊiÉ ¤ÉÉäÉÉ {ÉÉ`ÉäÉ `ÉÉä®É ¶ÉÉÉÉ ÉÉä ®ÉÉè®É ÉÉÉ ÉÉÉäÉÉ {ÉÉ®ÉÉÉÉ " * 3).encode("utf-8")
    with pytest.raises(ParseError) as e:
        ResumeParser().parse(garbled, "cv.txt")
    assert e.value.code == "legacy_font"
    assert ResumeParser().parse("মোৰ নাম ৰাহুল। মই কম্পিউটাৰ বিজ্ঞান পঢ়িছো আৰু Python জানো।".encode(), "cv.txt").raw_text


class _FakeFreeHire:
    def search(self, **f):
        return ([{"title": "Junior Data Analyst", "company": "Acme", "url": "https://x.example/1", "cities": ["guwahati"], "skills": ["sql", "ms-excel"], "enrichment": {"seniority": "junior"}},
                 {"title": "Director of Data", "company": "Acme", "url": "https://x.example/2", "cities": ["guwahati"], "skills": ["sql"], "enrichment": {}}], {"total": 42})


@needs_db
def test_live_roles_are_counted_from_postings(client):  # noqa: F811
    from app.core.db import SessionLocal
    from app.services import role_market
    with SessionLocal() as db:
        assert role_market.refresh(db, _FakeFreeHire()) >= 8
    s = _student(client)
    out = client.get("/api/v1/roles/live", headers=s["h"]).json()
    one = next(iter(out["roles"].values()))
    assert one["openings"] == 42 and one["top_skills"][0] == "sql" and one["top_locations"] == ["guwahati"]
    assert [x["title"] for x in one["samples"]] == ["Junior Data Analyst"], "senior postings are not shown as samples"
    assert one["updated_at"]


@needs_db
def test_score_has_a_range_and_data_quality(client):  # noqa: F811
    s = _student(client)
    client.post("/api/v1/resumes", headers=s["h"], files={"file": ("cv.pdf", _text_pdf(RESUME_TEXT), "application/pdf")})
    roles = client.get("/api/v1/roles", headers=s["h"]).json()
    rid = next(r["id"] for r in roles if r["title_en"] == "Data Analyst")
    v = client.post("/api/v1/scores", headers=s["h"], json={"role_id": rid, "lang": "en"}).json()
    assert v["range"][0] <= v["total"] <= v["range"][1] and v["data_quality"] in ("high", "medium", "low")
