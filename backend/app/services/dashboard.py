"""Student placement-readiness dashboard (PS-02 feature 6) and roadmap progress.

Every number here is computed in code from stored rows; no LLM is involved, so the dashboard shows the same numbers
in Assamese and English. Readiness (weights versioned in `readiness_configs`, documented in docs/READINESS.md):

    readiness = 0.50 x latest role score + 0.25 x roadmap progress + 0.15 x profile completeness
              + 0.10 x application activity            (each component 0-100)
"""
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..core.errors import AppError
from ..models import (
    Application, ReadinessConfig, Resume, ResumeScore, ResumeSkill, Roadmap, RoadmapProgress, Role, RoleSkill,
    SkillTaxonomy, StudentProfile, User,
)
from ..scoring.engine import _round2
from . import resumes as resume_svc

DEFAULT_WEIGHTS = {"role_score": 0.50, "roadmap_progress": 0.25, "profile_completeness": 0.15,
                   "application_activity": 0.10}
STAGES = ("saved", "drafted", "applied", "screening", "interview", "offer", "rejected")
# Application activity: points per application by how far it got, capped at 100.
STAGE_POINTS = {"saved": 10, "drafted": 20, "applied": 35, "screening": 40, "interview": 50, "offer": 60, "rejected": 35}


# ── Roadmap progress ────────────────────────────────────────────────────────
def _own_roadmap(db: Session, user: User, roadmap_id: uuid.UUID) -> Roadmap:
    rm = db.get(Roadmap, roadmap_id)
    if not rm or rm.user_id != user.id:
        raise AppError("not_found")
    return rm


def goal_count(rm: Roadmap) -> int:
    return sum(len(w.get("goals") or []) for w in rm.plan or [])


def progress_view(db: Session, rm: Roadmap) -> dict:
    rows = db.execute(select(RoadmapProgress).where(RoadmapProgress.roadmap_id == rm.id)).scalars().all()
    total = goal_count(rm)
    done = [{"week": r.week, "goal_index": r.goal_index, "done_at": r.done_at.isoformat()} for r in rows]
    return {"roadmap_id": str(rm.id), "done": done, "total_goals": total, "done_goals": len(done),
            "percent": _round2(100.0 * len(done) / total) if total else 0.0}


def get_progress(db: Session, user: User, roadmap_id: uuid.UUID) -> dict:
    return progress_view(db, _own_roadmap(db, user, roadmap_id))


def set_progress(db: Session, user: User, roadmap_id: uuid.UUID, week: int, goal_index: int, done: bool) -> dict:
    rm = _own_roadmap(db, user, roadmap_id)
    wk = next((w for w in rm.plan or [] if int(w.get("week", 0)) == week), None)
    if not wk or not (0 <= goal_index < len(wk.get("goals") or [])):
        raise AppError("validation_error", detail="goal")
    existing = db.execute(select(RoadmapProgress).where(
        RoadmapProgress.roadmap_id == rm.id, RoadmapProgress.week == week, RoadmapProgress.goal_index == goal_index)
    ).scalar_one_or_none()
    if done and not existing:
        db.add(RoadmapProgress(user_id=user.id, roadmap_id=rm.id, week=week, goal_index=goal_index))
    elif not done and existing:
        db.execute(delete(RoadmapProgress).where(RoadmapProgress.id == existing.id))
    db.commit()
    return progress_view(db, rm)


# ── Readiness parts ─────────────────────────────────────────────────────────
def readiness_config(db: Session) -> tuple[dict, int]:
    row = db.execute(select(ReadinessConfig).order_by(ReadinessConfig.version.desc()).limit(1)).scalar_one_or_none()
    if not row:
        return dict(DEFAULT_WEIGHTS), 0
    return {k: float(row.weights.get(k, 0.0)) for k in DEFAULT_WEIGHTS}, row.version


def readiness_total(parts: dict[str, float], weights: dict[str, float]) -> float:
    """Weighted sum of 0-100 parts. Pure function: the same inputs always give the same number."""
    wsum = sum(weights.values()) or 1.0
    return _round2(max(0.0, min(100.0, sum(parts[k] * weights[k] for k in DEFAULT_WEIGHTS) / wsum)))


def profile_items(user: User, prof: StudentProfile | None, resume: Resume | None, n_skills: int) -> list[dict]:
    return [
        {"key": "name", "ok": bool(user.full_name and user.full_name.strip())},
        {"key": "institution", "ok": bool(user.institution_id)},
        {"key": "education", "ok": bool(prof and (prof.degree or prof.branch))},
        {"key": "grad_year", "ok": bool(prof and prof.grad_year)},
        {"key": "resume", "ok": resume is not None},
        {"key": "skills", "ok": n_skills >= 5},
        {"key": "target_role", "ok": bool(prof and prof.target_role_ids)},
        {"key": "location", "ok": bool(prof and prof.location_pref)},
    ]


