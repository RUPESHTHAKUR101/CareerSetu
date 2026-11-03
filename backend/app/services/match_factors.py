"""Transparent job-match factors, computed in code. Skill overlap stays dominant.

    fit = 0.60 x skills + 0.10 x experience + 0.10 x education + 0.10 x preference + 0.10 x location   (each 0-100)

skills      weighted overlap of the job's skills with the student's confirmed skills (must-haves count double)
experience  100 when the posting asks for no years of experience (fresher-friendly); when it asks for N years:
            60 if the resume shows experience or an internship, else 20
education   100 when the posting names no degree or names the student's degree family; 60 when the student's degree
            is unknown; 40 otherwise
preference  100 when the job is for the student's target role, 60 for the same role family, 20 otherwise,
            50 when no target role is set
location    100 when the job location contains the preferred location, 90 for remote, 80 when both are in Assam,
            70 when no preference is set, 30 otherwise
The language model only writes the one-line "why"; it never sets these numbers.
"""
from __future__ import annotations

import re

WEIGHTS = {"skills": 0.60, "experience": 0.10, "education": 0.10, "preference": 0.10, "location": 0.10}
ASSAM_PLACES = ("assam", "guwahati", "dibrugarh", "jorhat", "tezpur", "silchar", "tinsukia", "nagaon", "duliajan",
                "digboi", "sivasagar", "golaghat", "bongaigaon", "noonmati", "numaligarh", "north lakhimpur")
DEGREES = {
    "engineering": ("b.tech", "btech", "b.e", "be ", "engineering", "m.tech"),
    "science": ("b.sc", "bsc", "m.sc", "msc", "science"),
    "computer": ("bca", "mca", "computer"),
    "commerce": ("b.com", "bcom", "m.com", "commerce", "ca ", "accounting"),
    "management": ("mba", "bba", "management"),
    "arts": ("b.a", "ba ", "m.a", "arts"),
    "education": ("b.ed", "d.el.ed", "education"),
    "agriculture": ("agriculture", "b.sc agri", "horticulture"),
}
YEARS = re.compile(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)", re.I)


def _family(text: str) -> set[str]:
    t = f" {text.lower()} "
    return {fam for fam, keys in DEGREES.items() if any(k in t for k in keys)}


def experience_factor(description: str, has_experience: bool) -> float:
    years = [int(m.group(1)) for m in YEARS.finditer(description or "")]
    if not years or max(years) == 0:
        return 100.0
    return 60.0 if has_experience else 20.0


def education_factor(description: str, degree: str | None, branch: str | None) -> float:
    wanted = _family(description or "")
    if not wanted:
        return 100.0
    have = _family(f"{degree or ''} {branch or ''}")
    if not have:
        return 60.0
    return 100.0 if wanted & have else 40.0


def preference_factor(job_role_id, target_role_id, job_family: str | None, target_family: str | None) -> float:
    if not target_role_id:
        return 50.0
    if job_role_id and job_role_id == target_role_id:
        return 100.0
    if job_family and job_family == target_family:
        return 60.0
    return 20.0


def location_factor(job_location: str | None, preferred: str | None) -> float:
    loc = (job_location or "").lower()
    if "remote" in loc:
        return 90.0
    if not preferred:
        return 70.0
    pref = preferred.lower().strip()
    if pref and pref in loc:
        return 100.0
    if any(p in loc for p in ASSAM_PLACES) and any(p in pref for p in ASSAM_PLACES):
        return 80.0
    return 30.0


def combine(factors: dict[str, float]) -> float:
    return round(sum(WEIGHTS[k] * factors[k] for k in WEIGHTS), 1)


def factors_for(skill_fit: float, *, description: str, job_location: str | None, job_role_id, job_family: str | None,
                target_role_id, target_family: str | None, degree: str | None, branch: str | None,
                preferred_location: str | None, has_experience: bool) -> dict:
    f = {"skills": round(skill_fit, 1),
         "experience": experience_factor(description, has_experience),
         "education": education_factor(description, degree, branch),
         "preference": preference_factor(job_role_id, target_role_id, job_family, target_family),
         "location": location_factor(job_location, preferred_location)}
    return {"fit": combine(f), "factors": [{"key": k, "score": v, "weight": WEIGHTS[k]} for k, v in f.items()]}
