"""Disha, the counsellor agent: one chat that does what the whole app does.

A message or an upload becomes a plan, an ordered list of tools. Rules decide the plan and every tool is ordinary code
reusing the existing services, so numbers and rankings never come from the language model; it only writes the explanation.
The stream reports each real step as it runs. Nothing in the student's profile changes here: updates are proposed
as a card and written only when the student confirms on the normal profile endpoint.
"""
from __future__ import annotations

import logging
import re
import uuid
from typing import Iterator

from sqlalchemy import select

from ..core.errors import AppError
from ..llm import gateway
from ..llm.language import input_kind, output_lang
from ..models import ChatMessage, ChatSession, Role, StudentProfile, User
from ..translit.service import transliterate_sentence
from . import careers, dashboard as dash_svc, gap as gap_svc, guidance, jobs as job_svc, profile as profile_svc, quality
from . import resumes as resume_svc, scoring_service

logger = logging.getLogger(__name__)

STEPS = {
    "read_resume": ("Reading your resume", "আপোনাৰ ৰিজিউম পঢ়ি আছো"),
    "understand": ("Understanding your text", "আপোনাৰ লেখা বুজি আছো"),
    "propose_profile": ("Extracting your profile", "আপোনাৰ প্ৰ'ফাইল উলিয়াই আছো"),
    "quality": ("Checking resume quality", "ৰিজিউমৰ মান পৰীক্ষা কৰি আছো"),
    "recommend_roles": ("Matching career roles", "উপযুক্ত কেৰিয়াৰ বিচাৰি আছো"),
    "role_fit": ("Scoring your fit for the role", "পদটোৰ বাবে আপোনাৰ মিল গণনা কৰি আছো"),
    "skill_gap": ("Finding skill gaps", "দক্ষতাৰ অভাৱ বিচাৰি আছো"),
    "jobs": ("Searching live jobs", "চলিত চাকৰি বিচাৰি আছো"),
    "market": ("Reading the job market", "চাকৰিৰ বজাৰ চাই আছো"),
    "roadmap": ("Building your roadmap", "আপোনাৰ পথ-নক্সা প্ৰস্তুত কৰি আছো"),
    "roadmap_preview": ("Planning your roadmap", "আপোনাৰ পথ-নক্সাৰ আঁচনি কৰি আছো"),
    "dashboard": ("Reading your dashboard", "আপোনাৰ ডেশ্বব'ৰ্ড চাই আছো"),
    "draft": ("Drafting your message", "আপোনাৰ বাৰ্তা লিখি আছো"),
    "answer": ("Writing the answer", "উত্তৰ লিখি আছো"),
}
NEEDS_RESUME = {"propose_profile", "quality", "recommend_roles", "role_fit", "skill_gap", "roadmap", "roadmap_preview"}

INTENTS: list[tuple[re.Pattern, list[str]]] = [(re.compile(p, re.I), tools) for p, tools in [
    (r"analy[sz]e|review my (resume|cv)|check my (resume|cv)|ৰিজিউম.*(বিশ্লেষণ|পৰীক্ষা|চাওক)|বিশ্লেষণ", ["quality", "recommend_roles", "role_fit", "skill_gap", "jobs"]),
    (r"\b(auto)?fill\b|complete my profile|প্ৰ'ফাইল.*(পূৰ|ভৰ)", ["propose_profile"]),
    (r"recommend|which (career|role|job)|career path|suits me|কেৰিয়াৰ|কোনটো পদ|পৰামৰ্শ", ["recommend_roles"]),
    (r"\bscore\b|\bfit\b|স্ক'ৰ|মিল", ["role_fit"]),
    (r"\bgaps?\b|missing skill|skills? .*(need|learn)|(learn|need) .*skills?|দক্ষতাৰ অভাৱ|কি শিকিব", ["skill_gap"]),
    (r"cover letter|cold email|linkedin (note|message)|\bdraft\b|আবেদন পত্ৰ|চিঠি|বাৰ্তা লিখ", ["draft"]),
    (r"\bjobs?\b|opening|vacanc|hiring|চাকৰি|sakori|chakori", ["jobs"]),
    (r"\bmarket\b|in demand|চাহিদা|বজাৰ", ["market"]),
    (r"road ?map|study plan|learning plan|পথ-?নক্সা", ["roadmap"]),
    (r"dashboard|readiness|how am i doing|ডেশ্বব'ৰ্ড|প্ৰস্তুতি কেনে", ["dashboard"]),
]]
UPLOAD_PLAN = ["propose_profile", "quality", "recommend_roles", "role_fit", "skill_gap", "jobs", "roadmap_preview"]
PAGES = [(r"dashboard|ডেশ্বব'ৰ্ড", "/dashboard"), (r"profile|প্ৰ'ফাইল", "/profile"), (r"road ?map|পথ-?নক্সা", "/roadmap"), (r"\bjobs?\b|চাকৰি", "/jobs"),
         (r"score|স্ক'ৰ", "/score"), (r"history|ইতিহাস", "/history"), (r"\bgap\b|অভাৱ", "/gap"), (r"career|কেৰিয়াৰ", "/explore")]
