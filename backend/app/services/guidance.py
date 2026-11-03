"""Roadmap and counsellor (module M9)."""
from __future__ import annotations

import uuid
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import AppError
from ..llm import gateway
from ..llm.language import input_kind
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


def create_roadmap(db: Session, user: User, role_id: uuid.UUID, lang: str, score_id: uuid.UUID | None = None,
                   hours_per_week: int | None = None) -> Roadmap:
    role = db.get(Role, role_id)
    if not role:
        raise AppError("not_found", detail="role")
    score = db.get(ResumeScore, score_id) if score_id else None
    if score is None:
        resume = resume_svc.current_resume(db, user.id)
        if not resume:
            raise AppError("no_resume")
        score = db.execute(select(ResumeScore).where(ResumeScore.resume_id == resume.id, ResumeScore.role_id == role.id)
                           .order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
        if score is None:
            score = create_score(db, user, role.id, lang)
    meta = score.components.get("_meta", {})
    missing = meta.get("missing_skills", [])
    matched = meta.get("matched_skills", [])
    res = _resources(db, [m["skill_id"] for m in missing])
    gaps = {
        "must_have": [{"skill_id": m["skill_id"], "skill": m["name_en"], "skill_as": m.get("name_as"),
                       "resources": res.get(m["skill_id"], [])} for m in missing if m["must_have"]],
        "nice_to_have": [{"skill_id": m["skill_id"], "skill": m["name_en"], "skill_as": m.get("name_as"),
                          "resources": res.get(m["skill_id"], [])} for m in missing if not m["must_have"]][:6],
        "mentioned_only": [m["name_en"] for m in matched if m.get("how") == "mentioned"],
    }
    weeks = weeks_for_pace(int((role.config or {}).get("weeks", 8)), hours_per_week)
    gaps["hours_per_week"] = hours_per_week or BASE_PACE
    inputs = {"role": role.title_en, "weeks": weeks,
              "gaps": {"must_have": [{"skill": g["skill"], "resources": g["resources"]} for g in gaps["must_have"]],
                       "nice_to_have": [{"skill": g["skill"], "resources": g["resources"]} for g in gaps["nice_to_have"]]},
              "strengths": [m["name_en"] for m in matched]}
    out = gateway.generate("roadmap", inputs, lang, user_id=str(user.id))
    plan = out.output if isinstance(out.output, dict) else {}
    allowed = {r["url"] for g in gaps["must_have"] + gaps["nice_to_have"] for r in g["resources"]}
    weeks_out = []
    for w in plan.get("plan", [])[:weeks]:
        w["resources"] = [r for r in w.get("resources", []) if r.get("url") in allowed]  # no invented links
        weeks_out.append(w)
    gaps["summary"] = plan.get("summary", "")
    gaps["drift_flag"] = out.drift_flag
    gaps["ai_source"] = out.source
    roadmap = Roadmap(user_id=user.id, role_id=role.id, score_id=score.id, lang=lang, gaps=gaps, plan=weeks_out)
    db.add(roadmap)
    db.commit()
    return roadmap


def roadmap_view(db: Session, rm: Roadmap) -> dict:
    from ..scoring.levels import skill_levels
    role = db.get(Role, rm.role_id)
    score = db.get(ResumeScore, rm.score_id) if rm.score_id else None
    return {"skill_levels": skill_levels(score.components.get("_meta", {})) if score else None,
            "hours_per_week": rm.gaps.get("hours_per_week", BASE_PACE), "id": str(rm.id), "role_id": str(rm.role_id), "role_title": role.title_as if rm.lang == "as" else role.title_en,
            "score_id": str(rm.score_id) if rm.score_id else None, "lang": rm.lang, "gaps": rm.gaps, "plan": rm.plan,
            "source": gateway.public_source(rm.gaps.get("ai_source")),
            "created_at": rm.created_at.isoformat() if rm.created_at else None}


# ── Counsellor ──────────────────────────────────────────────────────────────
def _context(db: Session, user: User, lang: str, session: ChatSession) -> dict:
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    skills = [s["name_en"] for s in resume_svc.resume_view(db, resume)["skills"]] if resume else []
    target = prof.target_role_ids[0] if prof and prof.target_role_ids else None
    score = None
    if resume:
        q = select(ResumeScore).where(ResumeScore.resume_id == resume.id)
        if target:
            q = q.where(ResumeScore.role_id == target)
        score = db.execute(q.order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
    role = db.get(Role, score.role_id if score else target) if (score or target) else None
    roadmap = db.execute(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc()).limit(1)
                         ).scalar_one_or_none()
    meta = score.components.get("_meta", {}) if score else {}
    history = db.execute(select(ChatMessage).where(ChatMessage.session_id == session.id)
                         .order_by(ChatMessage.id.desc()).limit(6)).scalars().all()
    return {
        "profile": {"degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
                    "skills": skills, "interests": (prof.interests if prof else []) or [],
                    "bio": (prof.bio_text or "")[:500] if prof else ""},
        "score": ({"total": float(score.total), "top_fixes": score.top_fixes} if score else None),
        "role": ({"title": role.title_as if lang == "as" else role.title_en,
                  "must_have": [m["name_en"] for m in meta.get("missing_skills", []) if m["must_have"]],
                  "missing": meta.get("missing_skills", [])[:6],
                  "notes": (role.config or {}).get("notes_as" if lang == "as" else "notes_en", "")} if role else None),
        "roadmap": ({"summary": roadmap.gaps.get("summary", ""), "weeks": len(roadmap.plan)} if roadmap else None),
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
    lang = lang or session.lang
    question = (question or "").strip()[:2000]
    if not question:
        raise AppError("validation_error", detail="content")
    kind = input_kind(question, lang)
    converted = transliterate_sentence(db, question) if kind == "romanized_as" else None
    ctx = _context(db, user, lang, session)
    ctx["question"] = question if not converted else f"{question}\n(Assamese script: {converted})"
    ctx["mentioned_roles"] = _mentioned_roles(db, f"{question} {converted or ''}", lang, ctx.get("role"))
    ctx["question_kind"] = kind
    db.add(ChatMessage(session_id=session.id, sender="user", content=converted or question, lang=lang,
                       meta={"input_kind": kind, "original": question if converted else None}))
    db.commit()
    used = [k for k in ("profile", "score", "role", "roadmap") if ctx.get(k)]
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
