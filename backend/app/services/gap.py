"""Skill-gap engine: the student's skills against one role's requirements, computed in code.

For a role, every required skill lands in exactly one group:
  possessed   on the resume with evidence of use (level strong or intermediate)
  partial     on the resume with weak evidence (only listed / mentioned), declared in the profile without resume
              evidence, or not listed but a transferable skill covers part of it (semantic.transferable)
  missing     must-have and not covered at all            -> "missing essential"
  optional    nice-to-have and not covered at all
Plus project requirements (the role's signals the student does not show yet: portfolio, internship, certificate ...)
and learning priorities (ordered: missing must-haves by weight, weak must-haves, high-weight optional skills).

Skill compatibility (0-100) = weighted coverage, must-haves count double; possessed 1.0, partial 0.5,
transferable 0.4, missing 0. Estimated learning time per skill comes from its category (EST_HOURS), halved when
partially there; weeks = hours / the student's weekly hours (default 10).

The AI (task `skill_gap`) only writes the explanation, the strategy and project ideas, in the student's language, from
these groups; it can not move a skill between groups or change a number.
"""
from __future__ import annotations

import math
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import AppError
from ..llm import gateway
from ..models import (
    ResumeScore, ResumeSkill, Roadmap, Role, RoleSkill, SkillGapAnalysis, SkillTaxonomy, StudentProfile, User,
)
from ..scoring import rubric_fallback as rf
from ..scoring.levels import level_of
from . import resumes as resume_svc
from .semantic import TRANSFER_CREDIT, transferable

EST_HOURS = {"language": 40, "tool": 20, "domain": 30, "soft": 10, "exam": 40}
DEFAULT_HOURS = 25
PARTIAL_CREDIT = 0.5


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9+#]", "", (s or "").lower())


def student_skills(db: Session, user: User) -> dict:
    """Resume skills (with level/evidence) and profile-declared skill names."""
    from .profile import declared_skill_names
    resume = resume_svc.current_resume(db, user.id)
    have: dict[str, dict] = {}
    if resume:
        for rs, s in db.execute(select(ResumeSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                                .where(ResumeSkill.resume_id == resume.id)).all():
            have[str(s.id)] = {"name_en": s.name_en, "level": rs.level, "evidence_line": rs.evidence_line,
                               "category": s.category}
    prof = db.get(StudentProfile, user.id)
    declared = declared_skill_names(prof)
    return {"resume": resume, "have": have, "declared": {_norm(d): d for d in declared}, "profile": prof}


def _hours_per_week(db: Session, user: User) -> int:
    rm = db.execute(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc()).limit(1)
                    ).scalar_one_or_none()
    return int((rm.gaps or {}).get("hours_per_week") or 10) if rm else 10


def _signals(role: Role, resume, prof: StudentProfile | None) -> list[dict]:
    """Role signals (portfolio link, projects, internship, certificate ...) and whether the student shows them,
    from the resume text and sections or the profile."""
    text = (resume.raw_text or "").lower() if resume else ""
    sections = set(((resume.parsed or {}).get("sections") or {}).keys()) if resume else set()
    d = (prof.details if prof else None) or {}
    profile_has = {"projects": bool(d.get("projects")), "internship": bool(d.get("internships") or d.get("experience")),
                   "certification": bool(d.get("certifications"))}
    out = []
    for sig in (role.config or {}).get("signals", []):
        ok = bool(sig.get("section") and sig["section"] in sections)
        if not ok and sig.get("any"):
            ok = any(a.lower() in text for a in sig["any"] if a)
        ok = ok or profile_has.get(sig["key"], False)
        out.append({"key": sig["key"], "ok": ok, "label_en": sig.get("label_en", sig["key"]),
                    "label_as": sig.get("label_as", sig["key"])})
    return out