NAVIGATE = re.compile(r"^\s*(open|go to|take me to)\b|খোলক|লৈ যাওক", re.I)


def plan_for(text: str, *, upload: bool = False) -> list[str]:
    """The tools for this message, by rules. An empty plan means a plain counselling answer."""
    if upload:
        return list(UPLOAD_PLAN)
    plan: list[str] = []
    for rx, tools in INTENTS:
        if rx.search(text or ""):
            plan += [t for t in tools if t not in plan]
    return plan


def navigate_target(text: str) -> str | None:
    if not NAVIGATE.search(text or ""):
        return None
    return next((href for rx, href in PAGES if re.search(rx, text, re.I)), None)


def _status(step: str, state: str, lang: str, code: str | None = None) -> dict:
    en, as_ = STEPS[step]
    return {"type": "status", "step": step, "label": as_ if lang == "as" else en, "state": state, "code": code}


class _Turn:
    """What the tools learn during one turn, so later tools and the explanation can use it."""

    def __init__(self, db, user, lang):
        self.db, self.user, self.lang = db, user, lang
        self.role = None
        self.score = None
        self.gap = None
        self.results: dict = {}

    def target_role(self) -> Role:
        if self.role:
            return self.role
        prof = self.db.get(StudentProfile, self.user.id)
        rid = prof.target_role_ids[0] if prof and prof.target_role_ids else None
        if not rid:
            top = careers.recommend(self.db, self.user, self.lang, 1, refresh=False).get("roles") or []
            rid = top[0]["id"] if top else None
        if not rid:
            raise AppError("no_target_role")
        self.role = self.db.get(Role, uuid.UUID(str(rid)))
        return self.role


def _propose_profile(t: _Turn) -> dict:
    data = profile_svc.autofill(t.db, t.user)
    t.results["profile_updates_found"] = len(data["fields"])
    t.results["profile_not_found"] = data["not_found"]
    return {"kind": "profile_proposal", "resume_label": data.get("resume_label"), "fields": data["fields"], "not_found": data["not_found"]}


def _quality(t: _Turn) -> dict:
    resume = resume_svc.current_resume(t.db, t.user.id)
    out = quality.assess_resume(resume)
    t.results["resume_quality"] = {"total": out["total"], "data_quality": out["data_quality"], "metrics": {m["key"]: m["score"] for m in out["metrics"]}}
    return {"kind": "quality", **out}


def _recommend_roles(t: _Turn) -> dict:
    out = careers.recommend(t.db, t.user, t.lang, 5, refresh=True)
    roles = out.get("roles") or []
    if roles and not t.role:
        prof = t.db.get(StudentProfile, t.user.id)
        if not (prof and prof.target_role_ids):
            t.role = t.db.get(Role, uuid.UUID(roles[0]["id"]))
    t.results["recommended_roles"] = [{"title": r["title"], "fit": r["fit"], "missing_must_have": r.get("missing_must_have", [])[:4],
                                       "weeks_to_ready": r.get("weeks_to_ready")} for r in roles]
    return {"kind": "roles", "roles": [{k: r.get(k) for k in ("id", "title", "fit", "skill_overlap", "semantic", "matched_skills", "missing_must_have", "weeks_to_ready", "hours_per_week")}
                                       for r in roles]}


def _role_fit(t: _Turn) -> dict:
    role = t.target_role()
    t.score = scoring_service.create_score(t.db, t.user, role.id, t.lang)
    view = scoring_service.score_view(t.db, t.score, t.lang, str(t.user.id))
    t.results["role_fit"] = {"role": role.title_en, "total": view.get("total"), "top_fixes": [f.get("title") or f.get("title_en") for f in view.get("top_fixes", [])][:3]}
    return {"kind": "role_fit", "score_id": view.get("id"), "role": role.title_as if t.lang == "as" else role.title_en, "total": view.get("total"),
            "top_fixes": view.get("top_fixes", [])[:3]}


def _skill_gap(t: _Turn) -> dict:
    role = t.target_role()
    t.gap = gap_svc.analyse(t.db, t.user, role.id, t.lang)
    g = t.gap.get("groups") or {}
    names = lambda key: [x.get("name_en") for x in g.get(key) or []]  # noqa: E731
    est = t.gap.get("estimate") or {}
    t.results["skill_gap"] = {"role": role.title_en, "have": names("possessed")[:8], "missing_essential": names("missing")[:8],
                              "partial": names("partial")[:6], "weeks_to_ready": est.get("weeks_to_ready"), "hours_per_week": est.get("hours_per_week")}
    return {"kind": "skill_gap", "role_id": str(role.id), "role": role.title_as if t.lang == "as" else role.title_en, "possessed": names("possessed"),
            "partial": names("partial"), "missing": names("missing"), "weeks_to_ready": est.get("weeks_to_ready"), "hours_per_week": est.get("hours_per_week"),
            "skill_compatibility": t.gap.get("skill_compatibility")}


