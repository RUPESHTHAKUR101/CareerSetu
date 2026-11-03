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


# ── Careers browse, detail and compare ─────────────────────────────────────
def role_detail(db: Session, role: Role, lang: str) -> dict:
    from ..models import Job
    from .market import latest_snapshot, snapshot_view
    rows = db.execute(select(RoleSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)
                      .where(RoleSkill.role_id == role.id).order_by(RoleSkill.weight.desc())).all()
    cfg = role.config or {}
    snap = snapshot_view(latest_snapshot(db, role.id), lang)
    share = {s["skill"]: s["share"] for s in (snap or {}).get("skills", [])}
    resources, seen = [], set()
    for _, sk in rows:
        for r in sk.resources or []:
            if r["url"] not in seen:
                seen.add(r["url"])
                resources.append({"title": r["title"], "url": r["url"], "skill": sk.name_en})
    jobs = db.execute(select(Job.id).where(Job.role_id == role.id, Job.is_live.is_(True))).all()
    return {
        "id": str(role.id), "title": role.title_as if lang == "as" else role.title_en, "title_en": role.title_en,
        "title_as": role.title_as, "role_family": role.role_family, "weeks": int(cfg.get("weeks", 8)),
        "notes": cfg.get("notes_as" if lang == "as" else "notes_en", ""),
        "signals": [s.get("label_as" if lang == "as" else "label_en", s["key"]) for s in cfg.get("signals", [])],
        "skills": [{"skill_id": str(sk.id), "name_en": sk.name_en, "name_as": sk.name_as, "category": sk.category,
                    "weight": float(rs.weight), "must_have": rs.must_have, "demand_share": share.get(sk.name_en)}
                   for rs, sk in rows],
        "resources": resources[:8],
        "market": snap, "open_jobs": len(jobs),
    }


def list_careers(db: Session, lang: str) -> list[dict]:
    from .market import latest_snapshot
    out = []
    for r in db.execute(select(Role).order_by(Role.title_en)).scalars():
        d = role_detail(db, r, lang)
        snap = latest_snapshot(db, r.id)
        out.append({k: d[k] for k in ("id", "title", "title_en", "title_as", "role_family", "weeks", "notes", "open_jobs")}
                   | {"must_have": [s["name_en"] for s in d["skills"] if s["must_have"]][:5],
                      "rising": [x["skill"] for x in (d["market"] or {}).get("rising", [])][:3],
                      "n_postings": snap.sample_size if snap else None, "is_sample": snap.is_sample if snap else None})
    return out


def compare(db: Session, ids: list, lang: str) -> dict:
    roles = [db.get(Role, i) for i in ids]
    details = [role_detail(db, r, lang) for r in roles if r]
    names = []
    for d in details:
        for s in d["skills"]:
            if s["name_en"] not in names:
                names.append(s["name_en"])
    matrix = [{"skill": n, "roles": [next(({"must_have": s["must_have"], "weight": s["weight"]} for s in d["skills"]
                                           if s["name_en"] == n), None) for d in details]} for n in names]
    matrix.sort(key=lambda m: (-sum(1 for x in m["roles"] if x), -max((x["weight"] for x in m["roles"] if x), default=0)))
    return {"roles": details, "matrix": matrix, "shared": [m["skill"] for m in matrix if all(m["roles"])]}
