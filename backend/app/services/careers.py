"""Career recommendations: rank every role for this student, then explain the best ones.

fit = 0.70 x skill compatibility + 0.30 x semantic similarity, both 0-100, computed in code:
* skill compatibility (services/gap.py): weighted coverage of the role's skills, must-haves double; a skill with
  resume evidence counts 1.0, a weakly evidenced or profile-only skill 0.5, a transferable related skill 0.4.
* semantic similarity: multilingual-e5 cosine between the student (skills, degree, projects, interests, preferred
  roles, bio) and the role (title, notes, skills), 0.70-0.90 stretched to 0-100.
For the top roles the model (task `career_advice`) writes why the path fits, what the student has and lacks, what to
learn next, projects, roles to search for and a timeline - from the computed gap only. The result is stored
(career_recommendations) so the dashboard and counsellor can use it.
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


def recommend(db: Session, user: User, lang: str, limit: int = 5, *, refresh: bool = True) -> dict:
    from ..models import CareerRecommendation
    from . import gap as gap_svc
    if not refresh:
        prev = db.execute(select(CareerRecommendation).where(CareerRecommendation.user_id == user.id,
                                                              CareerRecommendation.lang == lang)
                          .order_by(CareerRecommendation.created_at.desc()).limit(1)).scalar_one_or_none()
        if prev:
            return prev.data | {"id": str(prev.id), "created_at": prev.created_at.isoformat()}
    prof = db.get(StudentProfile, user.id)
    info = gap_svc.student_skills(db, user)
    have = set(info["have"].keys())
    names = sorted(v["name_en"] for v in info["have"].values())
    d = (prof.details if prof else None) or {}
    roles = list(db.execute(select(Role)).scalars())
    rs = db.execute(select(RoleSkill.role_id, RoleSkill.skill_id, SkillTaxonomy.name_en, RoleSkill.weight, RoleSkill.must_have)
                    .join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)).all()
    by_role: dict = {}
    for rid, sid, name, w, must in rs:
        by_role.setdefault(rid, []).append((sid, name, w, must))

    student_text = ". ".join(filter(None, [
        ", ".join(names + list(info["declared"].values())), prof.degree if prof else None, prof.branch if prof else None,
        ", ".join(p.get("title", "") for p in d.get("projects") or []),
        ", ".join(d.get("domains") or []), ", ".join(d.get("preferred_roles") or []),
        ", ".join(prof.interests or []) if prof else None, (prof.bio_text or "")[:400] if prof else None])) or "graduate"
    svec = embed_one(student_text, "query")
    hpw = gap_svc._hours_per_week(db, user)

    ranked = []
    for r in roles:
        skills = by_role.get(r.id, [])
        gap = gap_svc.compute_gap(db, user, r, info=info, hours_per_week=hpw)
        ov, matched, missing = overlap(have, skills)
        rtext = f"{r.title_en}. {(r.config or {}).get('notes_en', '')}. Skills: {', '.join(s[1] for s in skills)}"
        sem = max(0.0, _cos(svec, _role_vec(rtext)))
        # e5 cosine similarities sit roughly in 0.70-0.90; stretch that band to 0-100 so it can separate roles.
        sem100 = max(0.0, min(100.0, (sem - 0.70) / 0.20 * 100.0))
        fit = _round2(OVERLAP_W * gap["skill_compatibility"] + SEMANTIC_W * sem100)
        g = gap["groups"]
        ranked.append({"id": str(r.id), "title": r.title_as if lang == "as" else r.title_en, "title_en": r.title_en,
                       "title_alt": r.title_en if lang == "as" else r.title_as, "role_family": r.role_family,
                       "fit": fit, "skill_overlap": _round2(ov), "skill_compatibility": gap["skill_compatibility"],
                       "semantic": _round2(sem100),
                       "matched_skills": [x["name_en"] for x in g["possessed"]][:6] or matched[:6],
                       "partial_skills": [{"name": x["name_en"], "why": x["why"], "via": x.get("via")} for x in g["partial"]][:6],
                       "missing_must_have": [x["name_en"] for x in g["missing"]][:5],
                       "priorities": [x["name_en"] for x in gap["priorities"]][:5],
                       "weeks_to_ready": gap["estimate"]["weeks_to_ready"], "hours_per_week": hpw,
                       "notes": (r.config or {}).get("notes_as" if lang == "as" else "notes_en", "")})
    ranked.sort(key=lambda x: (-x["fit"], x["title_en"]))
    top = ranked[:limit]
    source, ai_error = None, None
    if top and (have or info["declared"]):
        res = gateway.generate("career_advice", {
            "student": {"skills": names[:25], "declared_skills": list(info["declared"].values())[:15],
                        "degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
                        "semester": prof.current_semester if prof else None,
                        "grad_year": prof.grad_year if prof else None,
                        "cgpa": f"{float(prof.cgpa)}/{float(prof.cgpa_scale or 10)}" if prof and prof.cgpa is not None else None,
                        "projects": [p.get("title") for p in d.get("projects") or []][:5],
                        "internships": [p.get("organization") for p in d.get("internships") or []][:3],
                        "certifications": [p.get("name") for p in d.get("certifications") or []][:5],
                        "interests": (prof.interests or []) if prof else [],
                        "preferred_roles": d.get("preferred_roles") or [], "job_type": prof.job_type if prof else None},
            "roles": [{"id": x["id"], "title": x["title"], "fit": x["fit"], "skill_compatibility": x["skill_compatibility"],
                       "have": x["matched_skills"], "partial": [p["name"] for p in x["partial_skills"]],
                       "missing_essential": x["missing_must_have"], "priorities": x["priorities"],
                       "weeks_to_ready": x["weeks_to_ready"], "hours_per_week": hpw, "notes": x["notes"]} for x in top],
        }, lang, user_id=str(user.id))
        source = gateway.public_source(res.source)
        ai_error = res.error[:200] if res.error else None
        valid = {x["id"]: x for x in top}
        advice = {r["id"]: r for r in (res.output or {}).get("roles", []) if r.get("id") in valid}
        for x in top:
            a = advice.get(x["id"], {})
            allowed = set(x["priorities"])
            x["advice"] = {"why": a.get("why", ""), "have": a.get("have", ""), "missing": a.get("missing", ""),
                           "learn_next": [s for s in a.get("learn_next", []) if s in allowed][:4] or x["priorities"][:3],
                           "projects": a.get("projects", [])[:3], "target_roles": a.get("target_roles", [])[:4],
                           "timeline": a.get("timeline", "")}
            x["reason"] = x["advice"]["why"]
    data = {"roles": top, "others": [{k: x[k] for k in ("id", "title", "fit")} for x in ranked[limit:]],
            "skills_confirmed": len(have), "source": source, "ai_error": ai_error,
            "method": {"overlap_weight": OVERLAP_W, "semantic_weight": SEMANTIC_W}}
    if top:
        row = CareerRecommendation(user_id=user.id, lang=lang, data=data)
        db.add(row)
        db.commit()
        return data | {"id": str(row.id), "created_at": row.created_at.isoformat() if row.created_at else None}
    return data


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
