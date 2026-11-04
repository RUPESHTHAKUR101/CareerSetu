"""Test-only postings in the exact shape FreeHire's /agent/jobs/search returns. They are imported through the real
import path (freehire.upsert_many) into the scratch test database, because the app ships no demo jobs any more.
Never loaded outside tests."""
from __future__ import annotations


def _p(slug, title, company, location, description, skills, kind="full_time", city=None, seniority="junior"):
    return {
        "public_slug": slug, "source": "greenhouse", "url": f"https://careers.example.com/{slug}",
        "title": title, "company": company, "company_slug": company.lower().replace(" ", "-"),
        "location": location, "countries": ["in"], "cities": [city] if city else [],
        "description": description, "skills": skills, "posted_at": "2026-11-01T00:00:00Z", "closed_at": None,
        "enrichment": {"employment_type": kind, "seniority": seniority, "experience_years_min": 0,
                       "work_mode": "onsite", "posting_language": "en", "education_level": "bachelor",
                       "requirements": [{"text": f"Working knowledge of {', '.join(skills[:2])}", "priority": "required"}]},
        "reality": {"class": "fresh", "age_days": 3, "repost_count": 0, "mass_posting_count": 1, "fake_freshness": False},
        "is_tech": "tech",
    }


POSTINGS = [
    _p("test-oil-india-gt", "Graduate Trainee", "Oil India Limited", "Duliajan, Assam, India",
       "Graduate Trainee for engineering graduates. Requires Python, SQL and good communication. "
       "Work on data and operations projects at Duliajan.", ["python", "sql", "communication"], city="Duliajan"),
    _p("test-da-guwahati", "Data Analyst", "Brahmaputra Analytics", "Guwahati, Assam, India",
       "Fresher data analyst. SQL, Microsoft Excel and Power BI dashboards; Python is a plus.",
       ["sql", "excel", "power-bi", "python"], city="Guwahati"),
    _p("test-da-intern", "Data Analyst Intern", "Tea Board Data Lab", "Jorhat, Assam, India",
       "Internship: clean tea-garden data with Pandas, build Tableau charts, report in Excel.",
       ["pandas", "tableau", "excel"], kind="internship", city="Jorhat", seniority="intern"),
    _p("test-swe-junior", "Junior Software Developer", "Kamrup Softech", "Guwahati, Assam, India",
       "Build REST APIs in Python with Django, use Git, write unit tests. Data structures knowledge required.",
       ["python", "django", "git", "data-structures-and-algorithms"], city="Guwahati"),
    _p("test-web-intern", "Web Developer Intern", "Majuli Digital", "Remote, India",
       "Frontend internship: HTML, CSS, JavaScript and React. Build pages for local businesses.",
       ["html", "css", "javascript", "react"], kind="internship", seniority="intern"),
    _p("test-ml-blr", "Junior Machine Learning Engineer", "Deccan AI", "Bengaluru, India",
       "Train models with Python, scikit-learn and PyTorch. Statistics and machine learning fundamentals.",
       ["python", "machine-learning", "pytorch", "statistics"], city="Bengaluru"),
]
