"""Student placement-readiness dashboard and roadmap progress.

Every number here is computed in code from stored rows; no LLM is involved, so the dashboard shows the same numbers
in Assamese and English. Readiness v2 (weights versioned in `readiness_configs`; why v1 was replaced:
docs/SCORING_REVIEW.md):

    readiness = 0.30 skill compatibility + 0.20 practical experience + 0.15 resume quality + 0.10 academics
              + 0.10 interview preparation + 0.15 job-market fit                 (each part 0-100)

A part with no data yet counts 0 and is marked "not measured" with what to do; it is never guessed. Profile
completeness, skill compatibility, resume quality and readiness are reported separately: they measure different things.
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

DEFAULT_WEIGHTS = {"skill_compatibility": 0.30, "practical_experience": 0.20, "resume_quality": 0.15,
                   "academics": 0.10, "interview_preparation": 0.10, "market_fit": 0.15}
V1_KEYS = ("role_score", "roadmap_progress", "profile_completeness", "application_activity")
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
    if not row or not all(k in row.weights for k in DEFAULT_WEIGHTS):
        return dict(DEFAULT_WEIGHTS), (row.version if row and all(k in row.weights for k in DEFAULT_WEIGHTS) else 2)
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


# ── Readiness v2 parts ──────────────────────────────────────────────────────
def academics_score(cgpa, scale, backlogs) -> float | None:
    """CGPA as a share of its scale, with 50% of the scale mapped to 0 and the full scale to 100 (a pass-level
    CGPA earns little), minus 15 points per active backlog (many campus drives ask for none). None = not given."""
    if cgpa is None:
        return None
    scale = float(scale or (100 if float(cgpa) > 10 else 10))
    share = max(0.0, min(1.0, float(cgpa) / scale))
    return _round2(max(0.0, min(100.0, (share - 0.5) / 0.5 * 100.0 - 15.0 * int(backlogs or 0))))


def experience_score(n_projects: int, n_internships: int, n_hackathons: int, evidence_strength: float | None) -> float:
    """Practical experience: what the student has built or done (projects 25 each up to 2, internships/jobs 40 each,
    hackathons 10, capped at 100), averaged with the resume's evidence strength when a score exists."""
    counts = min(100.0, 25.0 * min(n_projects, 2) + 40.0 * n_internships + 10.0 * min(n_hackathons, 2))
    return _round2(counts if evidence_strength is None else 0.5 * counts + 0.5 * float(evidence_strength))


def interview_score(ratings: list[int], phase_done_pct: float | None) -> float:
    """Mock-interview practice: mean rating (1-5 -> 20-100) scaled by how many answers were practised (5 = full),
    blended 60/40 with the interview and placement phases of the roadmap ticked off."""
    practice = (sum(ratings) / len(ratings) * 20.0) * min(1.0, len(ratings) / 5.0) if ratings else 0.0
    return _round2(0.6 * practice + 0.4 * float(phase_done_pct or 0.0))


def resume_quality(components: dict | None) -> float | None:
    """Resume quality (independent of the role): mean of parseability, completeness and clarity of the latest score."""
    if not components:
        return None
    keys = ("parseability", "completeness", "language_clarity")
    vals = [float(components[k]["score"]) for k in keys if isinstance(components.get(k), dict)]
    return _round2(sum(vals) / len(vals)) if vals else None


def _profile_counts(prof: StudentProfile | None, resume) -> dict:
    d = (prof.details if prof else None) or {}
    sections = set(((resume.parsed or {}).get("sections") or {}).keys()) if resume else set()
    text = (resume.raw_text or "").lower() if resume else ""
    projects = len(d.get("projects") or []) or (1 if "projects" in sections else 0)
    internships = len(d.get("internships") or []) + len(d.get("experience") or [])
    if not internships and ("experience" in sections or "intern" in text):
        internships = 1
    return {"projects": projects, "internships": internships, "hackathons": len(d.get("hackathons") or []),
            "certifications": len(d.get("certifications") or [])}


