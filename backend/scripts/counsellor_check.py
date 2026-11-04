"""Ask the counsellor real questions and measure the answers: python -m scripts.counsellor_check [--limit N]

Reports length, language share, whether the student's own data is used, and the source of each answer. Uses the configured AI.
Run against a scratch database (DATABASE_URL). Results are written to docs/COUNSELLOR_CHECK.md, real runs only.
"""
from __future__ import annotations

import sys
import time
import uuid
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.llm.language import MIN_ASSAMESE_SHARE, assamese_share  # noqa: E402
from app.models import Role, StudentProfile, User  # noqa: E402
from app.services import agent, guidance, resumes  # noqa: E402

REPORT = Path(__file__).resolve().parents[2] / "docs" / "COUNSELLOR_CHECK.md"
RESUME = ("Rahul Gogoi\nrahul@example.com | +91 9876543210\nEducation\nB.Tech in Computer Science, Dibrugarh University, 2026, CGPA 7.8\nSkills\nPython, SQL, Git\n"
          "Projects\nLibrary Dashboard: built a Python dashboard for 300 students\n")
QUESTIONS = [
    ("en", "What should I focus on this week to get a data analyst job?"), ("en", "Is my resume good enough to apply now?"), ("en", "Should I learn Power BI or Tableau first?"),
    ("en", "I have only 5 hours a week. What is realistic for me?"), ("en", "Why am I missing out on data analyst jobs?"), ("en", "How do my projects look to a recruiter?"),
    ("en", "Can I get a job without an internship?"), ("en", "What should I do about my low score?"), ("en", "Which of my skills is strongest for this role?"), ("en", "What is my next step after SQL?"),
    ("as", "ডেটা এনালিষ্টৰ চাকৰিৰ বাবে এই সপ্তাহত মই কি কৰিম?"), ("as", "মোৰ ৰিজিউম এতিয়া আবেদন কৰিবলৈ যথেষ্ট ভাল নে?"), ("as", "Power BI নে Tableau, মই কোনটো আগতে শিকিম?"),
    ("as", "মোৰ সপ্তাহত মাত্ৰ পাঁচ ঘণ্টা সময় আছে। মোৰ বাবে কি সম্ভৱ?"), ("as", "মই ডেটা এনালিষ্টৰ চাকৰি কিয় পোৱা নাই?"), ("as", "মোৰ প্ৰকল্পবোৰ নিয়োগকৰ্তাৰ চকুত কেনে?"),
    ("as", "ইণ্টাৰ্ণশ্বিপ নোহোৱাকৈ মই চাকৰি পাম নে?"), ("as", "মোৰ স্ক'ৰ কম, কি কৰিম?"), ("as", "এই পদৰ বাবে মোৰ আটাইতকৈ শক্তিশালী দক্ষতা কোনটো?"), ("as", "SQL ৰ পিছত মোৰ পৰৱৰ্তী পদক্ষেপ কি?"),
]
OWN_DATA = ("Python", "SQL", "Git", "Library", "Dibrugarh", "7.8", "Rahul")


def main() -> int:
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else len(QUESTIONS)
    rows = []
    with SessionLocal() as db:
        user = User(email=f"check{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password(uuid.uuid4().hex), full_name="Rahul Gogoi", preferred_lang="en", role="student")
        db.add(user)
        db.flush()
        role = db.execute(select(Role).where(Role.title_en == "Data Analyst")).scalar_one()
        db.add(StudentProfile(user_id=user.id, target_role_ids=[role.id]))
        db.commit()
        resumes.from_text(db, user, RESUME, "en")
        picks = QUESTIONS[:limit // 2] + [q for q in QUESTIONS if q[0] == "as"][:limit - limit // 2]
        for lang, question in picks:
            session = guidance.new_session(db, user, lang)
            t0 = time.time()
            last = {}
            for ev in agent.run(db, user, question, "en", session_id=str(session.id)):
                if ev["type"] == "done":
                    last = ev
            text = last.get("text", "")
            body = "\n".join(ln for ln in text.split("\n") if not ln.strip().startswith(("Used:", "ব্যৱহৃত তথ্য:")))
            words = len(body.split())
            share = assamese_share(text)
            rows.append({"lang": lang, "q": question, "words": words, "share": share, "own": any(k in text for k in OWN_DATA), "source": last.get("source"), "out_lang": last.get("lang"), "s": time.time() - t0})
            print(f"{lang} {words:4} words share={share:.2f} own_data={rows[-1]['own']} source={rows[-1]['source']} {rows[-1]['s']:.1f}s | {question[:50]}", flush=True)
    live = [r for r in rows if r["source"] not in (None, "offline", "fallback", "mock")]
    as_rows = [r for r in rows if r["lang"] == "as"]
    lines = ["# Counsellor answer check", "", f"Measured on {date.today().isoformat()} by `python -m scripts.counsellor_check`, with the screen set to English for every question, one synthetic student and the configured AI.", "",
             f"- Questions asked: {len(rows)}. Answered by the AI service: {len(live)}. The rest got the labelled offline summary.",
             f"- Words per answer: lowest {min(r['words'] for r in rows)}, highest {max(r['words'] for r in rows)}.",
             f"- AI answers of 100 words or more: {sum(r['words'] >= 100 for r in live)} of {len(live)}.",
             f"- AI answers that use the student's own data: {sum(r['own'] for r in live)} of {len(live)}.",
             f"- Assamese questions answered in Assamese: {sum(r['out_lang'] == 'as' and r['share'] >= MIN_ASSAMESE_SHARE for r in as_rows)} of {len(as_rows)}.", "",
             "| Language | Words | Assamese share | Own data | Source | Question |", "| --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {r['lang']} | {r['words']} | {r['share']:.2f} | {'yes' if r['own'] else 'no'} | {r['source']} | {r['q']} |" for r in rows]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines[:9]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