def activity_score(stage_counts: dict[str, int]) -> float:
    return float(min(100, sum(STAGE_POINTS.get(s, 0) * n for s, n in stage_counts.items())))


def _streak(days: set[date], today: date) -> int:
    n, d = 0, today if today in days else today - timedelta(days=1)
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


# ── Dashboard ───────────────────────────────────────────────────────────────
def dashboard(db: Session, user: User, lang: str, role_id: uuid.UUID | None = None) -> dict:
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    resume_ids = [r for r in db.execute(select(Resume.id).where(Resume.user_id == user.id)).scalars()]
    have = set()
    if resume:
        have = {r.skill_id for r in db.execute(select(ResumeSkill).where(ResumeSkill.resume_id == resume.id)).scalars()}

    scores = db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(resume_ids))
                        .order_by(ResumeScore.created_at)).scalars().all() if resume_ids else []
    scored_roles = list(dict.fromkeys(s.role_id for s in reversed(scores)))
    target = role_id or (prof.target_role_ids[0] if prof and prof.target_role_ids else None) or (scored_roles[0] if scored_roles else None)
    role = db.get(Role, target) if target else None
    t = (lambda r: r.title_as if lang == "as" else r.title_en)

    role_scores = [s for s in scores if role and s.role_id == role.id]
    latest = role_scores[-1] if role_scores else None
    from ..models import AssessmentSnapshot
    trend = []
    if role:   # assessment history (includes labelled demo history), else the scores themselves
        snaps = db.execute(select(AssessmentSnapshot).where(AssessmentSnapshot.user_id == user.id,
                                                            AssessmentSnapshot.role_id == role.id)
                           .order_by(AssessmentSnapshot.created_at)).scalars().all()
        trend = [{"date": s.created_at.isoformat(), "total": float(s.total)} for s in snaps][-12:]
    if not trend:
        trend = [{"date": s.created_at.isoformat(), "total": float(s.total)} for s in role_scores][-12:]

    roadmap = None
    if role:
        roadmap = db.execute(select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.role_id == role.id)
                             .order_by(Roadmap.created_at.desc()).limit(1)).scalar_one_or_none()
    rprog = progress_view(db, roadmap) if roadmap else None

    apps = db.execute(select(Application.stage, func.count()).where(Application.user_id == user.id)
                      .group_by(Application.stage)).all()
    stage_counts = {s: 0 for s in STAGES}
    for s, n in apps:
        stage_counts[s] = int(n)

    items = profile_items(user, prof, resume, len(have))
    completeness = _round2(100.0 * sum(1 for i in items if i["ok"]) / len(items))
    parts = {
        "role_score": float(latest.total) if latest else 0.0,
        "roadmap_progress": float(rprog["percent"]) if rprog else 0.0,
        "profile_completeness": completeness,
        "application_activity": activity_score(stage_counts),
    }
    weights, version = readiness_config(db)
    readiness = readiness_total(parts, weights)

    # Skill coverage by category for the target role (confirmed resume skills vs. the role's weighted skills).
    coverage = []
    if role:
        rows = db.execute(select(RoleSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)
                          .where(RoleSkill.role_id == role.id)).all()
        cats: dict[str, list[float]] = {}
        for rs, sk in rows:
            c = cats.setdefault(sk.category or "other", [0.0, 0.0])
            c[1] += float(rs.weight)
            if sk.id in have:
                c[0] += float(rs.weight)
        coverage = [{"category": k, "percent": _round2(100.0 * v[0] / v[1]) if v[1] else 0.0}
                    for k, v in sorted(cats.items())]

    # Weekly streak: days with at least one roadmap goal ticked.
    since = datetime.now(UTC) - timedelta(days=60)
    ticks = db.execute(select(RoadmapProgress.done_at).where(RoadmapProgress.user_id == user.id,
                                                             RoadmapProgress.done_at >= since)).scalars().all()
    days = {d.astimezone(UTC).date() for d in ticks}
    today = datetime.now(UTC).date()
    week = [{"date": (today - timedelta(days=i)).isoformat(), "active": (today - timedelta(days=i)) in days}
            for i in range(6, -1, -1)]

    return {
        "readiness": {"score": readiness, "parts": parts, "weights": weights, "config_version": version},
        "role": ({"id": str(role.id), "title": t(role), "title_en": role.title_en} if role else None),
        "roles_scored": [{"id": str(r), "title": t(db.get(Role, r))} for r in scored_roles],
        "latest_score": ({"id": str(latest.id), "total": float(latest.total),
                          "created_at": latest.created_at.isoformat()} if latest else None),
        "trend": trend,
        "skill_coverage": coverage,
        "skills_confirmed": len(have),
        "roadmap": ({"id": str(roadmap.id), "weeks": len(roadmap.plan or []), "lang": roadmap.lang, **rprog}
                    if roadmap else None),
        "applications": stage_counts,
        "profile": {"percent": completeness, "items": items},
        "streak": {"days": _streak(days, today), "week": week},
        "next_actions": next_actions(lang, resume, latest, roadmap, rprog, stage_counts, items),
        "has_resume": resume is not None,
    }