def _jobs(t: _Turn) -> dict:
    from . import freehire
    live, note = None, None
    if freehire.enabled():
        try:
            live = freehire.discover_for_student(t.db, t.user, embed_now=False)
        except AppError as exc:
            note = exc.code
    out = job_svc.recommended(t.db, t.user, t.lang, limit=6, sort="fit", with_reasons=False)
    jobs = out.get("jobs") or []
    t.results["jobs"] = {"total_listed": out.get("total"), "fetched_now": (live or {}).get("fetched"), "from_cache": bool(live and live.get("cached")), "problem": note,
                         "top": [{"title": j["title"], "company": j.get("company"), "fit": j["fit"], "missing": j.get("missing_skills", [])[:3]} for j in jobs[:4]]}
    return {"kind": "jobs", "total": out.get("total"), "cached": bool(live and live.get("cached")), "problem": note,
            "jobs": [{k: j.get(k) for k in ("id", "title", "company", "location", "fit", "posted_at", "matched_skills", "missing_skills", "original_url")} for j in jobs]}


def _market(t: _Turn) -> dict:
    out = job_svc.market_insights(t.db, t.user)
    t.results["market"] = {k: out.get(k) for k in list(out)[:6]}
    return {"kind": "market", **out}


def _roadmap_preview(t: _Turn) -> dict:
    """The plan worked out in code from the gap. Nothing is saved until the student asks for the roadmap."""
    role = t.target_role()
    gap = t.gap or gap_svc.analyse(t.db, t.user, role.id, t.lang)
    prof = t.db.get(StudentProfile, t.user.id)
    hours = (gap.get("estimate") or {}).get("hours_per_week") or (getattr(prof, "hours_per_week", None) if prof else None) or 6
    phases = guidance.plan_phases(gap, hours)
    t.results["roadmap_preview"] = {"weeks": sum(p["duration_weeks"] for p in phases), "hours_per_week": hours}
    return {"kind": "roadmap_preview", "role_id": str(role.id), "role": role.title_as if t.lang == "as" else role.title_en, "hours_per_week": hours,
            "phases": [{"key": p["key"], "weeks": p["duration_weeks"], "skills": p["skills"][:4]} for p in phases]}


def _roadmap(t: _Turn) -> dict:
    role = t.target_role()
    rm = guidance.create_roadmap(t.db, t.user, role.id, t.lang, t.score.id if t.score else None)
    view = guidance.roadmap_view(t.db, rm)
    t.results["roadmap"] = {"role": role.title_en, "total_weeks": view.get("total_weeks"), "hours_per_week": view.get("hours_per_week")}
    return {"kind": "roadmap", "id": view["id"], "role": role.title_as if t.lang == "as" else role.title_en, "total_weeks": view.get("total_weeks"),
            "hours_per_week": view.get("hours_per_week"), "source": view.get("source")}


def _dashboard(t: _Turn) -> dict:
    out = dash_svc.dashboard(t.db, t.user, t.lang, include_market=False)
    snap = dash_svc.readiness_snapshot(t.db, t.user)
    t.results["readiness"] = snap
    return {"kind": "dashboard", "score": snap["score"], "coverage": snap["coverage"], "weakest": snap["weakest"],
            "next_actions": (out.get("next_actions") or [])[:3]}


def _draft(t: _Turn) -> dict:
    d = job_svc.create_draft(t.db, t.user, None, t.lang, "cover_letter", company="", title="")
    view = job_svc.draft_view(d)
    t.results["draft_written"] = True
    return {"kind": "draft", "id": view.get("id"), "body": view.get("body")}


TOOLS = {"propose_profile": _propose_profile, "quality": _quality, "recommend_roles": _recommend_roles, "role_fit": _role_fit, "skill_gap": _skill_gap,
         "jobs": _jobs, "market": _market, "roadmap": _roadmap, "roadmap_preview": _roadmap_preview, "dashboard": _dashboard, "draft": _draft}


def check_session(db, user: User, session_id: str) -> ChatSession:
    try:
        s = db.get(ChatSession, uuid.UUID(str(session_id)))
    except ValueError as exc:
        raise AppError("validation_error", detail="session_id") from exc
    if not s or s.user_id != user.id:
        raise AppError("not_found")
    return s


def _session(db, user: User, session_id: str | None, lang: str) -> ChatSession:
    return check_session(db, user, session_id) if session_id else guidance.new_session(db, user, lang)


