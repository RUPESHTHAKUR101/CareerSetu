"""The golden-set property checker, and the Assamese fallback templates (what users see when the model is
unreachable) pass the same properties the model's answers must pass."""
from __future__ import annotations

from app.llm import fallbacks
from scripts.assamese_golden import CTX, PROMPTS, check


def _ok(text: str) -> bool:
    c = check(text)
    return all(v for k, v in c.items() if k.startswith("P"))


def test_checker_rejects_bengali_and_invented_specifics():
    assert _ok("আপোনাৰ Python আৰু SQL ৰ জ্ঞান ভাল।")
    assert not _ok("আমার নাম রাহুল এবং আমি ছাত্র")          # Bengali
    assert not _ok("পৰীক্ষাৰ তাৰিখ 12/03/2027 আৰু 120 টা খালী পদ আছে।")   # invented date and vacancies
    assert not _ok("Learn SQL first.")                       # not Assamese


def test_golden_set_has_twenty_prompts_with_romanized_ones():
    assert len(PROMPTS) == 20
    assert sum(1 for _, q in PROMPTS if q and q.isascii()) >= 3


def test_assamese_fallback_counsellor_answers_pass_properties():
    for task, q in PROMPTS:
        if task != "counsellor":
            continue
        assert _ok(fallbacks.counsellor({**CTX, "question": q}, "as")), q


def test_assamese_fallback_templates_for_new_tasks_pass_properties():
    reasons = fallbacks.career_reasons({"roles": [{"id": "r", "matched_skills": ["Python"], "missing_must_have": ["SQL"]}]}, "as")
    assert _ok(reasons["reasons"][0]["reason"])
    qs = fallbacks.interview_questions({"role": "Data Analyst", "skills": ["Excel"], "missing": ["Power BI"], "n": 5}, "as")
    assert len(qs["questions"]) == 5 and all(_ok(q["question"]) for q in qs["questions"])
    fb = fallbacks.interview_feedback({"answer": "মই এখন ডেশ্বব'ৰ্ড বনাইছিলোঁ"}, "as")
    assert _ok(fb["feedback"])
    for kind in ("cold_email", "referral_request", "follow_up", "thank_you"):
        out = fallbacks.outreach({"draft_type": kind, "job": {"title": "Data Analyst", "company": "Oil India"},
                                  "student_name": "অনুপমা", "resume_lines": []}, "as")
        assert out["subject"] and _ok(out["body"]), kind