def _phase_progress(rm: Roadmap | None, rprog: dict | None, keys=("interview", "placement")) -> float | None:
    if not rm or not rprog:
        return None
    done = {(x["week"], x["goal_index"]) for x in rprog["done"]}
    weeks = [w for w in rm.plan or [] if w.get("key") in keys]
    total = sum(len(w.get("goals") or []) for w in weeks)
    if not total:
        return None
    return 100.0 * sum(1 for w in weeks for i in range(len(w.get("goals") or [])) if (int(w["week"]), i) in done) / total


def readiness_parts(db: Session, user: User, role: Role | None, *, include_market: bool = True) -> dict:
    """Every readiness part with its value (0-100 or None = not measured) and the facts it came from."""
    from ..models import InterviewAttempt
    from . import gap as gap_svc
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    latest = None
    if resume and role:
        latest = db.execute(select(ResumeScore).where(ResumeScore.resume_id == resume.id, ResumeScore.role_id == role.id)
                            .order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
    comps = latest.components if latest else None
    gap = None
    if role and (resume or (prof and (prof.details or {}))):
        try:
            gap = gap_svc.compute_gap(db, user, role, score=latest)
        except AppError:
            gap = None
    counts = _profile_counts(prof, resume)
    ev = float(comps["evidence_strength"]["score"]) if comps and isinstance(comps.get("evidence_strength"), dict) else None
    roadmap = db.execute(select(Roadmap).where(Roadmap.user_id == user.id, *( [Roadmap.role_id == role.id] if role else []))
                         .order_by(Roadmap.created_at.desc()).limit(1)).scalar_one_or_none()
    rprog = progress_view(db, roadmap) if roadmap else None
    ratings = [a.rating for a in db.execute(select(InterviewAttempt).where(InterviewAttempt.user_id == user.id)
                                            .order_by(InterviewAttempt.created_at.desc()).limit(10)).scalars()]
    market = None
    if include_market:
        try:
            from .jobs import market_insights
            market = market_insights(db, user)
        except Exception:  # noqa: BLE001 - jobs unavailable: market fit stays "not measured"
            market = None
    top5 = [j["fit"] for j in (market or {}).get("best", [])]
    parts = {
        "skill_compatibility": gap["skill_compatibility"] if gap else None,
        "practical_experience": experience_score(counts["projects"], counts["internships"], counts["hackathons"], ev)
        if (resume or prof) else None,
        "resume_quality": resume_quality(comps),
        "academics": academics_score(prof.cgpa if prof else None, prof.cgpa_scale if prof else None,
                                     prof.backlogs if prof else None),
        "interview_preparation": interview_score(ratings, _phase_progress(roadmap, rprog)),
        "market_fit": (market or {}).get("average_fit_top10") if market and market.get("best") else None,
    }
    return {"parts": parts, "gap": gap, "latest": latest, "counts": counts, "roadmap": roadmap, "rprog": rprog,
            "ratings": ratings, "market": market, "resume": resume, "profile": prof, "top5": top5}


def readiness_from(parts: dict, weights: dict) -> dict:
    measured = {k: v for k, v in parts.items() if v is not None}
    score = readiness_total({k: (parts[k] if parts[k] is not None else 0.0) for k in DEFAULT_WEIGHTS}, weights)
    coverage = _round2(100.0 * sum(weights[k] for k in measured) / (sum(weights.values()) or 1.0))
    return {"score": score, "coverage": coverage,
            "breakdown": [{"key": k, "value": parts[k], "weight": weights[k], "measured": parts[k] is not None,
                           "points": _round2((parts[k] or 0.0) * weights[k])} for k in DEFAULT_WEIGHTS]}


def readiness_snapshot(db: Session, user: User, role_id: uuid.UUID | None = None, *, include_market: bool = False) -> dict:
    """Compact readiness for the counsellor and assessment history (no job fetching unless asked)."""
    prof = db.get(StudentProfile, user.id)
    rid = role_id or (prof.target_role_ids[0] if prof and prof.target_role_ids else None)
    role = db.get(Role, rid) if rid else None
    r = readiness_parts(db, user, role, include_market=include_market)
    weights, _ = readiness_config(db)
    out = readiness_from(r["parts"], weights)
    weakest = sorted([b for b in out["breakdown"]], key=lambda b: (b["value"] if b["value"] is not None else -1))[:2]
    return {"score": out["score"], "coverage": out["coverage"], "role": role.title_en if role else None,
            "weakest": [{"part": b["key"], "value": b["value"]} for b in weakest]}


# ── Dashboard ───────────────────────────────────────────────────────────────
def dashboard(db: Session, user: User, lang: str, role_id: uuid.UUID | None = None, *, include_market: bool = True) -> dict:
    from .profile import completeness as profile_completeness, proficiency
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    resume_ids = [r for r in db.execute(select(Resume.id).where(Resume.user_id == user.id)).scalars()]
    scores = db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(resume_ids))
                        .order_by(ResumeScore.created_at)).scalars().all() if resume_ids else []
    scored_roles = list(dict.fromkeys(s.role_id for s in reversed(scores)))
    target = role_id or (prof.target_role_ids[0] if prof and prof.target_role_ids else None) or (scored_roles[0] if scored_roles else None)
    role = db.get(Role, target) if target else None
    t = (lambda r: r.title_as if lang == "as" else r.title_en)

    r = readiness_parts(db, user, role, include_market=include_market)
    weights, version = readiness_config(db)
    ready = readiness_from(r["parts"], weights)
    latest, gap, roadmap, rprog, market = r["latest"], r["gap"], r["roadmap"], r["rprog"], r["market"]

    role_scores = [s for s in scores if role and s.role_id == role.id]
    from ..models import AssessmentSnapshot
    trend = []
    if role:
        snaps = db.execute(select(AssessmentSnapshot).where(AssessmentSnapshot.user_id == user.id,
                                                            AssessmentSnapshot.role_id == role.id)
                           .order_by(AssessmentSnapshot.created_at)).scalars().all()
        trend = [{"date": s.created_at.isoformat(), "total": float(s.total),
                  "readiness": float(s.readiness) if s.readiness is not None else None} for s in snaps][-12:]
    if not trend:
        trend = [{"date": s.created_at.isoformat(), "total": float(s.total), "readiness": None} for s in role_scores][-12:]

    apps = db.execute(select(Application.stage, func.count()).where(Application.user_id == user.id)
                      .group_by(Application.stage)).all()
    stage_counts = {s: 0 for s in STAGES}
    for st, n in apps:
        stage_counts[st] = int(n)

    have_rows = resume_svc.resume_view(db, resume)["skills"] if resume else []
    comp_profile = profile_completeness(user, prof, resume is not None)

    # Technical readiness
    technical = None
    if gap:
        g = gap["groups"]
        technical = {
            "skills": [{"name_en": s["name_en"], "name_as": s["name_as"], "proficiency": proficiency(s["level"], s["evidence_line"]),
                        "evidence_line": s["evidence_line"]} for s in have_rows][:30],
            "possessed": [x["name_en"] for x in g["possessed"]],
            "partial": [{"name": x["name_en"], "why": x["why"], "via": x.get("via")} for x in g["partial"]],
            "missing": [x["name_en"] for x in g["missing"]], "optional": [x["name_en"] for x in g["optional"]][:6],
            "compatibility": gap["skill_compatibility"], "weeks_to_ready": gap["estimate"]["weeks_to_ready"],
        }
    elif have_rows:
        technical = {"skills": [{"name_en": s["name_en"], "name_as": s["name_as"], "proficiency": proficiency(s["level"], s["evidence_line"]),
                                 "evidence_line": s["evidence_line"]} for s in have_rows][:30],
                     "possessed": [], "partial": [], "missing": [], "optional": [], "compatibility": None,
                     "weeks_to_ready": None}

    # Resume readiness
    resume_block = None
    if resume:
        comps = latest.components if latest else {}
        missing_info = [i["key"] for i in ((comps.get("completeness") or {}).get("details") or {}).get("items", [])
                        if not i["ok"]] if comps else []
        parse_issues = [i["key"] for i in ((comps.get("parseability") or {}).get("details") or {}).get("items", [])
                        if not i["ok"]] if comps else []
        strengths = [m["name_en"] for m in ((comps.get("_meta") or {}).get("matched_skills") or [])
                     if m.get("how") == "confirmed"][:6] if comps else []
        resume_block = {
            "id": str(resume.id), "label": resume.label, "quality": r["parts"]["resume_quality"],
            "sections": sorted(((resume.parsed or {}).get("sections") or {}).keys()),
            "missing_info": missing_info, "parse_issues": parse_issues, "strengths": strengths,
            "suggestions": [{"title": f["title_as"] if lang == "as" else f["title_en"], "gain": f["gain"],
                             "code": f["code"]} for f in (latest.top_fixes if latest else [])][:4],
            "scored": latest is not None,
        }

    # Career progress
    progress_block = None
    if roadmap and rprog:
        done = {(x["week"], x["goal_index"]) for x in rprog["done"]}
        current = next((w for w in roadmap.plan if any((int(w["week"]), i) not in done
                                                       for i in range(len(w.get("goals") or [])))), None)
        progress_block = {
            "roadmap_id": str(roadmap.id), "percent": rprog["percent"], "done": rprog["done_goals"],
            "total": rprog["total_goals"], "format": roadmap.gaps.get("format", "weeks_v1"),
            "current_phase": {"n": int(current["week"]), "title": current.get("focus"), "key": current.get("key")}
            if current else None,
            "pending": [g for i, g in enumerate((current or {}).get("goals") or []) if (int(current["week"]), i) not in done][:4]
            if current else [],
            "phases": [{"n": int(w["week"]), "title": w.get("focus"), "key": w.get("key"),
                        "done": sum(1 for i in range(len(w.get("goals") or [])) if (int(w["week"]), i) in done),
                        "total": len(w.get("goals") or [])} for w in roadmap.plan],
        }
    selected = [{"id": str(x), "title": t(db.get(Role, x))} for x in (prof.target_role_ids or [])] if prof else []

    # Job-market readiness (real FreeHire postings only)
    market_block = None
    if market is not None:
        market_block = {k: market[k] for k in ("jobs_considered", "relevant_jobs", "average_fit_top10", "best",
                                                "most_demanded", "frequently_missing")}

    ins = insights(lang, r, gap, latest, roadmap, progress_block, market_block, comp_profile, role)
    return {
        "readiness": {"score": ready["score"], "coverage": ready["coverage"], "breakdown": ready["breakdown"],
                      "parts": r["parts"], "weights": weights, "config_version": version},
        "role": ({"id": str(role.id), "title": t(role), "title_en": role.title_en} if role else None),
        "selected_roles": selected,
        "roles_scored": [{"id": str(x), "title": t(db.get(Role, x))} for x in scored_roles],
        "latest_score": ({"id": str(latest.id), "total": float(latest.total),
                          "created_at": latest.created_at.isoformat()} if latest else None),
        "measures": {"profile_completeness": comp_profile["percent"],
                     "skill_compatibility": r["parts"]["skill_compatibility"],
                     "resume_quality": r["parts"]["resume_quality"], "role_fit_score": float(latest.total) if latest else None,
                     "placement_readiness": ready["score"]},
        "trend": trend,
        "technical": technical,
        "resume": resume_block,
        "career_progress": progress_block,
        "market": market_block,
        "counts": r["counts"],
        "interview": {"answers": len(r["ratings"]),
                      "average_rating": round(sum(r["ratings"]) / len(r["ratings"]), 1) if r["ratings"] else None},
        "skills_confirmed": len(have_rows),
        "roadmap": ({"id": str(roadmap.id), "weeks": len(roadmap.plan or []), "lang": roadmap.lang, **rprog}
                    if roadmap else None),
        "applications": stage_counts,
        "profile": {"percent": comp_profile["percent"], "sections": comp_profile["sections"]},
        "insights": ins,
        "next_actions": [{"code": x["code"], "title": x["title"], "href": x["href"], "gain": None} for x in ins[:3]],
        "has_resume": resume is not None,
    }


