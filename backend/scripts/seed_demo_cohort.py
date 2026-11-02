"""Seed a small demo cohort for the placement-cell dashboard: DUIET students with written profiles and scores.

    python -m scripts.seed_demo_cohort            (after scripts.seed; idempotent by email)

Ten students, eight of whom consent to share with the placement cell, so the dashboard shows that only consented
data is counted. Profiles are written text (the no-resume path); scores go through the normal scoring service.
Names and profiles are fictional demo data.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import Consent, Institution, Role, StudentProfile, User  # noqa: E402
from app.services import resumes as resume_svc  # noqa: E402
from app.services.scoring_service import create_score  # noqa: E402

POLICY = "2026-11-01"
COHORT = [
    ("Ankita Saikia", "Data Analyst", True, "B.Sc Computer Science student. I know Excel, SQL and Python. I built a sales dashboard in Power BI for a college project."),
    ("Bikash Gogoi", "Data Analyst", True, "BCA final year. I know Python and pandas, and some statistics. I did an internship analysing survey data."),
    ("নয়নমণি দাস", "Data Analyst", True, "মই বি এছচি গণিতৰ ছাত্ৰী। মই Excel আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।"),
    ("Rituraj Bora", "Software Developer", True, "B.Tech CSE at DUIET. I know Java, C++, data structures and algorithms, and Git. I solve problems on LeetCode."),
    ("Priyanka Kalita", "Software Developer", True, "B.Tech IT student. I know Python and SQL and built a Flask REST API. I want a software developer role."),
    ("Dhruba Jyoti Hazarika", "Web Developer", True, "I build websites with HTML, CSS and JavaScript and I am learning React. My portfolio is on GitHub pages."),
    ("Manashi Baruah", "Web Developer", False, "BCA student who knows HTML, CSS and a little JavaScript. I want to become a web developer."),
    ("Rupam Deka", "Oil India Graduate Trainee", True, "B.Tech Mechanical Engineering. I studied thermodynamics and fluid mechanics and did industrial training at NRL. Preparing for GATE."),
    ("Pallabi Neog", "Bank PO", True, "B.Com graduate preparing for bank exams. I practise quantitative aptitude, reasoning and English every day with mock tests."),
    ("Hemanta Phukan", "Tea Estate Assistant Manager", False, "B.Sc Agriculture. I know agronomy and soil science, speak Assamese and Hindi, and was NCC cadet captain."),
]


def main() -> None:
    with SessionLocal() as db:
        inst = db.execute(select(Institution).where(Institution.name_en.like("DUIET%"))).scalar_one()
        roles = {r.title_en: r for r in db.execute(select(Role)).scalars()}
        made = 0
        for i, (name, role_title, share, text) in enumerate(COHORT, 1):
            email = f"cohort{i:02d}@demo.careersetu.in"
            if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
                continue
            lang = "as" if any("ঀ" <= ch <= "৿" for ch in text) else "en"
            user = User(email=email, password_hash=hash_password("cohort-demo-not-for-login-" + email),
                        full_name=name, role="student", preferred_lang=lang, institution_id=inst.id)
            db.add(user)
            db.flush()
            db.add(StudentProfile(user_id=user.id))
            db.add(Consent(user_id=user.id, purpose="ai_processing", granted=True, policy_version=POLICY))
            db.add(Consent(user_id=user.id, purpose="share_with_placement_cell", granted=share, policy_version=POLICY))
            db.commit()
            resume_svc.from_text(db, user, text, lang)
            create_score(db, user, roles[role_title].id, lang)
            made += 1
    print(f"demo cohort: {made} students added ({len(COHORT)} in total, {sum(c[2] for c in COHORT)} sharing)")


if __name__ == "__main__":
    main()
