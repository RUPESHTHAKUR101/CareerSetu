"""Complete student profile (personal, academic, technical, professional, career preferences) and AI autofill.

Autofill never writes to the profile. It returns suggestions built from the resume extraction (resume_extract v2 +
the skills found with evidence lines); the student reviews them and saves with PUT /profile. Rules:
* an existing value is never replaced silently: a different suggestion is a "conflict" the student must pick;
* list fields only ever *add* items that are not there yet;
* every suggestion carries the resume line it came from; one whose words do not appear on that line (or that has no
  line) is flagged `uncertain` and is unticked by default in the review screen;
* skill proficiency is only stated when the resume shows evidence for it, otherwise "unknown".
"""
from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from ..core.errors import AppError
from ..models import Institution, Resume, ResumeSkill, Role, SkillTaxonomy, StudentProfile, User
from . import resumes as resume_svc

TECH_LISTS = ("programming_languages", "technical_skills", "frameworks", "tools", "platforms", "domains")
ITEM_LISTS = ("internships", "projects", "certifications", "hackathons", "experience")
PREF_LISTS = ("preferred_roles", "industries", "companies", "work_locations")
DETAIL_KEYS = TECH_LISTS + ITEM_LISTS + ("achievements",) + PREF_LISTS
SCALARS = ("phone", "location", "university", "branch", "degree", "current_semester", "grad_year", "cgpa",
           "cgpa_scale", "backlogs", "job_type")

# Taxonomy category -> profile list (soft skills and exam topics are not technical lists).
CATEGORY_FIELD = {"language": "programming_languages", "tool": "tools", "domain": "technical_skills"}
FRAMEWORK_HINTS = re.compile(r"react|angular|vue|django|flask|fastapi|spring|express|next\.js|node|laravel|tensorflow|"
                             r"pytorch|keras|scikit|pandas|numpy|bootstrap|tailwind|flutter|\.net|hibernate", re.I)
PLATFORM_HINTS = re.compile(r"aws|azure|google cloud|gcp|firebase|heroku|vercel|netlify|docker|kubernetes|linux|"
                            r"android|ios|salesforce|sap|github|kaggle", re.I)


def proficiency(level: int | None, evidence_line: str | None = None) -> str:
    """Proficiency from evidence, never guessed. The evidence line is rated like the scoring rubric (0-5); a skill only
    listed (or with no line) is "unknown". An extracted level of 3+ is only believed when the line shows real use.
    Same rule as the skill-gap engine, so both screens agree."""
    from ..scoring.rubric_fallback import evidence_score
    e = evidence_score(evidence_line) if evidence_line else 0
    if level and level >= 3 and e >= 3:
        e = max(e, level)
    if e >= 4:
        return "advanced"
    if e == 3:
        return "intermediate"
    if e == 2:
        return "beginner"
    return "unknown"


def _num(v):
    return float(v) if v is not None else None


def _get(db: Session, user: User) -> StudentProfile:
    prof = db.get(StudentProfile, user.id)
    if prof is None:
        prof = StudentProfile(user_id=user.id)
        db.add(prof)
        db.flush()
    return prof