# Bilingual insight texts: short fixed templates filled with the student's own data (no AI needed for them).
INSIGHTS = {
    "onboard": ("Upload your resume so we can analyse your skills", "আপোনাৰ দক্ষতা বিশ্লেষণ কৰিবলৈ ৰিজিউমে আপলোড কৰক"),
    "pick_role": ("Choose a target role to see your skill gaps", "আপোনাৰ দক্ষতাৰ অভাৱ চাবলৈ এটা লক্ষ্য পদ বাছক"),
    "learn": ("Learn {skill}: a must-have for {role} that you do not show yet",
              "{skill} শিকক: {role} পদৰ বাবে ই অত্যাৱশ্যকীয়, কিন্তু আপোনাৰ ৰিজিউমত নাই"),
    "transfer": ("Turn your {via} into {skill}: you are partly there already",
                 "আপোনাৰ {via}ৰ জ্ঞানক {skill}লৈ আগুৱাই নিয়ক: আপুনি ইতিমধ্যে আধা বাট আগুৱাইছে"),
    "market_skill": ("{skill} appears in {n} of the jobs fetched for you and is missing from your profile",
                     "আপোনাৰ বাবে অনা চাকৰিবোৰৰ {n} টাত {skill} বিচাৰিছে, কিন্তু আপোনাৰ প্ৰ'ফাইলত নাই"),
    "project": ("Build a practical project and add it to your resume: you list none yet",
                "এটা ব্যৱহাৰিক প্ৰকল্প কৰি ৰিজিউমত যোগ কৰক: এতিয়ালৈকে এটাও নাই"),
    "signal": ("Add {label}: recruiters for {role} look for it", "{label} যোগ কৰক: {role} পদৰ নিযুক্তিকাৰীয়ে ইয়াক বিচাৰে"),
    "resume_fix": ("Resume: {title} (+{gain} points)", "ৰিজিউম: {title} (+{gain} পইণ্ট)"),
    "roadmap": ("Turn your gaps into a phased learning roadmap", "আপোনাৰ অভাৱবোৰক পৰ্যায়ক্ৰমিক শিক্ষাৰ পথ-নক্সালৈ সলনি কৰক"),
    "continue": ("Continue phase {n} of your roadmap: {task}", "আপোনাৰ পথ-নক্সাৰ পৰ্যায় {n} আগবঢ়াওক: {task}"),
    "interview": ("Practise a mock interview: interview preparation is your weakest part",
                  "এটা mock interview অনুশীলন কৰক: সাক্ষাৎকাৰৰ প্ৰস্তুতি আপোনাৰ আটাইতকৈ দুৰ্বল অংশ"),
    "apply": ("Apply to {title} at {company}: {fit}% match", "{company}ৰ {title} পদত আবেদন কৰক: {fit}% মিল"),
    "find_jobs": ("Fetch live jobs that match your profile", "আপোনাৰ প্ৰ'ফাইলৰ লগত মিল থকা লাইভ চাকৰি বিচাৰক"),
    "profile": ("Complete your profile ({pct}%): add {what}", "আপোনাৰ প্ৰ'ফাইল সম্পূৰ্ণ কৰক ({pct}%): {what} যোগ কৰক"),
}
SECTION_NAMES = {"personal": ("phone and location", "ফোন আৰু ঠাই"), "academic": ("CGPA and academics", "CGPA আৰু শিক্ষা"),
                 "technical": ("technical skills", "কাৰিকৰী দক্ষতা"), "professional": ("projects and internships", "প্ৰকল্প আৰু ইণ্টাৰ্নশ্বিপ"),
                 "career": ("career preferences", "কেৰিয়াৰৰ পছন্দ"), "resume": ("a resume", "এখন ৰিজিউম")}


