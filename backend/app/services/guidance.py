"""Roadmap and counsellor (module M9)."""
from __future__ import annotations

import math
import uuid
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import AppError
from ..llm import gateway
from ..llm.language import input_kind, output_lang
from ..models import (
    ChatMessage, ChatSession, ResumeScore, Roadmap, Role, RoleSkill, SkillTaxonomy, StudentProfile, User,
)
from ..translit.service import transliterate_sentence
from . import resumes as resume_svc
from .scoring_service import create_score, score_view


# ── Roadmap ─────────────────────────────────────────────────────────────────
def _resources(db: Session, skill_ids: list[str]) -> dict[str, list]:
    if not skill_ids:
        return {}
    rows = db.execute(select(SkillTaxonomy).where(SkillTaxonomy.id.in_([uuid.UUID(s) for s in skill_ids]))).scalars()
    return {str(r.id): list(r.resources or []) for r in rows}


PACES = (5, 10, 15, 20)        # hours per week the student can give
BASE_PACE = 10                 # a role's configured week count assumes about 10 hours a week


def weeks_for_pace(base_weeks: int, hours_per_week: int | None) -> int:
    """More hours a week, fewer weeks (and the reverse), always 4 to 12 weeks."""
    pace = hours_per_week or BASE_PACE
    return max(4, min(12, round(base_weeks * BASE_PACE / pace)))


PHASE_KEYS = ("foundation", "core_skills", "practice", "portfolio", "interview", "placement")


def plan_phases(gap: dict, hours_per_week: int) -> list[dict]:
    """Assign the gap's skills to phases and size each phase in weeks from the estimated learning hours (code, not AI).

    foundation   missing/weak must-haves that are fundamentals (programming languages, core domains)
    core_skills  the other missing essentials and transferable / weak must-haves
    practice     applied work on the core skills, plus up to 3 useful optional skills
    portfolio    1-2 projects (about 20 h), interview (about 12 h), placement (about 6 h)
    """
    g = gap["groups"]
    must_gap = [x for x in g["missing"]] + [x for x in g["partial"] if x["must_have"]]
    foundation = [x for x in must_gap if x.get("category") == "language"]
    core = [x for x in must_gap if x not in foundation]
    optional = sorted(g["optional"], key=lambda x: -x["weight"])[:3] + [x for x in g["partial"] if not x["must_have"]][:2]
    hpw = max(1, hours_per_week)

    def weeks(items, extra=0.0, minimum=1):
        h = sum(x.get("hours", 25) for x in items) + extra
        return max(minimum, math.ceil(h / hpw)) if (items or extra) else 0

    names = lambda items: [x["name_en"] for x in items]          # noqa: E731
    phases = [
        {"key": "foundation", "skills": names(foundation), "duration_weeks": weeks(foundation)},
        {"key": "core_skills", "skills": names(core), "duration_weeks": weeks(core)},
        # applied work: about 4 h per new skill plus half the time of the optional skills, at most 40 h
        {"key": "practice", "skills": names(core + foundation)[:4] + names(optional),
         "duration_weeks": weeks([], extra=min(40.0, 4.0 * len(core + foundation)
                                               + 0.5 * sum(x.get("hours", 25) for x in optional)))},
        {"key": "portfolio", "skills": names(must_gap)[:4] + [x["name_en"] for x in g["possessed"]][:3],
         "duration_weeks": weeks([], extra=20, minimum=1)},
        {"key": "interview", "skills": [], "duration_weeks": weeks([], extra=12)},
        {"key": "placement", "skills": [], "duration_weeks": weeks([], extra=6)},
    ]
    for i, ph in enumerate(phases, 1):
        ph["phase"] = i
        if ph["key"] in ("foundation", "core_skills") and not ph["skills"]:
            ph["duration_weeks"] = 1      # nothing new to learn here: one week to revise and deepen what is there
    return phases