def _resume_skills(db: Session, resume: Resume | None) -> list[dict]:
    if not resume:
        return []
    rows = db.execute(select(ResumeSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                      .where(ResumeSkill.resume_id == resume.id)).all()
    return [{"skill_id": str(s.id), "name_en": s.name_en, "name_as": s.name_as, "category": s.category,
             "level": rs.level, "proficiency": proficiency(rs.level, rs.evidence_line),
             "evidence_line": rs.evidence_line} for rs, s in sorted(rows, key=lambda r: r[1].name_en)]


def completeness(user: User, prof: StudentProfile | None, has_resume: bool) -> dict:
    """Profile completeness: how much of the profile is filled in. It says nothing about job readiness and is not
    part of the readiness score (see docs/SCORING_REVIEW.md)."""
    d = (prof.details if prof else None) or {}
    tech = sum(len(d.get(k) or []) for k in TECH_LISTS)
    sections = [
        ("personal", [bool(user.full_name), bool(prof and prof.phone), bool(prof and prof.location)]),
        ("academic", [bool(prof and (prof.university or user.institution_id)), bool(prof and prof.degree),
                      bool(prof and prof.branch), bool(prof and prof.grad_year), bool(prof and prof.cgpa is not None),
                      bool(prof and prof.backlogs is not None)]),
        ("technical", [tech >= 3, bool(d.get("programming_languages")), bool(prof and prof.interests)]),
        ("professional", [bool(d.get("projects")), bool(d.get("internships") or d.get("experience")),
                          bool(d.get("certifications") or d.get("hackathons") or d.get("achievements"))]),
        ("career", [bool(d.get("preferred_roles") or (prof and prof.target_role_ids)), bool(prof and prof.job_type),
                    bool(d.get("work_locations") or (prof and prof.location_pref))]),
        ("resume", [has_resume]),
    ]
    out = []
    done = total = 0
    for key, checks in sections:
        n = sum(1 for c in checks if c)
        done += n
        total += len(checks)
        out.append({"key": key, "done": n, "total": len(checks), "complete": n == len(checks)})
    return {"percent": round(100.0 * done / total, 1), "sections": out}


def profile_view(db: Session, user: User) -> dict:
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    d = (prof.details if prof else None) or {}
    inst = db.get(Institution, user.institution_id) if user.institution_id else None
    roles = []
    if prof and prof.target_role_ids:
        roles = [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as}
                 for r in db.execute(select(Role).where(Role.id.in_(prof.target_role_ids))).scalars()]
    return {
        "full_name": user.full_name, "email": user.email, "preferred_lang": user.preferred_lang,
        "email_verified": user.email_verified_at is not None,
        "phone": prof.phone if prof else None, "location": prof.location if prof else None,
        "university": (prof.university if prof else None) or (inst.name_en if inst else None),
        "institution_id": str(user.institution_id) if user.institution_id else None,
        "degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
        "current_semester": prof.current_semester if prof else None, "grad_year": prof.grad_year if prof else None,
        "cgpa": _num(prof.cgpa) if prof else None, "cgpa_scale": _num(prof.cgpa_scale) if prof else None,
        "backlogs": prof.backlogs if prof else None,
        "interests": (prof.interests if prof else None) or [],
        **{k: d.get(k) or [] for k in DETAIL_KEYS},
        "target_role_ids": [str(r) for r in (prof.target_role_ids or [])] if prof else [],
        "target_roles": roles,
        "job_type": prof.job_type if prof else None,
        "field_flags": (prof.field_flags if prof else None) or {},
        "resume_skills": _resume_skills(db, resume),
        "has_resume": resume is not None,
        "completeness": completeness(user, prof, resume is not None),
        "completed_at": prof.profile_completed_at.isoformat() if prof and prof.profile_completed_at else None,
        "updated_at": prof.updated_at.isoformat() if prof and prof.updated_at else None,
    }


def update_profile(db: Session, user: User, data: dict) -> dict:
    """Apply only the fields sent (None clears a field). Lists of items are replaced as sent (the client edits the list)."""
    prof = _get(db, user)
    if data.get("full_name"):
        user.full_name = data["full_name"].strip()
    if data.get("preferred_lang"):
        user.preferred_lang = data["preferred_lang"]
    if "institution_id" in data:
        iid = data["institution_id"]
        if iid:
            try:
                iid = uuid.UUID(iid)
            except ValueError as exc:
                raise AppError("validation_error", detail="institution_id") from exc
            if not db.get(Institution, iid):
                raise AppError("validation_error", detail="institution_id")
        user.institution_id = iid or None
    for k in SCALARS:
        if k in data:
            v = data[k]
            setattr(prof, k, v.strip() if isinstance(v, str) else v)
    if prof.cgpa is not None:
        scale = float(prof.cgpa_scale or (100 if float(prof.cgpa) > 10 else 10))
        if float(prof.cgpa) > scale:
            raise AppError("validation_error", detail="cgpa")
        prof.cgpa_scale = scale
    if "interests" in data and data["interests"] is not None:
        prof.interests = data["interests"][:15]
    if "target_role_ids" in data and data["target_role_ids"] is not None:
        ids = []
        for r in data["target_role_ids"][:3]:
            try:
                rid = uuid.UUID(r)
            except ValueError as exc:
                raise AppError("validation_error", detail="target_role_ids") from exc
            if not db.get(Role, rid):
                raise AppError("validation_error", detail="target_role_ids")
            ids.append(rid)
        prof.target_role_ids = ids
    details = dict(prof.details or {})
    for k in DETAIL_KEYS:
        if k in data and data[k] is not None:
            details[k] = data[k]
    prof.details = details
    flag_modified(prof, "details")
    if details.get("work_locations"):
        prof.location_pref = details["work_locations"][0]
    elif "work_locations" in data and not data["work_locations"]:
        prof.location_pref = None
    if data.get("verified_fields"):
        flags = dict(prof.field_flags or {})
        for f in data["verified_fields"]:
            flags[str(f)[:40]] = {"verified": True, "at": datetime.now(UTC).isoformat()}
        prof.field_flags = flags
        flag_modified(prof, "field_flags")
    prof.updated_at = datetime.now(UTC)
    comp = completeness(user, prof, resume_svc.current_resume(db, user.id) is not None)
    if comp["percent"] >= 70 and not prof.profile_completed_at:
        prof.profile_completed_at = datetime.now(UTC)
    db.commit()
    return profile_view(db, user)


