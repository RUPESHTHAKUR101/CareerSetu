"""Core feature routes: resumes, profile, roles, scores, roadmaps, chat, jobs, drafts, transliteration, admin."""
from __future__ import annotations

import json
import uuid
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.db import get_db
from ..core.deps import ai_user, current_user, require_role, resolve_lang
from ..core.errors import AppError
from ..core.ratelimit import check_ai
from ..llm.language import detect_lang
from ..models import Application, ChatSession, Job, OutreachDraft, Resume, ResumeScore, Roadmap, Role, User
from ..schemas.api import CounsellorIn
from ..schemas.api import (
    AdminJobIn, ApplicationIn, ChatMessageIn, ChatSessionIn, DraftIn, InterviewFeedbackIn, InterviewQIn, ProfileTextIn,
    JobDiscoverIn, JobImportIn, ProgressIn, ResumePatch, RoadmapIn, ScoreIn, SkillsPatch, TranslitAcceptIn, TranslitIn,
)
from ..services import agent, quality
from ..services import role_market as role_market_svc
from ..services import (
    careers, dashboard as dash_svc, guidance, interview as interview_svc, jobs as job_svc, market as market_svc,
    resumes as resume_svc, scoring_service, skills as skill_svc,
)
from ..translit import service as translit_svc

router = APIRouter()


