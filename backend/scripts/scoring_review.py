"""Scoring review experiment (docs/SCORING_REVIEW.md): score contrasting candidate profiles against several roles
with the real ScoringEngine and the seeded role profiles, check consistency and speed, and compare readiness v1/v2.

    python -m scripts.scoring_review            (from backend/, needs the seeded database)

No LLM: the rubric uses the same deterministic heuristics the app falls back to, so the run is reproducible.
"""
from __future__ import annotations

import statistics
import time

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Role, SkillTaxonomy
from app.scoring import rubric_fallback as rf
from app.scoring.engine import ResumeFacts, ResumeSkill, Rubric, ScoringEngine
from app.services import dashboard as dash
from app.services.scoring_service import role_profile

PROFILES = {
    "A strong analyst (evidence)": {
        "lines": ["Ankita Bora", "ankita@example.com | 9876543210 | github.com/ankita | linkedin.com/in/ankita",
                  "Education", "B.Tech Computer Science, Dibrugarh University, 2026, CGPA 8.4",
                  "Skills", "Python, SQL, Microsoft Excel, Power BI, Statistics, Pandas",
                  "Projects",
                  "Built a Power BI sales dashboard for a Jorhat store using SQL queries on 2 years of data",
                  "Cleaned 50,000 rows of tea auction data with Pandas and Python, cut report time by 60%",
                  "Experience", "Data Analyst Intern, ABC Pvt Ltd (2025): wrote SQL reports and Excel models",
                  "Certifications", "NPTEL Python for Data Science (2024)"],
        "skills": {"Python": 7, "SQL": 7, "Microsoft Excel": 9, "Power BI": 7, "Statistics": 5, "Pandas": 8},
        "counts": (2, 1, 0), "cgpa": (8.4, 10, 0),
    },
    "B keyword stuffer (no evidence)": {
        "lines": ["Rahul", "Skills",
                  "Python, SQL, Microsoft Excel, Power BI, Statistics, Pandas, Tableau, Machine Learning, Java, React, "
                  "Data Visualization, Data Cleaning, Communication, Problem Solving, Docker, AWS"],
        "skills": {n: 2 for n in ("Python", "SQL", "Microsoft Excel", "Power BI", "Statistics", "Pandas", "Tableau",
                                  "Machine Learning", "Java", "React", "Data Visualization", "Data Cleaning",
                                  "Communication", "Problem Solving", "Docker", "AWS")},
        "counts": (0, 0, 0), "cgpa": (None, None, None),
    },
    "C fresher, Python only": {
        "lines": ["Mridul Saikia", "mridul@example.com", "Education", "B.Sc Physics, Cotton University, 2027",
                  "Skills", "Python"],
        "skills": {"Python": 6}, "counts": (0, 0, 0), "cgpa": (6.8, 10, 1),
    },
    "D web developer (projects)": {
        "lines": ["Nisha Kalita", "nisha@example.com | github.com/nisha", "Education", "BCA, Gauhati University, 2026",
                  "Skills", "HTML, CSS, JavaScript, React, Git",
                  "Projects", "Built a React website for a Majuli homestay with booking form, 300 visitors a month",
                  "Made a JavaScript quiz app on Assam history, published on GitHub"],
        "skills": {"HTML": 5, "CSS": 5, "JavaScript": 7, "React": 7, "Git": 5}, "counts": (2, 0, 0),
        "cgpa": (7.9, 10, 0),
    },
    "E commerce graduate": {
        "lines": ["Bikash Das", "bikash@example.com", "Education", "B.Com, Dibrugarh University, 2025, 72%",
                  "Skills", "Microsoft Excel, Communication, Accounting, Tally"],
        "skills": {"Microsoft Excel": 5, "Communication": 5}, "counts": (0, 0, 0), "cgpa": (72, 100, 0),
    },
}
ROLES = ("Data Analyst", "Software Developer", "Web Developer", "Bank PO")