def declared_skill_names(prof: StudentProfile | None) -> list[str]:
    """Skills the student typed into the profile (no resume evidence)."""
    d = (prof.details if prof else None) or {}
    out: list[str] = []
    for k in TECH_LISTS:
        for x in d.get(k) or []:
            if x not in out:
                out.append(x)
    return out


# ── Autofill from a resume ──────────────────────────────────────────────────
_WORD = re.compile(r"[\w.+#]{3,}", re.UNICODE)


def _evidence(lines: list[str], line_no: int | None, *texts: str | None) -> tuple[str | None, bool]:
    """(the cited line, verified?) — verified when a word of the item appears on the cited line or its neighbours."""
    if not line_no or not (1 <= line_no <= len(lines)):
        return None, False
    window = " ".join(lines[max(0, line_no - 2):line_no + 1]).lower()
    words = [w.lower() for t in texts if t for w in _WORD.findall(str(t))]
    ok = bool(words) and any(w in window for w in words)
    return lines[line_no - 1].strip()[:300], ok


def _same(a, b) -> bool:
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) or isinstance(b, (int, float)):
        try:
            return abs(float(a) - float(b)) < 1e-6
        except (TypeError, ValueError):
            return False
    return str(a).strip().lower() == str(b).strip().lower()


def autofill(db: Session, user: User, resume_id: uuid.UUID | None = None) -> dict:
    resume = resume_svc.owned_resume(db, user, resume_id) if resume_id else resume_svc.current_resume(db, user.id)
    if not resume:
        raise AppError("no_resume")
    view = profile_view(db, user)
    ex = (resume.parsed or {}).get("profile_extract") or {}
    lines = resume.raw_text.split("\n")
    fields: list[dict] = []

    def scalar(key: str, section: str, value, line_no, *words):
        if value in (None, ""):
            return
        evidence, ok = _evidence(lines, line_no, *(words or (value,)))
        cur = view.get(key)
        status = "same" if _same(cur, value) else ("conflict" if cur not in (None, "", []) else "new")
        if status == "same":
            return
        fields.append({"key": key, "section": section, "current": cur, "suggested": value, "status": status,
                       "uncertain": not ok, "evidence": evidence})

    if ex.get("full_name"):
        scalar("full_name", "personal", ex["full_name"].get("value"), ex["full_name"].get("line"))
    if ex.get("location"):
        scalar("location", "personal", ex["location"].get("value"), ex["location"].get("line"))
    phones = ((resume.parsed or {}).get("contact") or {}).get("phones") or []
    if phones:
        ln = next((i for i, t in enumerate(lines, 1) if phones[0][-5:] in t.replace(" ", "")), None)
        scalar("phone", "personal", phones[0], ln, phones[0][-5:])
    edu = (ex.get("education") or [{}])[0] if ex.get("education") else {}
    if edu:
        ln = edu.get("line")
        scalar("degree", "academic", edu.get("degree"), ln)
        scalar("branch", "academic", edu.get("branch"), ln)
        scalar("university", "academic", edu.get("institution"), ln)
        scalar("grad_year", "academic", edu.get("year"), ln, str(edu.get("year") or ""))
        scalar("current_semester", "academic", edu.get("semester"), ln, "sem")
        if edu.get("cgpa") is not None:
            cg = float(edu["cgpa"])
            scale = float(edu.get("cgpa_scale") or (100 if cg > 10 else 10))
            if 0 < cg <= scale:
                cg_line = next((i for i, t in enumerate(lines, 1) if str(edu["cgpa"]).rstrip("0").rstrip(".") in t), ln)
                scalar("cgpa", "academic", cg, cg_line, str(edu["cgpa"]).rstrip("0").rstrip("."))
                scalar("cgpa_scale", "academic", scale, cg_line, str(edu["cgpa"]).rstrip("0").rstrip("."))
        scalar("backlogs", "academic", edu.get("backlogs"), ln, "backlog")

    # technical lists: from the skills found with evidence on the resume (taxonomy category decides the list)
    adds: dict[str, list[dict]] = {k: [] for k in TECH_LISTS}
    for s in view["resume_skills"]:
        name = s["name_en"]
        key = CATEGORY_FIELD.get(s["category"] or "")
        if not key:
            continue
        if key == "tools" and FRAMEWORK_HINTS.search(name):
            key = "frameworks"
        elif key == "tools" and PLATFORM_HINTS.search(name):
            key = "platforms"
        if any(_same(name, x) for x in view.get(key) or []):
            continue
        adds[key].append({"value": name, "uncertain": not s["evidence_line"], "evidence": s["evidence_line"],
                          "proficiency": s["proficiency"]})
    for d in ex.get("domains") or []:
        if d and not any(_same(d, x) for x in view.get("domains") or []):
            hit = next((i for i, t in enumerate(lines, 1) if d.lower() in t.lower()), None)
            adds["domains"].append({"value": d, "uncertain": hit is None,
                                    "evidence": lines[hit - 1].strip()[:300] if hit else None})
    for key, items in adds.items():
        if items:
            fields.append({"key": key, "section": "technical", "current": view.get(key) or [], "suggested": items,
                           "status": "add", "uncertain": any(i["uncertain"] for i in items), "evidence": None})

    def item_list(key: str, section: str, raw: list[dict], title_key: str, existing_key: str, words_of):
        have = {str(x.get(existing_key) or "").strip().lower() for x in view.get(key) or [] if isinstance(x, dict)}
        items = []
        for it in raw or []:
            title = (it.get(title_key) or "").strip()
            if not title or title.lower() in have:
                continue
            evidence, ok = _evidence(lines, it.get("line"), *words_of(it))
            clean = {k: v for k, v in it.items() if k != "line"}
            items.append({"value": clean, "uncertain": not ok, "evidence": evidence})
        if items:
            fields.append({"key": key, "section": section, "current": view.get(key) or [], "suggested": items,
                           "status": "add", "uncertain": any(i["uncertain"] for i in items), "evidence": None})

    item_list("projects", "professional", ex.get("projects"), "title", "title", lambda i: (i.get("title"),))
    item_list("internships", "professional", ex.get("internships"), "organization", "organization",
              lambda i: (i.get("organization"), i.get("role")))
    item_list("experience", "professional", ex.get("experience"), "organization", "organization",
              lambda i: (i.get("organization"), i.get("role")))
    item_list("certifications", "professional", ex.get("certifications"), "name", "name", lambda i: (i.get("name"),))
    item_list("hackathons", "professional", ex.get("hackathons"), "name", "name", lambda i: (i.get("name"),))
    ach_have = {a.lower() for a in view.get("achievements") or []}
    ach = []
    for a in ex.get("achievements") or []:
        t = (a.get("text") or "").strip()
        if t and t.lower() not in ach_have:
            evidence, ok = _evidence(lines, a.get("line"), t)
            ach.append({"value": t, "uncertain": not ok, "evidence": evidence})
    if ach:
        fields.append({"key": "achievements", "section": "professional", "current": view.get("achievements") or [],
                       "suggested": ach, "status": "add", "uncertain": any(i["uncertain"] for i in ach), "evidence": None})
    roles = [r for r in ex.get("target_roles") or [] if r and not any(_same(r, x) for x in view.get("preferred_roles") or [])]
    if roles:
        fields.append({"key": "preferred_roles", "section": "career", "current": view.get("preferred_roles") or [],
                       "suggested": [{"value": r, "uncertain": False, "evidence": None} for r in roles],
                       "status": "add", "uncertain": False, "evidence": None})
    missing = [k for k in ("phone", "cgpa", "grad_year", "projects", "internships", "certifications")
               if not view.get(k) and not any(f["key"] == k for f in fields)]
    return {"resume_id": str(resume.id), "resume_label": resume.label,
            "ai_source": (resume.parsed or {}).get("ai_source"),
            "fields": fields, "not_found": missing}