def _uuid(v: str, field: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(str(v))
    except ValueError as exc:
        raise AppError("validation_error", detail=field) from exc


# ── Resumes and profile ─────────────────────────────────────────────────────
@router.post("/resumes", status_code=201)
async def upload_resume(file: UploadFile = File(...), label: str | None = Form(default=None, max_length=80),
                        user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise AppError("file_too_large")
    name = (file.filename or "resume").replace("\\", "/").split("/")[-1]
    if not name.lower().endswith((".pdf", ".docx")):
        raise AppError("unsupported_type")
    # In a worker thread: reading the file and calling the AI take seconds, and everyone else's requests must not wait.
    return await run_in_threadpool(resume_svc.upload, db, user, data, name, label)


@router.post("/profile/from-text", status_code=201)
def profile_from_text(body: ProfileTextIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    return resume_svc.from_text(db, user, body.text, resolve_lang(body.lang, user), body.label)


@router.get("/resumes/current")
def get_current_resume(user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = resume_svc.current_resume(db, user.id)
    if not r:
        raise AppError("no_resume")
    return resume_svc.resume_view(db, r)


@router.get("/resumes")
def list_resumes(lang: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The student's resume library (active first), with each resume's latest score per role."""
    return resume_svc.list_resumes(db, user, resolve_lang(lang, user))


@router.get("/resumes/{resume_id}")
def get_resume(resume_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return resume_svc.resume_view(db, resume_svc.owned_resume(db, user, _uuid(resume_id)))


@router.patch("/resumes/{resume_id}")
def rename_resume(resume_id: str, body: ResumePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return resume_svc.rename(db, user, _uuid(resume_id), body.label)


@router.post("/resumes/{resume_id}/activate")
def activate_resume(resume_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Make this the active resume: jobs, counsellor, roadmap and interview use the active one."""
    return resume_svc.activate(db, user, _uuid(resume_id))


@router.delete("/resumes/{resume_id}")
def delete_resume(resume_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return resume_svc.delete(db, user, _uuid(resume_id))


@router.patch("/resumes/{resume_id}/skills")
def patch_skills(resume_id: str, body: SkillsPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return resume_svc.update_skills(db, user, _uuid(resume_id), [s.model_dump() for s in body.skills], body.remove)


@router.get("/skills/search")
def search_skills(q: str = Query(min_length=1, max_length=60), db: Session = Depends(get_db),
                  _user: User = Depends(current_user)):
    return skill_svc.search_aliases(db, q)


# ── Roles ───────────────────────────────────────────────────────────────────
@router.get("/roles/live")
def roles_live(user: User = Depends(current_user)):
    """Live openings, places and skills per role, from real postings. Marked stale when it could not be refreshed."""
    return role_market_svc.view()


@router.get("/roles")
def list_roles(q: str | None = Query(default=None, max_length=80), db: Session = Depends(get_db)):
    stmt = select(Role)
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(or_(Role.title_en.ilike(f"%{term}%"), Role.title_as.ilike(f"%{term}%"),
                              text("similarity(roles.title_en, :t) > 0.2 OR similarity(roles.title_as, :t) > 0.2"))
                          ).params(t=term)
    rows = db.execute(stmt.order_by(Role.title_en)).scalars().all()
    return [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as, "role_family": r.role_family,
             "region": r.region, "notes_en": (r.config or {}).get("notes_en"), "notes_as": (r.config or {}).get("notes_as")}
            for r in rows]


@router.get("/roles/compare")
def roles_compare(ids: str = Query(min_length=1, max_length=200), lang: str | None = None, db: Session = Depends(get_db)):
    """Side-by-side comparison of up to 3 roles."""
    role_ids = [_uuid(i, "ids") for i in ids.split(",") if i.strip()][:3]
    if len(role_ids) < 2:
        raise AppError("validation_error", detail="ids")
    return careers.compare(db, role_ids, lang or "en")


@router.get("/careers")
def list_careers(lang: str | None = None, db: Session = Depends(get_db)):
    return careers.list_careers(db, lang or "en")


@router.get("/roles/{role_id}")
def role_detail(role_id: str, lang: str | None = None, db: Session = Depends(get_db)):
    role = db.get(Role, _uuid(role_id))
    if not role:
        raise AppError("not_found")
    return careers.role_detail(db, role, lang or "en")


@router.get("/progress")
def get_progress(lang: str | None = None, role_id: str | None = None, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return dash_svc.progress(db, user, resolve_lang(lang, user), _uuid(role_id, "role_id") if role_id else None)


@router.get("/roles/{role_id}/market")
def role_market(role_id: str, lang: str | None = None, db: Session = Depends(get_db)):
    """Latest market snapshot for a role: postings counted, date, source, sample flag, rising skills."""
    role = db.get(Role, _uuid(role_id))
    if not role:
        raise AppError("not_found")
    snap = market_svc.latest_snapshot(db, role.id)
    return {"role_id": str(role.id), "snapshot": market_svc.snapshot_view(snap, lang or "en")}


@router.get("/recommendations/roles")
def recommend_roles(lang: str | None = None, limit: int = Query(default=5, ge=1, le=10), cached: bool = False,
                    user: User = Depends(ai_user), db: Session = Depends(get_db)):
    """Personalised career recommendations. cached=true returns the last stored set (no new AI call) when there is one."""
    if not cached:
        check_ai(str(user.id))
    return careers.recommend(db, user, resolve_lang(lang, user), limit, refresh=not cached)


@router.get("/skill-gap/{role_id}")
def skill_gap(role_id: str, lang: str | None = None, refresh: bool = False, user: User = Depends(ai_user),
              db: Session = Depends(get_db)):
    """Skill-gap analysis for a role: groups, priorities, project requirements, time estimate (code) and the AI
    strategy (stored; redone when the student's skills change or refresh=true)."""
    from ..services import gap as gap_svc
    check_ai(str(user.id))
    return gap_svc.analyse(db, user, _uuid(role_id, "role_id"), resolve_lang(lang, user), refresh=refresh)


# ── Student dashboard ───────────────────────────────────────────────────────
@router.get("/dashboard")
def get_dashboard(lang: str | None = None, role_id: str | None = None, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    return dash_svc.dashboard(db, user, resolve_lang(lang, user), _uuid(role_id, "role_id") if role_id else None)


# ── Scores ──────────────────────────────────────────────────────────────────
@router.post("/scores", status_code=201)
def create_score(body: ScoreIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    lang = resolve_lang(body.lang, user)
    score = scoring_service.create_score(db, user, _uuid(body.role_id, "role_id"), lang,
                                         job_id=_uuid(body.job_id) if body.job_id else None,
                                         resume_id=_uuid(body.resume_id) if body.resume_id else None)
    return scoring_service.score_view(db, score, lang, str(user.id))


@router.get("/scores/{score_id}")
def get_score(score_id: str, lang: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    score = db.get(ResumeScore, _uuid(score_id))
    resume = db.get(Resume, score.resume_id) if score else None
    if not score or not resume or resume.user_id != user.id:
        raise AppError("not_found")
    return scoring_service.score_view(db, score, resolve_lang(lang, user), str(user.id))


# ── Roadmaps ────────────────────────────────────────────────────────────────
@router.post("/roadmaps", status_code=201)
def create_roadmap(body: RoadmapIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    rm = guidance.create_roadmap(db, user, _uuid(body.role_id, "role_id"), resolve_lang(body.lang, user),
                                 _uuid(body.score_id) if body.score_id else None, body.hours_per_week)
    return guidance.roadmap_view(db, rm)


@router.get("/roadmaps/{roadmap_id}")
def get_roadmap(roadmap_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rm = db.get(Roadmap, _uuid(roadmap_id))
    if not rm or rm.user_id != user.id:
        raise AppError("not_found")
    return guidance.roadmap_view(db, rm)


@router.get("/roadmaps/{roadmap_id}/progress")
def get_roadmap_progress(roadmap_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dash_svc.get_progress(db, user, _uuid(roadmap_id))


@router.put("/roadmaps/{roadmap_id}/progress")
def put_roadmap_progress(roadmap_id: str, body: ProgressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dash_svc.set_progress(db, user, _uuid(roadmap_id), body.week, body.goal_index, body.done)


# ── Counsellor chat ─────────────────────────────────────────────────────────
def _sse(events):
    for ev in events:
        yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"


@router.post("/counsellor/stream")
def counsellor_stream(body: CounsellorIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    """The counsellor agent: real steps, cards and the answer, as server-sent events."""
    check_ai(str(user.id))
    if body.session_id:      # checked before streaming starts, so a bad id gets a normal error answer
        agent.check_session(db, user, body.session_id)
    return StreamingResponse(_sse(agent.run(db, user, body.content, body.lang, session_id=body.session_id, page=body.page)),
                             media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/counsellor/upload")
async def counsellor_upload(file: UploadFile = File(...), content: str = Form(default="", max_length=2000), lang: str | None = Form(default=None),
                            session_id: str | None = Form(default=None), user: User = Depends(ai_user), db: Session = Depends(get_db)):
    """A resume dropped into the chat: same limits as the profile uploader, then the full analysis plan."""
    check_ai(str(user.id))
    if session_id:
        agent.check_session(db, user, session_id)
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise AppError("file_too_large")
    name = (file.filename or "resume").replace("\\", "/").split("/")[-1]
    if not name.lower().endswith((".pdf", ".docx")):
        raise AppError("unsupported_type")
    return StreamingResponse(_sse(agent.run(db, user, content, lang if lang in ("as", "en") else None, session_id=session_id, file=(data, name))),
                             media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/scoring/validation")
def scoring_validation():
    """The measured results behind the reliability panel, read from the generated report. Null when it has not been run."""
    path = settings.var_dir.parents[1] / "docs" / "scoring_validation.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


@router.get("/resumes/current/quality")
def current_quality(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Resume Quality: computed from stated rules, the same on every run and in both languages."""
    r = resume_svc.current_resume(db, user.id)
    if not r:
        raise AppError("no_resume")
    return quality.assess_resume(r)


@router.post("/chat/sessions", status_code=201)
def new_chat(body: ChatSessionIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    s = guidance.new_session(db, user, resolve_lang(body.lang, user))
    return guidance.session_view(db, s)


@router.get("/chat/sessions")
def list_chats(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..models import ChatMessage
    rows = db.execute(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc())
                      .limit(20)).scalars().all()
    firsts = {}
    if rows:
        for m in db.execute(select(ChatMessage).where(ChatMessage.session_id.in_([s.id for s in rows]),
                                                      ChatMessage.sender == "user").order_by(ChatMessage.id)).scalars():
            firsts.setdefault(m.session_id, m.content)
    return [{"id": str(s.id), "lang": s.lang, "created_at": s.created_at.isoformat(),
             "title": (firsts.get(s.id) or "")[:80]} for s in rows]


@router.get("/chat/sessions/{session_id}")
def get_chat(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(ChatSession, _uuid(session_id))
    if not s or s.user_id != user.id:
        raise AppError("not_found")
    return guidance.session_view(db, s)


@router.post("/chat/sessions/{session_id}/messages")
def send_message(session_id: str, body: ChatMessageIn, stream: bool = True, user: User = Depends(ai_user),
                 db: Session = Depends(get_db)):
    check_ai(str(user.id))
    sid = _uuid(session_id)
    s = db.get(ChatSession, sid)
    if not s or s.user_id != user.id:
        raise AppError("not_found")
    lang = body.lang or s.lang
    events = guidance.ask(db, user, sid, body.content, lang)
    if not stream:
        final = None
        for ev in events:
            if ev["type"] == "done":
                final = ev
        return final

    def sse():
        for ev in events:
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
    return StreamingResponse(sse(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Jobs and drafts ─────────────────────────────────────────────────────────
@router.get("/jobs/recommended")
def recommended(lang: str | None = None, role_id: str | None = None, location: str | None = None,
                assam_only: bool = False, limit: int = Query(default=10, ge=1, le=100),
                min_fit: float = Query(default=0, ge=0, le=100), max_fit: float = Query(default=100, ge=0, le=100),
                kind: str | None = Query(default=None, pattern="^(internship|full_time|part_time|contract)$"),
                source: str | None = Query(default=None, pattern="^(employer|freehire)$"),
                q: str | None = Query(default=None, max_length=80),
                sort: str = Query(default="best", pattern="^(best|recent|fit)$"),
                offset: int = Query(default=0, ge=0, le=500),
                reasons: bool = True, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    """Real postings (FreeHire + the placement cell's own openings) ranked for this student, with search, filters,
    sorting and pagination. Never demo data: with no postings the answer says why (empty_reason)."""
    if reasons:    # only the AI's one-line reasons call the AI: filtering and searching the list must not use up the limit
        check_ai(str(user.id))
    return job_svc.recommended(db, user, resolve_lang(lang, user), role_id=role_id, location=location,
                               assam_only=assam_only, limit=limit, min_fit=min_fit, max_fit=max_fit, kind=kind,
                               source=source, with_reasons=reasons, q=q, sort=sort, offset=offset)


@router.get("/jobs/sources")
def job_sources(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Which live job sources are on, how many of their postings are live, and the FreeHire budget left."""
    from ..services import freehire
    live = db.execute(text("SELECT s.name, count(j.id) FROM job_sources s LEFT JOIN jobs j ON j.source_id = s.id "
                           "AND j.is_live GROUP BY s.name")).all()
    return {"freehire": {"enabled": freehire.enabled(), "licensed": bool(settings.freehire_api_key),
                         "rate": freehire.rate_status()},
            "live_jobs": {name: int(n) for name, n in live}}


@router.post("/jobs/discover")
def discover_jobs(body: JobDiscoverIn, background: BackgroundTasks, user: User = Depends(ai_user),
                  db: Session = Depends(get_db)):
    """Fetch fresh postings from FreeHire for the student's target role (North-East first, then India) and import
    them; the client then reloads /jobs/recommended, which ranks them with everything else. Their embeddings are
    computed in the background (the recommender ranks role-matched jobs without one meanwhile)."""
    from ..services import freehire
    check_ai(str(user.id))
    out = freehire.discover_for_student(db, user, kind=body.kind, embed_now=False, force=body.force)
    if out.get("created"):
        background.add_task(freehire.embed_pending)
    return out


@router.post("/jobs/import", status_code=201)
def import_job(body: JobImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Import one FreeHire posting from its link, then show it like any other job."""
    from ..services import freehire
    check_ai(str(user.id))
    jid = freehire.import_link(db, body.url)
    return job_svc.job_detail(db, user, jid)


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return job_svc.job_detail(db, user, _uuid(job_id))


@router.post("/drafts", status_code=201)
def create_draft(body: DraftIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    d = job_svc.create_draft(db, user, _uuid(body.job_id, "job_id") if body.job_id else None, resolve_lang(body.lang, user),
                             body.draft_type, body.tone, company=body.company, title=body.title, recipient=body.recipient)
    return job_svc.draft_view(d)


@router.get("/drafts")
def list_drafts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return job_svc.list_drafts(db, user)


@router.get("/drafts/{draft_id}")
def get_draft(draft_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(OutreachDraft, _uuid(draft_id))
    if not d or d.user_id != user.id:
        raise AppError("not_found")
    return job_svc.draft_view(d)


# ── Application tracker (could-have) ────────────────────────────────────────
@router.get("/applications")
def list_applications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..models import Company
    rows = db.execute(select(Application, Job, Company).join(Job, Job.id == Application.job_id)
                      .outerjoin(Company, Company.id == Job.company_id)
                      .where(Application.user_id == user.id).order_by(Application.updated_at.desc())).all()
    return [{"id": str(a.id), "job_id": str(j.id), "title": j.title, "company": c.name if c else None,
             "location": j.location, "stage": a.stage, "notes": a.notes,
             "deadline": a.deadline.isoformat() if a.deadline else None,
             "updated_at": a.updated_at.isoformat() if a.updated_at else None} for a, j, c in rows]


@router.post("/applications", status_code=201)
def upsert_application(body: ApplicationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    jid = _uuid(body.job_id, "job_id")
    if not db.get(Job, jid):
        raise AppError("not_found")
    row = db.execute(select(Application).where(Application.user_id == user.id, Application.job_id == jid)).scalar_one_or_none()
    if not row:
        row = Application(user_id=user.id, job_id=jid)
        db.add(row)
    row.stage, row.notes = body.stage, body.notes
    try:
        row.deadline = date.fromisoformat(body.deadline) if body.deadline else None
    except ValueError as exc:
        raise AppError("validation_error", detail="deadline") from exc
    row.updated_at = func.now()
    db.commit()
    return {"id": str(row.id), "stage": row.stage}


# ── History ─────────────────────────────────────────────────────────────────
@router.get("/history")
def history(lang: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    lang = resolve_lang(lang, user)
    resumes = db.execute(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())).scalars().all()
    rids = [r.id for r in resumes]
    roles = {r.id: r for r in db.execute(select(Role)).scalars()}
    scores = db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(rids)).order_by(ResumeScore.created_at.desc())
                        ).scalars().all() if rids else []
    roadmaps = db.execute(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc())).scalars().all()
    chats = db.execute(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc())).scalars().all()
    drafts = db.execute(select(OutreachDraft).where(OutreachDraft.user_id == user.id).order_by(OutreachDraft.created_at.desc())).scalars().all()
    t = (lambda r: r.title_as if lang == "as" else r.title_en)
    return {
        "resumes": [{"id": str(r.id), "source": r.parsed.get("source"), "is_current": r.is_current, "label": r.label,
                     "file_name": r.file_name, "created_at": r.created_at.isoformat()} for r in resumes],
        "scores": [{"id": str(s.id), "role": t(roles[s.role_id]), "role_id": str(s.role_id), "total": float(s.total),
                    "resume_id": str(s.resume_id), "created_at": s.created_at.isoformat()} for s in scores],
        "roadmaps": [{"id": str(r.id), "role": t(roles[r.role_id]), "lang": r.lang, "weeks": len(r.plan),
                      "created_at": r.created_at.isoformat()} for r in roadmaps],
        "chats": [{"id": str(c.id), "lang": c.lang, "created_at": c.created_at.isoformat()} for c in chats],
        "drafts": [{"id": str(d.id), "draft_type": d.draft_type, "lang": d.lang, "created_at": d.created_at.isoformat()}
                   for d in drafts],
    }


# ── Transliteration ─────────────────────────────────────────────────────────
@router.post("/transliterate")
def transliterate(body: TranslitIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return translit_svc.transliterate(db, body.text, body.topk)


@router.post("/transliterate/accept")
def transliterate_accept(body: TranslitAcceptIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    translit_svc.record_accept(db, user, body.roman, body.assamese)
    return {"ok": True}


@router.post("/detect-lang")
def detect(body: ProfileTextIn, user: User = Depends(current_user)):
    return {"lang": detect_lang(body.text, user.preferred_lang)}


# ── Placement cell ──────────────────────────────────────────────────────────
@router.get("/admin/cohort")
def admin_cohort(lang: str | None = None, user: User = Depends(require_role("placement_officer", "admin")),
                 db: Session = Depends(get_db)):
    return job_svc.cohort(db, user, resolve_lang(lang, user))


@router.get("/admin/students")
def admin_students(lang: str | None = None, user: User = Depends(require_role("placement_officer", "admin")),
                   db: Session = Depends(get_db)):
    """Students who chose to share with the placement cell (consented only)."""
    return job_svc.cohort_students(db, user, resolve_lang(lang, user))


@router.get("/admin/openings")
def admin_openings(user: User = Depends(require_role("placement_officer", "admin")), db: Session = Depends(get_db)):
    return job_svc.openings(db, user)


@router.get("/admin/cohort.csv", response_class=PlainTextResponse)
def admin_cohort_csv(lang: str | None = None, user: User = Depends(require_role("placement_officer", "admin")),
                     db: Session = Depends(get_db)):
    """Aggregated cohort data only (no personal rows)."""
    return PlainTextResponse(job_svc.cohort_csv(db, user, resolve_lang(lang, user)), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=career-setu-cohort.csv"})


@router.post("/admin/market/refresh", status_code=202)
def admin_market_refresh(background: BackgroundTasks, source: str = Query(default="sample"),
                         user: User = Depends(require_role("placement_officer", "admin")), db: Session = Depends(get_db)):
    """Start a market-data refresh in the background; returns the run id. Sources: sample | rss | api."""
    from ..models import MarketRun
    if source not in market_svc.SOURCES:
        raise AppError("validation_error", detail="source")
    run = MarketRun(started_by=user.id, source=source, is_sample=source == "sample")
    db.add(run)
    db.commit()
    background.add_task(market_svc.execute_run, run.id)
    return market_svc.run_view(run)


@router.get("/admin/market/runs")
def admin_market_runs(user: User = Depends(require_role("placement_officer", "admin")), db: Session = Depends(get_db)):
    from ..models import MarketRun
    rows = db.execute(select(MarketRun).order_by(MarketRun.started_at.desc()).limit(10)).scalars().all()
    return [market_svc.run_view(r) for r in rows]


@router.post("/admin/jobs", status_code=201)
def admin_post_job(body: AdminJobIn, user: User = Depends(require_role("placement_officer", "admin")),
                   db: Session = Depends(get_db)):
    return job_svc.post_job(db, user, body.model_dump())


@router.get("/admin/drift")
def admin_drift(user: User = Depends(require_role("placement_officer", "admin")), db: Session = Depends(get_db)):
    """Bengali-drift badge data for the admin view (spec section 3, rule 4)."""
    row = db.execute(text("SELECT count(*) FILTER (WHERE lang = 'as') AS total, "
                          "count(*) FILTER (WHERE lang = 'as' AND drift_flag) AS drift FROM llm_calls")).first()
    return {"assamese_calls": int(row.total or 0), "drift_flags": int(row.drift or 0)}


# ── Mock interview ──────────────────────────────────────────────────────────
@router.post("/interview/questions")
def interview_questions(body: InterviewQIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    return interview_svc.questions(db, user, resolve_lang(body.lang, user), _uuid(body.role_id) if body.role_id else None)


@router.post("/interview/feedback")
def interview_feedback(body: InterviewFeedbackIn, user: User = Depends(ai_user), db: Session = Depends(get_db)):
    check_ai(str(user.id))
    return interview_svc.feedback(db, user, resolve_lang(body.lang, user), _uuid(body.role_id) if body.role_id else None,
                                  body.question, body.tip, body.answer)