def facts(db, prof: dict) -> ResumeFacts:
    from app.parsers.sections import contact_facts, detect_sections
    ids = {n: str(i) for n, i in db.execute(select(SkillTaxonomy.name_en, SkillTaxonomy.id)).all()}
    lines = prof["lines"]
    skills = [ResumeSkill(skill_id=ids[n], name_en=n, evidence_line=lines[ln] if ln < len(lines) else None, level=None)
              for n, ln in prof["skills"].items() if n in ids]
    rubric = Rubric(evidence={s.skill_id: rf.evidence_score(s.evidence_line) for s in skills},
                    recency_depth=rf.recency_depth_score(lines), clarity=rf.clarity_score(lines), source="heuristic")
    text = "\n".join(lines)
    return ResumeFacts(raw_text=text, lines=lines, sections=detect_sections(text), skills=skills, rubric=rubric,
                       contact=contact_facts(text))


def v1_readiness(role_score, roadmap_pct, completeness, apps_saved):
    parts = {"role_score": role_score, "roadmap_progress": roadmap_pct, "profile_completeness": completeness,
             "application_activity": float(min(100, 10 * apps_saved))}
    w = {"role_score": 0.50, "roadmap_progress": 0.25, "profile_completeness": 0.15, "application_activity": 0.10}
    return round(sum(parts[k] * w[k] for k in w), 1)


def main() -> None:
    eng = ScoringEngine()
    with SessionLocal() as db:
        roles = {r.title_en: role_profile(db, r) for r in db.execute(select(Role)).scalars() if r.title_en in ROLES}
        print("## Role-fit totals (skill coverage in brackets)\n")
        print("| Profile | " + " | ".join(ROLES) + " |")
        print("|---|" + "---|" * len(ROLES))
        timings = []
        for name, prof in PROFILES.items():
            f = facts(db, prof)
            cells = []
            for rn in ROLES:
                t0 = time.perf_counter()
                res = eng.score(f, roles[rn], "en")
                timings.append((time.perf_counter() - t0) * 1000)
                again = eng.score(facts(db, prof), roles[rn], "as")
                assert again.total == res.total, "not deterministic"
                cells.append(f"{res.total:.1f} ({res.components['skill_coverage']['score']:.0f})")
            print(f"| {name} | " + " | ".join(cells) + " |")
        print(f"\nDeterministic across runs and languages: yes. Time per score incl. top-fix simulation: "
              f"median {statistics.median(timings):.1f} ms, max {max(timings):.1f} ms.\n")

        print("## Components for Data Analyst\n")
        print("| Profile | coverage | evidence | recency | signals | parse | clarity | complete |")
        print("|---|---|---|---|---|---|---|---|")
        for name, prof in PROFILES.items():
            c = eng.score(facts(db, prof), roles["Data Analyst"], "en").components
            print(f"| {name} | " + " | ".join(f"{c[k]['score']:.0f}" for k in (
                "skill_coverage", "evidence_strength", "recency_depth", "role_signals", "parseability",
                "language_clarity", "completeness")) + " |")

        print("\n## Readiness v1 vs v2 (Data Analyst target)\n")
        print("| Profile | v1 (0 apps) | v1 (10 jobs saved) | v2 | v2 parts measured |")
        print("|---|---|---|---|---|")
        for name, prof in PROFILES.items():
            res = eng.score(facts(db, prof), roles["Data Analyst"], "en")
            comps = res.components
            v1a = v1_readiness(res.total, 0, 100, 0)
            v1b = v1_readiness(res.total, 0, 100, 10)
            p, i, h = prof["counts"]
            cg = prof["cgpa"]
            parts = {"skill_compatibility": comps["skill_coverage"]["score"],
                     "practical_experience": dash.experience_score(p, i, h, comps["evidence_strength"]["score"]),
                     "resume_quality": dash.resume_quality(comps),
                     "academics": dash.academics_score(*cg), "interview_preparation": 0.0, "market_fit": None}
            v2 = dash.readiness_from(parts, dash.DEFAULT_WEIGHTS)
            print(f"| {name} | {v1a} | {v1b} | {v2['score']} | {v2['coverage']}% |")


if __name__ == "__main__":
    main()
