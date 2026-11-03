"""Explore careers (PS-02 "career recommendations"): rank every role for this student, separate from scoring one role.

fit = 0.70 x weighted skill overlap (must-haves count double) + 0.30 x semantic similarity between the student
(confirmed skills, degree, interests, bio) and the role (title, notes, skills), both 0-100, computed in code.
The language model only writes the one-line reason per role, in the student's language.
"""
from __future__ import annotations

from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..llm import gateway
from ..models import ResumeSkill, Role, RoleSkill, SkillTaxonomy, StudentProfile, User
from ..scoring.engine import _round2
from . import resumes as resume_svc
from .embeddings import embed, embed_one

OVERLAP_W, SEMANTIC_W = 0.70, 0.30


def _cos(a, b) -> float:
    num = sum(x * y for x, y in zip(a, b))
    da = sum(x * x for x in a) ** 0.5
    db = sum(y * y for y in b) ** 0.5
    return num / (da * db) if da and db else 0.0


@lru_cache(maxsize=64)
def _role_vec(text: str) -> tuple:
    return tuple(embed([text], "passage")[0])


def overlap(have: set, skills: list[tuple]) -> tuple[float, list[str], list[str]]:
    """skills: (skill_id, name_en, weight, must_have). Must-haves count double. Returns 0-100, matched, missing must."""
    total = got = 0.0
    matched, missing_must = [], []
    for sid, name, w, must in skills:
        ww = float(w) * (2.0 if must else 1.0)
        total += ww
        if sid in have:
            got += ww
            matched.append(name)
        elif must:
            missing_must.append(name)
    return (100.0 * got / total if total else 0.0), matched, missing_must


def recommend(db: Session, user: User, lang: str, limit: int = 5) -> dict:
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    have: set = set()
    names: list[str] = []
    if resume:
        rows = db.execute(select(ResumeSkill.skill_id, SkillTaxonomy.name_en).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                          .where(ResumeSkill.resume_id == resume.id)).all()
        have = {r[0] for r in rows}
        names = sorted(r[1] for r in rows)
    roles = list(db.execute(select(Role)).scalars())
    rs = db.execute(select(RoleSkill.role_id, RoleSkill.skill_id, SkillTaxonomy.name_en, RoleSkill.weight, RoleSkill.must_have)
                    .join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)).all()
    by_role: dict = {}
    for rid, sid, name, w, must in rs:
        by_role.setdefault(rid, []).append((sid, name, w, must))

    student_text = ". ".join(filter(None, [
        ", ".join(names), prof.degree if prof else None, prof.branch if prof else None,
        ", ".join(prof.interests or []) if prof else None, (prof.bio_text or "")[:400] if prof else None])) or "graduate"
    svec = embed_one(student_text, "query")

    ranked = []
    for r in roles:
        skills = by_role.get(r.id, [])
        ov, matched, missing = overlap(have, skills)
        rtext = f"{r.title_en}. {(r.config or {}).get('notes_en', '')}. Skills: {', '.join(s[1] for s in skills)}"
        sem = max(0.0, _cos(svec, _role_vec(rtext)))
        # e5 cosine similarities sit roughly in 0.70-0.90; stretch that band to 0-100 so it can separate roles.
        sem100 = max(0.0, min(100.0, (sem - 0.70) / 0.20 * 100.0))
        fit = _round2(OVERLAP_W * ov + SEMANTIC_W * sem100)
        ranked.append({"id": str(r.id), "title": r.title_as if lang == "as" else r.title_en, "title_en": r.title_en,
                       "title_alt": r.title_en if lang == "as" else r.title_as, "role_family": r.role_family,
                       "fit": fit, "skill_overlap": _round2(ov), "semantic": _round2(sem100),
                       "matched_skills": matched[:6], "missing_must_have": missing[:4],
                       "notes": (r.config or {}).get("notes_as" if lang == "as" else "notes_en", "")})
    ranked.sort(key=lambda x: (-x["fit"], x["title_en"]))
    top = ranked[:limit]
    source = None
    if top and have:
        res = gateway.generate("career_reasons", {
            "student": {"skills": names[:25], "degree": prof.degree if prof else None,
                        "branch": prof.branch if prof else None, "interests": (prof.interests or []) if prof else []},
            "roles": [{k: x[k] for k in ("id", "title", "fit", "matched_skills", "missing_must_have", "notes")} for x in top],
        }, lang, user_id=str(user.id))
        source = gateway.public_source(res.source)
        valid = {x["id"] for x in top}
        reasons = {r["id"]: r["reason"] for r in (res.output or {}).get("reasons", []) if r.get("id") in valid}
        for x in top:
            x["reason"] = reasons.get(x["id"], "")
    return {"roles": top, "others": [{k: x[k] for k in ("id", "title", "fit")} for x in ranked[limit:]],
            "skills_confirmed": len(have), "source": source,
            "method": {"overlap_weight": OVERLAP_W, "semantic_weight": SEMANTIC_W}}