def run(db, user: User, content: str, ui_lang: str | None, *, session_id: str | None = None, page: str | None = None,
        file: tuple[bytes, str] | None = None) -> Iterator[dict]:
    """One turn: session, steps, cards, streamed answer, done. A failed step is reported and the turn goes on."""
    content = (content or "").strip()[:2000]
    lang = output_lang(content, ui_lang or user.preferred_lang)
    session = _session(db, user, session_id, lang)
    yield {"type": "session", "id": str(session.id), "lang": lang}
    turn, cards, steps = _Turn(db, user, lang), [], []

    def emit(ev: dict) -> dict:
        if ev["type"] == "status" and ev["state"] != "running":
            steps.append({k: ev[k] for k in ("step", "label", "state")})
        return ev

    if file:
        yield _status("read_resume", "running", lang)
        try:
            data = resume_svc.upload(db, user, file[0], file[1])
        except AppError as exc:
            yield emit(_status("read_resume", "failed", lang, exc.code))
            yield {"type": "error", "code": exc.code}
            yield {"type": "done", "session_id": str(session.id), "text": "", "source": None}
            return
        card = {"kind": "resume", "label": data.get("label"), "skills": [s["name_en"] for s in data.get("skills", [])], "read_by": data.get("read_by"),
                "warnings": data.get("warnings", []), "duplicate": bool(data.get("duplicate"))}
        cards.append(card)
        turn.results["resume"] = {"skills_found": len(card["skills"]), "read_by": card["read_by"]}
        yield emit(_status("read_resume", "done", lang))
        yield {"type": "card", "card": card}
    question = content or ("আপোনাৰ ৰিজিউম বিশ্লেষণ কৰি পিছৰ পদক্ষেপ কওক।" if lang == "as" else "Explain what you found in my resume and my next steps.")

    href = navigate_target(content) if content and not file else None
    if href:
        card = {"kind": "navigate", "href": href}
        cards.append(card)
        turn.results["opened_page"] = href
        yield {"type": "card", "card": card}
    plan = [] if href else plan_for(content, upload=bool(file))
    has_resume = resume_svc.current_resume(db, user.id) is not None
    if not has_resume and any(t in NEEDS_RESUME for t in plan):
        plan = [t for t in plan if t not in NEEDS_RESUME]
        card = {"kind": "next_step", "reason": "no_resume", "href": "/onboarding"}
        cards.append(card)
        turn.results["missing"] = "no resume or written profile yet"
        yield {"type": "card", "card": card}
    for tool in plan:
        yield _status(tool, "running", lang)
        try:
            card = TOOLS[tool](turn)
        except AppError as exc:
            db.rollback()
            turn.results.setdefault("failed_steps", []).append(tool)
            yield emit(_status(tool, "failed", lang, exc.code))
            continue
        except Exception:  # noqa: BLE001 - one broken step must not lose the rest of the answer
            logger.exception("agent tool %s failed", tool)
            db.rollback()
            turn.results.setdefault("failed_steps", []).append(tool)
            yield emit(_status(tool, "failed", lang, "internal"))
            continue
        cards.append(card)
        yield emit(_status(tool, "done", lang))
        yield {"type": "card", "card": card}

    kind = input_kind(question, lang)
    converted = transliterate_sentence(db, question) if kind == "romanized_as" else None
    db.add(ChatMessage(session_id=session.id, sender="user", content=converted or (content or (file[1] if file else question)), lang=lang,
                       meta={"input_kind": kind, "original": question if converted else None, "upload": file[1] if file else None}))
    db.commit()
    ctx = guidance._context(db, user, lang, session)
    ctx["question"] = question if not converted else f"{question}\n(Assamese script: {converted})"
    ctx["question_kind"] = kind
    ctx["current_page"] = page
    ctx["agent_results"] = turn.results
    ctx["mentioned_roles"] = guidance._mentioned_roles(db, f"{question} {converted or ''}", lang, ctx.get("role"))
    yield _status("answer", "running", lang)
    final = None
    for ev in gateway.stream("counsellor", ctx, lang, user_id=str(user.id)):
        if ev["type"] == "done":
            final = ev
            break
        yield {"type": "token", "text": ev["text"]} if ev["type"] == "delta" else ev
    text = final["text"] if final else ""
    yield emit(_status("answer", "done", lang))
    msg = ChatMessage(session_id=session.id, sender="assistant", content=text, lang=lang, drift_flag=bool(final and final["drift_flag"]),
                      meta={"source": final["source"] if final else None, "cards": cards, "steps": steps})
    db.add(msg)
    db.commit()
    yield {"type": "done", "session_id": str(session.id), "message_id": msg.id, "text": text, "lang": lang, "drift_flag": msg.drift_flag,
           "source": gateway.public_source(final["source"] if final else None)}