def create_roadmap(db: Session, user: User, role_id: uuid.UUID, lang: str, score_id: uuid.UUID | None = None,
                   hours_per_week: int | None = None) -> Roadmap:
    """A six-phase roadmap (foundation -> placement) built from the student's skill gap for the role."""
    from . import gap as gap_svc
    role = db.get(Role, role_id)
    if not role:
        raise AppError("not_found", detail="role")
    score = db.get(ResumeScore, score_id) if score_id else None
    resume = resume_svc.current_resume(db, user.id)
    if score is None and resume:
        score = db.execute(select(ResumeScore).where(ResumeScore.resume_id == resume.id, ResumeScore.role_id == role.id)
                           .order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
        if score is None:
            score = create_score(db, user, role.id, lang)
    info = gap_svc.student_skills(db, user)
    if not info["resume"] and not info["declared"]:
        raise AppError("no_resume")
    hpw = hours_per_week or BASE_PACE
    gap = gap_svc.compute_gap(db, user, role, score=score, info=info, hours_per_week=hpw)
    phases = plan_phases(gap, hpw)
    skill_names = {n for ph in phases for n in ph["skills"]}
    rows = db.execute(select(SkillTaxonomy).where(SkillTaxonomy.name_en.in_(list(skill_names)))).scalars() if skill_names else []
    resources = {r.name_en: [{"title": x["title"], "url": x["url"]} for x in (r.resources or [])][:3] for r in rows}
    prof = info["profile"]
    d = (prof.details if prof else None) or {}
    g = gap["groups"]
    inputs = {
        "role": role.title_en,
        "student": {"degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
                    "semester": prof.current_semester if prof else None, "grad_year": prof.grad_year if prof else None,
                    "skills": [x["name_en"] for x in g["possessed"]] + [x["name_en"] for x in g["partial"] if x["why"] != "transferable"],
                    "projects": [x.get("title") for x in d.get("projects") or []][:5],
                    "internships": [x.get("organization") for x in d.get("internships") or []][:3]},
        "gaps": {"missing_essential": [x["name_en"] for x in g["missing"]],
                 "partial": [{"skill": x["name_en"], "why": x["why"], "via": x.get("via")} for x in g["partial"]],
                 "optional": [x["name_en"] for x in g["optional"]][:5]},
        "strengths": [x["name_en"] for x in g["possessed"]],
        "project_requirements": [x["label_en"] for x in gap["project_requirements"]],
        "phases": [{k: ph[k] for k in ("phase", "key", "skills", "duration_weeks")} for ph in phases],
        "hours_per_week": hpw,
        "total_weeks": sum(ph["duration_weeks"] for ph in phases),
        "resources": {k: v for k, v in resources.items() if v},
    }
    out = gateway.generate("roadmap", inputs, lang, user_id=str(user.id))
    plan = out.output if isinstance(out.output, dict) else {}
    allowed = {r["url"] for v in resources.values() for r in v}
    by_key = {ph.get("key"): ph for ph in plan.get("phases", [])}
    by_num = {int(ph.get("phase", 0)): ph for ph in plan.get("phases", [])}
    plan_out = []
    for ph in phases:
        ai = by_key.get(ph["key"]) or by_num.get(ph["phase"]) or {}
        links = [r for r in ai.get("resources", []) if r.get("url") in allowed]          # no invented links
        if not links:
            links = [r for sk in ph["skills"] for r in resources.get(sk, [])][:4]
        tasks = [t for t in ai.get("tasks", []) if t][:8]
        if not tasks:
            fb = gateway.fallbacks.roadmap({**inputs, "phases": [ph]}, lang)["phases"][0]
            tasks = fb["tasks"]
        plan_out.append({
            "week": ph["phase"], "phase": ph["phase"], "key": ph["key"], "focus": ai.get("title") or ph["key"],
            "duration_weeks": ph["duration_weeks"], "skills": ph["skills"],
            "objectives": ai.get("objectives", [])[:6], "topics": ai.get("topics", [])[:10] or ph["skills"],
            "exercises": ai.get("exercises", [])[:6], "projects": ai.get("projects", [])[:3],
            "goals": tasks, "outcomes": ai.get("outcomes", [])[:4],
            "outcome": "; ".join(ai.get("outcomes", [])[:2]), "resources": links,
        })
    gaps = {
        "must_have": [{"skill_id": x["skill_id"], "skill": x["name_en"], "skill_as": x.get("name_as"),
                       "resources": resources.get(x["name_en"], [])} for x in g["missing"]],
        "nice_to_have": [{"skill_id": x["skill_id"], "skill": x["name_en"], "skill_as": x.get("name_as"),
                          "resources": resources.get(x["name_en"], [])} for x in g["optional"]][:6],
        "partial": [{"skill": x["name_en"], "skill_as": x.get("name_as"), "why": x["why"], "via": x.get("via")}
                    for x in g["partial"]],
        "mentioned_only": [x["name_en"] for x in g["partial"] if x["why"] == "weak_evidence"],
        "hours_per_week": hpw, "total_weeks": inputs["total_weeks"], "format": "phases_v2",
        "skill_compatibility": gap["skill_compatibility"],
        "skills_fingerprint": sorted(info["have"].keys()) + sorted(info["declared"].keys()),
        "summary": plan.get("summary", ""), "drift_flag": out.drift_flag, "ai_source": out.source,
        "ai_error": out.error[:200] if out.error else None,
    }
    roadmap = Roadmap(user_id=user.id, role_id=role.id, score_id=score.id if score else None, lang=lang, gaps=gaps,
                      plan=plan_out)
    db.add(roadmap)
    db.commit()
    return roadmap


def roadmap_outdated(db: Session, user: User, rm: Roadmap) -> bool:
    """True when the student's skills changed since the roadmap was made (the UI offers to adapt it)."""
    from . import gap as gap_svc
    fp = rm.gaps.get("skills_fingerprint")
    if fp is None:
        return False
    info = gap_svc.student_skills(db, user)
    return fp != sorted(info["have"].keys()) + sorted(info["declared"].keys())


def roadmap_view(db: Session, rm: Roadmap) -> dict:
    from ..scoring.levels import skill_levels
    role = db.get(Role, rm.role_id)
    score = db.get(ResumeScore, rm.score_id) if rm.score_id else None
    return {"skill_levels": skill_levels(score.components.get("_meta", {})) if score else None,
            "hours_per_week": rm.gaps.get("hours_per_week", BASE_PACE), "id": str(rm.id), "role_id": str(rm.role_id), "role_title": role.title_as if rm.lang == "as" else role.title_en,
            "score_id": str(rm.score_id) if rm.score_id else None, "lang": rm.lang, "gaps": rm.gaps, "plan": rm.plan,
            "source": gateway.public_source(rm.gaps.get("ai_source")), "ai_error": rm.gaps.get("ai_error"),
            "format": rm.gaps.get("format", "weeks_v1"), "total_weeks": rm.gaps.get("total_weeks"),
            "outdated": roadmap_outdated(db, db.get(User, rm.user_id), rm),
            "created_at": rm.created_at.isoformat() if rm.created_at else None}


# ── Counsellor ──────────────────────────────────────────────────────────────
def _context(db: Session, user: User, lang: str, session: ChatSession) -> dict:
    """Everything the counsellor may reason from, compact (token-efficient) and all from stored rows."""
    from ..models import CareerRecommendation, Job, JobSkill, RoadmapProgress
    from . import gap as gap_svc
    from .profile import proficiency
    prof = db.get(StudentProfile, user.id)
    d = (prof.details if prof else None) or {}
    resume = resume_svc.current_resume(db, user.id)
    rskills = resume_svc.resume_view(db, resume)["skills"] if resume else []
    target = prof.target_role_ids[0] if prof and prof.target_role_ids else None
    score = None
    if resume:
        q = select(ResumeScore).where(ResumeScore.resume_id == resume.id)
        if target:
            q = q.where(ResumeScore.role_id == target)
        score = db.execute(q.order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
    role = db.get(Role, score.role_id if score else target) if (score or target) else None
    meta = score.components.get("_meta", {}) if score else {}

    gap = None
    if role and (resume or d):
        try:
            g = gap_svc.compute_gap(db, user, role, score=score)
            gap = {"skill_compatibility": g["skill_compatibility"],
                   "possessed": [x["name_en"] for x in g["groups"]["possessed"]],
                   "partial": [f"{x['name_en']} ({x['why']}{', via ' + x['via'] if x.get('via') else ''})"
                               for x in g["groups"]["partial"]],
                   "missing_essential": [x["name_en"] for x in g["groups"]["missing"]],
                   "priorities": [x["name_en"] for x in g["priorities"][:6]],
                   "weeks_to_ready": g["estimate"]["weeks_to_ready"],
                   "project_requirements": [x["label_en"] for x in g["project_requirements"]]}
        except AppError:
            gap = None

    roadmap = db.execute(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc()).limit(1)
                         ).scalar_one_or_none()
    rm = None
    if roadmap:
        done = {(r.week, r.goal_index) for r in db.execute(select(RoadmapProgress).where(
            RoadmapProgress.roadmap_id == roadmap.id)).scalars()}
        total = sum(len(w.get("goals") or []) for w in roadmap.plan)
        current = next((w for w in roadmap.plan if any((int(w["week"]), i) not in done
                                                       for i in range(len(w.get("goals") or [])))), None)
        rm = {"summary": roadmap.gaps.get("summary", "")[:300], "tasks_done": len(done), "tasks_total": total,
              "current_phase": (current or {}).get("focus"),
              "next_tasks": [t for i, t in enumerate((current or {}).get("goals") or [])
                             if (int(current["week"]), i) not in done][:3] if current else []}

    rec = db.execute(select(CareerRecommendation).where(CareerRecommendation.user_id == user.id)
                     .order_by(CareerRecommendation.created_at.desc()).limit(1)).scalar_one_or_none()
    recs = [{"title": r["title"], "fit": r["fit"], "missing": r.get("missing_must_have", [])[:3]}
            for r in (rec.data.get("roles", []) if rec else [])][:4] or None

    readiness = None
    try:
        from .dashboard import readiness_snapshot
        readiness = readiness_snapshot(db, user)
    except Exception:  # noqa: BLE001 - the counsellor still answers without it
        readiness = None

    jobs = []
    if rskills:
        have = {s["skill_id"] for s in rskills}
        rows = db.execute(select(Job).join(JobSkill, JobSkill.job_id == Job.id)
                          .where(Job.is_live.is_(True), JobSkill.skill_id.in_([uuid.UUID(h) for h in have]))
                          .order_by(Job.posted_at.desc().nulls_last()).limit(40)).scalars().unique().all()
        from .jobs import _fit, _job_skills
        js = _job_skills(db, [j.id for j in rows]) if rows else {}
        scored = []
        for j in rows:
            f, m, mi = _fit(have, js.get(j.id, []))
            scored.append((f, j, mi))
        scored.sort(key=lambda t: -t[0])
        jobs = [{"title": j.title, "location": j.location, "skill_match": round(f), "missing": mi[:3]}
                for f, j, mi in scored[:4]]

    history = db.execute(select(ChatMessage).where(ChatMessage.session_id == session.id)
                         .order_by(ChatMessage.id.desc()).limit(6)).scalars().all()
    return {
        "profile": {"degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
                    "semester": prof.current_semester if prof else None, "grad_year": prof.grad_year if prof else None,
                    "cgpa": f"{float(prof.cgpa)}/{float(prof.cgpa_scale or 10)}" if prof and prof.cgpa is not None else None,
                    "backlogs": prof.backlogs if prof else None,
                    "skills": [s["name_en"] for s in rskills],
                    "skill_levels": {s["name_en"]: proficiency(s["level"], s["evidence_line"]) for s in rskills},
                    "declared_skills": [x for k in ("programming_languages", "frameworks", "tools", "technical_skills")
                                        for x in d.get(k) or []][:20],
                    "projects": [{"title": x.get("title"), "tech": x.get("technologies")} for x in d.get("projects") or []][:5],
                    "internships": [f"{x.get('role') or ''} {x.get('organization')}".strip() for x in d.get("internships") or []][:3],
                    "certifications": [x.get("name") for x in d.get("certifications") or []][:6],
                    "hackathons": [x.get("name") for x in d.get("hackathons") or []][:4],
                    "interests": (prof.interests if prof else []) or [],
                    "preferred_roles": d.get("preferred_roles") or [], "job_type": prof.job_type if prof else None,
                    "work_locations": d.get("work_locations") or [],
                    "bio": (prof.bio_text or "")[:400] if prof else ""},
        "score": ({"total": float(score.total), "top_fixes": [
            {"title_en": f.get("title_en"), "title_as": f.get("title_as"), "gain": f.get("gain")}
            for f in score.top_fixes]} if score else None),
        "role": ({"title": role.title_as if lang == "as" else role.title_en,
                  "must_have": [m["name_en"] for m in meta.get("missing_skills", []) if m["must_have"]],
                  "missing": meta.get("missing_skills", [])[:6],
                  "notes": (role.config or {}).get("notes_as" if lang == "as" else "notes_en", "")} if role else None),
        "skill_gap": gap,
        "recommendations": recs,
        "roadmap": rm,
        "readiness": readiness,
        "jobs": jobs,
        "history": [{"sender": m.sender, "content": m.content[:400]} for m in reversed(history)],
    }


def _mentioned_roles(db: Session, question: str, lang: str, current: dict | None) -> list[dict]:
    """Roles/exams the question names (e.g. "APSC CCE ..." from a Data Analyst student), with their must-have
    skills and notes, so the counsellor answers the question asked instead of only the target role."""
    from ..llm.fallbacks import match_role
    roles = list(db.execute(select(Role)).scalars())
    rid = match_role(question, [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as} for r in roles])
    role = next((r for r in roles if str(r.id) == rid), None)
    if not role or (current and current.get("title") in (role.title_en, role.title_as)):
        return []
    rows = db.execute(select(SkillTaxonomy.name_en, RoleSkill.must_have).join(RoleSkill, RoleSkill.skill_id == SkillTaxonomy.id)
                      .where(RoleSkill.role_id == role.id).order_by(RoleSkill.weight.desc())).all()
    cfg = role.config or {}
    return [{"title": role.title_as if lang == "as" else role.title_en,
             "must_have": [n for n, m in rows if m], "nice_to_have": [n for n, m in rows if not m][:6],
             "notes": cfg.get("notes_as" if lang == "as" else "notes_en", "")}]