def compute_gap(db: Session, user: User, role: Role, *, score: ResumeScore | None = None, info: dict | None = None,
                hours_per_week: int | None = None) -> dict:
    info = info or student_skills(db, user)
    have, declared = info["have"], info["declared"]
    evidence = ((score.components or {}).get("_meta") or {}).get("rubric_evidence", {}) if score else {}
    rows = db.execute(select(RoleSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)
                      .where(RoleSkill.role_id == role.id).order_by(RoleSkill.weight.desc())).all()
    missing_ids = [str(s.id) for _, s in rows if str(s.id) not in have and _norm(s.name_en) not in declared]
    transfer = transferable(db, list(have.keys()), missing_ids)
    groups: dict[str, list[dict]] = {"possessed": [], "partial": [], "missing": [], "optional": []}
    total_w = got_w = 0.0
    hpw = hours_per_week or _hours_per_week(db, user)
    for rs, s in rows:
        sid, w, must = str(s.id), float(rs.weight), bool(rs.must_have)
        ww = w * (2.0 if must else 1.0)
        total_w += ww
        base = {"skill_id": sid, "name_en": s.name_en, "name_as": s.name_as, "category": s.category,
                "must_have": must, "weight": w}
        hours = EST_HOURS.get(s.category or "", DEFAULT_HOURS)
        if sid in have:
            h = have[sid]
            # evidence 0-5: the score's rubric when the role was scored, else the same heuristic the rubric falls
            # back to, applied to the skill's evidence line (so levels agree with the score's skill levels)
            e = evidence.get(sid) if score and sid in evidence else rf.evidence_score(h.get("evidence_line"))
            lvl = level_of("confirmed", e, h.get("level"))
            if lvl in ("strong", "intermediate"):
                got_w += ww
                groups["possessed"].append({**base, "level": lvl, "evidence_line": h.get("evidence_line")})
            else:
                got_w += ww * PARTIAL_CREDIT
                groups["partial"].append({**base, "level": "beginner", "why": "weak_evidence",
                                          "evidence_line": h.get("evidence_line"), "hours": round(hours * 0.5)})
        elif _norm(s.name_en) in declared:
            got_w += ww * PARTIAL_CREDIT
            groups["partial"].append({**base, "level": "beginner", "why": "declared_only", "evidence_line": None,
                                      "hours": round(hours * 0.5)})
        elif sid in transfer:
            t = transfer[sid]
            got_w += ww * TRANSFER_CREDIT
            groups["partial"].append({**base, "level": "transferable", "why": "transferable", "via": t["via"],
                                      "transfer_source": t["source"], "hours": round(hours * (1 - t["strength"] / 2))})
        else:
            groups["missing" if must else "optional"].append({**base, "level": "missing", "hours": hours})
    compat = round(100.0 * got_w / total_w, 1) if total_w else 0.0

    # Learning priorities: what to do first, and why.
    pri = []
    for m in groups["missing"]:
        pri.append({**m, "priority": "high", "reason": "missing_must_have"})
    for p in groups["partial"]:
        if p["must_have"]:
            pri.append({**p, "priority": "high" if p["why"] == "transferable" else "medium",
                        "reason": "strengthen_must_have"})
    for o in groups["optional"]:
        pri.append({**o, "priority": "medium" if o["weight"] >= 0.6 else "low", "reason": "optional_skill"})
    for p in groups["partial"]:
        if not p["must_have"]:
            pri.append({**p, "priority": "low", "reason": "strengthen_optional"})
    order = {"high": 0, "medium": 1, "low": 2}
    pri.sort(key=lambda x: (order[x["priority"]], -x["weight"] * (2 if x["must_have"] else 1), x["name_en"]))
    signals = _signals(role, info.get("resume"), info.get("profile"))
    essential_hours = sum(x.get("hours", 0) for x in pri if x["priority"] in ("high", "medium"))
    all_hours = sum(x.get("hours", 0) for x in pri)
    weeks = math.ceil(essential_hours / max(1, hpw)) if essential_hours else 0
    return {
        "role": {"id": str(role.id), "title_en": role.title_en, "title_as": role.title_as, "family": role.role_family},
        "groups": groups,
        "counts": {k: len(v) for k, v in groups.items()},
        "skill_compatibility": compat,
        "project_requirements": [s for s in signals if not s["ok"]],
        "signals_met": [s for s in signals if s["ok"]],
        "priorities": [{k: x.get(k) for k in ("skill_id", "name_en", "name_as", "priority", "reason", "must_have",
                                             "hours", "via", "category")} for x in pri[:12]],
        "estimate": {"hours_per_week": hpw, "essential_hours": essential_hours, "all_hours": all_hours,
                     "weeks_to_ready": weeks + (2 if weeks else 0)},   # + 2 weeks: portfolio and interview practice
        "method": {"possessed": 1.0, "partial": PARTIAL_CREDIT, "transferable": TRANSFER_CREDIT,
                   "must_have_multiplier": 2.0},
    }