# Bilingual action texts (fixed templates: short UI strings, no AI needed for them).
ACTIONS = {
    "onboard": ("Tell us about yourself or upload a resume", "নিজৰ বিষয়ে লিখক বা ৰিজিউমে আপলোড কৰক"),
    "pick_role": ("Choose a target role and get your score", "এটা লক্ষ্য পদ বাছক আৰু আপোনাৰ স্ক'ৰ চাওক"),
    "roadmap": ("Turn your gaps into a week-by-week roadmap", "আপোনাৰ অভাৱবোৰক সপ্তাহে সপ্তাহে পথ-নক্সালৈ সলনি কৰক"),
    "continue_week": ("Finish week {week} of your roadmap", "আপোনাৰ পথ-নক্সাৰ সপ্তাহ {week} সম্পূৰ্ণ কৰক"),
    "apply": ("Save or apply to a matching job", "মিল থকা এটা চাকৰি ছেভ কৰক বা আবেদন কৰক"),
    "profile": ("Complete your profile", "আপোনাৰ প্ৰ'ফাইল সম্পূৰ্ণ কৰক"),
}


def _act(code: str, lang: str, href: str, gain: float | None = None, **fmt) -> dict:
    en, as_ = ACTIONS[code]
    return {"code": code, "title": (as_ if lang == "as" else en).format(**fmt), "href": href, "gain": gain}


def next_actions(lang, resume, latest, roadmap, rprog, stage_counts, items) -> list[dict]:
    """Top 3: the biggest simulated score gains first (from the score's own top fixes), then incomplete steps."""
    out: list[dict] = []
    if not resume:
        return [_act("onboard", lang, "/onboarding")]
    if not latest:
        out.append(_act("pick_role", lang, "/role"))
    else:
        for f in (latest.top_fixes or [])[:2]:
            out.append({"code": f["code"], "title": f["title_as"] if lang == "as" else f["title_en"],
                        "href": f"/score/{latest.id}", "gain": f["gain"]})
        if not roadmap:
            out.append(_act("roadmap", lang, f"/score/{latest.id}"))
    if roadmap and rprog and rprog["percent"] < 100:
        done = {(d["week"], d["goal_index"]) for d in rprog["done"]}
        week = next((int(w["week"]) for w in roadmap.plan if any((int(w["week"]), i) not in done
                                                                 for i in range(len(w.get("goals") or [])))), None)
        if week:
            out.append(_act("continue_week", lang, f"/roadmap/{roadmap.id}", week=week))
    if sum(stage_counts.values()) == 0:
        out.append(_act("apply", lang, "/jobs"))
    if any(not i["ok"] for i in items):
        out.append(_act("profile", lang, "/settings"))
    return out[:3]


# ── Progress over time (assessment snapshots) ───────────────────────────────
def progress(db: Session, user: User, lang: str, role_id: uuid.UUID | None = None) -> dict:
    from ..models import AssessmentSnapshot
    rows = db.execute(select(AssessmentSnapshot).where(AssessmentSnapshot.user_id == user.id)
                      .order_by(AssessmentSnapshot.created_at)).scalars().all()
    roles_seen = list(dict.fromkeys(r.role_id for r in reversed(rows)))
    prof = db.get(StudentProfile, user.id)
    target = role_id or (prof.target_role_ids[0] if prof and prof.target_role_ids and prof.target_role_ids[0] in roles_seen
                         else (roles_seen[0] if roles_seen else None))
    series = [r for r in rows if r.role_id == target]
    points = []
    for i, r in enumerate(series):
        prev = series[i - 1] if i else None
        points.append({"id": str(r.id), "date": r.created_at.isoformat(), "total": float(r.total),
                       "readiness": float(r.readiness) if r.readiness is not None else None,
                       "delta": _round2(float(r.total) - float(prev.total)) if prev else None,
                       "readiness_delta": (_round2(float(r.readiness) - float(prev.readiness))
                                           if prev and r.readiness is not None and prev.readiness is not None else None),
                       "components": r.components, "is_demo": r.is_demo})
    role = db.get(Role, target) if target else None
    t = (lambda x: x.title_as if lang == "as" else x.title_en)
    first, last = (points[0], points[-1]) if points else (None, None)
    return {"role": {"id": str(role.id), "title": t(role)} if role else None,
            "roles": [{"id": str(r), "title": t(db.get(Role, r))} for r in roles_seen],
            "points": points,
            "since_last": last["delta"] if last else None,
            "since_first": _round2(last["total"] - first["total"]) if points and len(points) > 1 else None,
            "readiness_since_last": last["readiness_delta"] if last else None,
            "has_demo": any(p["is_demo"] for p in points)}