def new_session(db: Session, user: User, lang: str) -> ChatSession:
    s = ChatSession(user_id=user.id, lang=lang)
    db.add(s)
    db.commit()
    return s


def ask(db: Session, user: User, session_id: uuid.UUID, question: str, lang: str | None) -> Iterator[dict]:
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != user.id:
        raise AppError("not_found")
    question = (question or "").strip()[:2000]
    if not question:
        raise AppError("validation_error", detail="content")
    lang = output_lang(question, lang or session.lang)     # Assamese input is never answered in English
    kind = input_kind(question, lang)
    converted = transliterate_sentence(db, question) if kind == "romanized_as" else None
    ctx = _context(db, user, lang, session)
    ctx["question"] = question if not converted else f"{question}\n(Assamese script: {converted})"
    ctx["mentioned_roles"] = _mentioned_roles(db, f"{question} {converted or ''}", lang, ctx.get("role"))
    ctx["question_kind"] = kind
    db.add(ChatMessage(session_id=session.id, sender="user", content=converted or question, lang=lang,
                       meta={"input_kind": kind, "original": question if converted else None}))
    db.commit()
    used = [k for k in ("profile", "skill_gap", "score", "role", "recommendations", "roadmap", "readiness", "jobs")
            if ctx.get(k)]
    final = None
    for ev in gateway.stream("counsellor", ctx, lang, user_id=str(user.id)):
        if ev["type"] == "done":
            final = ev
            break
        yield ev
    text = final["text"] if final else ""
    msg = ChatMessage(session_id=session.id, sender="assistant", content=text, lang=lang,
                      drift_flag=bool(final and final["drift_flag"]),
                      meta={"used": used, "source": final["source"] if final else None, "input_kind": kind})
    db.add(msg)
    db.commit()
    yield {"type": "done", "message_id": msg.id, "text": text, "drift_flag": msg.drift_flag, "used": used,
           "converted_question": converted, "source": gateway.public_source(msg.meta["source"])}


def session_view(db: Session, s: ChatSession) -> dict:
    msgs = db.execute(select(ChatMessage).where(ChatMessage.session_id == s.id).order_by(ChatMessage.id)).scalars().all()
    return {"id": str(s.id), "lang": s.lang, "created_at": s.created_at.isoformat() if s.created_at else None,
            "messages": [{"id": m.id, "sender": m.sender, "content": m.content, "lang": m.lang,
                          "drift_flag": m.drift_flag, "meta": m.meta or {},
                          "source": gateway.public_source((m.meta or {}).get("source")) if m.sender == "assistant" else None}
                         for m in msgs]}


__all__ = ["create_roadmap", "roadmap_view", "new_session", "ask", "session_view", "score_view"]