def _latest_score(db: Session, resume, role_id) -> ResumeScore | None:
    if not resume:
        return None
    return db.execute(select(ResumeScore).where(ResumeScore.resume_id == resume.id, ResumeScore.role_id == role_id)
                      .order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()


def _ai_inputs(gap: dict, prof: StudentProfile | None, lang: str) -> dict:
    d = (prof.details if prof else None) or {}
    g = gap["groups"]
    return {
        "role": gap["role"]["title_en"],
        "student": {"degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
                    "semester": prof.current_semester if prof else None, "grad_year": prof.grad_year if prof else None,
                    "projects": [p.get("title") for p in d.get("projects") or []][:5],
                    "internships": [i.get("organization") for i in d.get("internships") or []][:3],
                    "interests": (prof.interests or [])[:6] if prof else []},
        "possessed": [x["name_en"] for x in g["possessed"]],
        "partial": [{"skill": x["name_en"], "why": x["why"], "via": x.get("via"), "must_have": x["must_have"]}
                    for x in g["partial"]],
        "missing_essential": [x["name_en"] for x in g["missing"]],
        "optional": [x["name_en"] for x in g["optional"]][:6],
        "priorities": [x["name_en"] for x in gap["priorities"][:6]],
        "project_requirements": [x["label_as" if lang == "as" else "label_en"] for x in gap["project_requirements"]],
        "skill_compatibility": gap["skill_compatibility"],
        "weeks_to_ready": gap["estimate"]["weeks_to_ready"],
        "hours_per_week": gap["estimate"]["hours_per_week"],
    }


def analyse(db: Session, user: User, role_id: uuid.UUID, lang: str, *, refresh: bool = False) -> dict:
    role = db.get(Role, role_id)
    if not role:
        raise AppError("not_found", detail="role")
    info = student_skills(db, user)
    if not info["resume"] and not info["declared"]:
        raise AppError("no_resume")
    score = _latest_score(db, info["resume"], role.id)
    if not refresh:
        prev = db.execute(select(SkillGapAnalysis).where(SkillGapAnalysis.user_id == user.id,
                                                          SkillGapAnalysis.role_id == role.id,
                                                          SkillGapAnalysis.lang == lang)
                          .order_by(SkillGapAnalysis.created_at.desc()).limit(1)).scalar_one_or_none()
        fresh = compute_gap(db, user, role, score=score, info=info)
        if prev and prev.data.get("fingerprint") == _fingerprint(fresh):
            return view(prev)
    gap = compute_gap(db, user, role, score=score, info=info)
    res = gateway.generate("skill_gap", _ai_inputs(gap, info["profile"], lang), lang, user_id=str(user.id))
    out = res.output if isinstance(res.output, dict) else {}
    allowed = {_norm(x["name_en"]) for k in ("partial", "missing", "optional", "possessed") for x in gap["groups"][k]}
    strategy = [s for s in out.get("strategy", []) if _norm(s.get("skill", "")) in allowed][:8]
    data = {**gap, "fingerprint": _fingerprint(gap),
            "ai": {"summary": out.get("summary", ""), "strategy": strategy, "projects": out.get("projects", [])[:4],
                   "source": gateway.public_source(res.source), "error": _public_error(res.error),
                   "drift_flag": res.drift_flag}}
    row = SkillGapAnalysis(user_id=user.id, role_id=role.id, score_id=score.id if score else None, lang=lang, data=data)
    db.add(row)
    db.commit()
    return view(row)


def _fingerprint(gap: dict) -> str:
    """Changes when the student's skills, role requirements or signals change (then the analysis is redone)."""
    import hashlib
    import json
    key = {k: sorted(x["skill_id"] + ":" + x.get("level", "") for x in v) for k, v in gap["groups"].items()}
    key["signals"] = sorted(s["key"] for s in gap["project_requirements"])
    key["hpw"] = gap["estimate"]["hours_per_week"]
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]


def _public_error(err: str | None) -> str | None:
    """A short, non-sensitive reason for an AI failure, shown to the student instead of a pretend AI answer."""
    if not err:
        return None
    e = err.lower()
    if "429" in e or "quota" in e or "rate" in e:
        return "rate_limited"
    if "timed out" in e or "timeout" in e:
        return "timeout"
    if "json" in e or "validation" in e or "field required" in e:
        return "invalid_answer"
    return "unavailable"


def view(row: SkillGapAnalysis) -> dict:
    return {"id": str(row.id), "role_id": str(row.role_id), "lang": row.lang,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            **{k: v for k, v in row.data.items() if k != "fingerprint"}}


def latest_for(db: Session, user: User, role_id) -> SkillGapAnalysis | None:
    return db.execute(select(SkillGapAnalysis).where(SkillGapAnalysis.user_id == user.id,
                                                      SkillGapAnalysis.role_id == role_id)
                      .order_by(SkillGapAnalysis.created_at.desc()).limit(1)).scalar_one_or_none()