def _ins(code: str, lang: str, href: str, kind: str, **fmt) -> dict:
    en, as_ = INSIGHTS[code]
    return {"code": code, "title": (as_ if lang == "as" else en).format(**fmt), "href": href, "kind": kind}


def insights(lang, r, gap, latest, roadmap, prog, market, comp_profile, role) -> list[dict]:
    """What to do next, from the student's own gap, resume, roadmap and job-market data (most important first)."""
    i = 1 if lang == "as" else 0
    out: list[dict] = []
    if not r["resume"]:
        out.append(_ins("onboard", lang, "/profile", "resume"))
    if not role:
        out.append(_ins("pick_role", lang, "/role", "role"))
        return out[:6]
    rt = role.title_as if lang == "as" else role.title_en
    if gap:
        for x in gap["groups"]["missing"][:2]:
            out.append(_ins("learn", lang, f"/gap/{role.id}", "skill", skill=x["name_en"], role=rt))
        tr = next((x for x in gap["groups"]["partial"] if x["why"] == "transferable" and x["must_have"]), None)
        if tr:
            out.append(_ins("transfer", lang, f"/gap/{role.id}", "skill", skill=tr["name_en"], via=tr["via"]))
    if market:
        fm = next((d for d in market["frequently_missing"]
                   if not gap or d["skill"] not in [x["name_en"] for x in gap["groups"]["missing"][:2]]), None)
        if fm and fm["postings"] >= 2:
            out.append(_ins("market_skill", lang, "/jobs", "market", skill=fm["skill"], n=fm["postings"]))
    if r["counts"]["projects"] == 0:
        out.append(_ins("project", lang, f"/gap/{role.id}", "project"))
    elif gap and gap["project_requirements"]:
        sig = gap["project_requirements"][0]
        out.append(_ins("signal", lang, f"/gap/{role.id}", "project", label=sig["label_as" if i else "label_en"], role=rt))
    if latest and latest.top_fixes:
        f = latest.top_fixes[0]
        out.append(_ins("resume_fix", lang, f"/score/{latest.id}", "resume", title=f["title_as" if i else "title_en"],
                        gain=round(f["gain"], 1)))
    if not roadmap:
        out.append(_ins("roadmap", lang, f"/gap/{role.id}", "roadmap"))
    elif prog and prog["current_phase"] and prog["pending"]:
        out.append(_ins("continue", lang, f"/roadmap/{roadmap.id}", "roadmap", n=prog["current_phase"]["n"],
                        task=prog["pending"][0][:90]))
    parts = r["parts"]
    if parts["interview_preparation"] is not None and parts["interview_preparation"] < 30 and \
            (parts["skill_compatibility"] or 0) >= 50:
        out.append(_ins("interview", lang, "/interview", "interview"))
    if market and market["best"]:
        b = market["best"][0]
        if b["fit"] >= 60:
            out.append(_ins("apply", lang, f"/jobs/{b['id']}", "apply", title=b["title"], company=b["company"] or "",
                            fit=round(b["fit"])))
    elif market is not None and not market["best"]:
        out.append(_ins("find_jobs", lang, "/jobs", "market"))
    gaps = [s for s in comp_profile["sections"] if not s["complete"]]
    if gaps and comp_profile["percent"] < 80:
        out.append(_ins("profile", lang, "/profile", "profile", pct=round(comp_profile["percent"]),
                        what=SECTION_NAMES[gaps[0]["key"]][i]))
    return out[:7]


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
