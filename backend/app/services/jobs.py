"""Jobs (M6 seeded), drafts (M8 stretch) and the placement-cell cohort view (M10 basic)."""
from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..core.deps import audit, latest_consent
from ..core.errors import AppError
from ..llm import gateway
from ..llm.untrusted import neutralise_lines, numbered
from ..models import (
    Application, Company, Job, JobSkill, JobSource, OutreachDraft, Resume, ResumeScore, Roadmap, Role, SkillTaxonomy,
    StudentProfile, User,
)
from . import resumes as resume_svc
from .embeddings import embed_one
from .match_factors import factors_for


def _student_skill_ids(db: Session, user: User) -> tuple[set, list[str]]:
    resume = resume_svc.current_resume(db, user.id)
    if not resume:
        return set(), []
    view = resume_svc.resume_view(db, resume)
    return {s["skill_id"] for s in view["skills"]}, [s["name_en"] for s in view["skills"]]


def _job_skills(db: Session, job_ids: list) -> dict:
    out: dict = {}
    rows = db.execute(select(JobSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == JobSkill.skill_id)
                      .where(JobSkill.job_id.in_(job_ids))).all()
    for js, s in rows:
        out.setdefault(js.job_id, []).append({"skill_id": str(s.id), "name_en": s.name_en, "name_as": s.name_as,
                                              "must_have": js.must_have})
    return out


def _fit(have: set, skills: list[dict], transfer: dict | None = None) -> tuple[float, list[str], list[str]]:
    """Weighted overlap with the job's skills (must-haves count double). A missing skill the student covers with a
    transferable related skill (semantic.transferable) earns TRANSFER_CREDIT of its weight but stays in `missing`."""
    from .semantic import TRANSFER_CREDIT
    if not skills:
        return 0.0, [], []
    transfer = transfer or {}
    w = {True: 2.0, False: 1.0}
    total = sum(w[s["must_have"]] for s in skills)
    got = sum(w[s["must_have"]] for s in skills if s["skill_id"] in have)
    got += sum(w[s["must_have"]] * TRANSFER_CREDIT for s in skills if s["skill_id"] not in have and s["skill_id"] in transfer)
    matched = [s["name_en"] for s in skills if s["skill_id"] in have]
    missing = [s["name_en"] for s in sorted(skills, key=lambda s: not s["must_have"]) if s["skill_id"] not in have]
    return 100.0 * got / total, matched, missing


def semantic_skill_fit(similarity: float) -> float:
    """For a posting with no recognisable skills: the embedding similarity between student and posting, with the
    e5 band 0.75-0.90 stretched to 0-100 and capped at 70 (an estimate never beats a real skill match)."""
    return max(0.0, min(70.0, (similarity - 0.75) / 0.15 * 100.0))


def _student_ctx(db: Session, user: User, target: Role | None) -> dict:
    """What the match factors need about the student (profile, target role family, any experience shown)."""
    prof = db.get(StudentProfile, user.id)
    resume = resume_svc.current_resume(db, user.id)
    sections = set(((resume.parsed or {}).get("sections") or {}).keys()) if resume else set()
    text = (resume.raw_text or "").lower() if resume else ""
    return {"degree": prof.degree if prof else None, "branch": prof.branch if prof else None,
            "preferred_location": prof.location_pref if prof else None,
            "has_experience": bool(sections & {"experience", "internship", "internships"}) or "intern" in text,
            "target_role_id": target.id if target else None, "target_family": target.role_family if target else None}


def _factors(ctx: dict, job: Job, skill_fit: float, families: dict) -> dict:
    return factors_for(skill_fit, description=job.description, job_location=job.location, job_role_id=job.role_id,
                       job_family=families.get(job.role_id), **ctx)


def source_facts(job: Job, source_name: str | None) -> dict:
    """What the UI shows about where a posting came from and how fresh it is."""
    m = job.meta or {}
    reality = m.get("reality") or {}
    warn = None
    if reality.get("fake_freshness"):
        warn = "fake_freshness"
    elif (reality.get("repost_count") or 0) >= 3:
        warn = "reposted"
    elif (reality.get("mass_posting_count") or 0) >= 10:
        warn = "mass_posting"
    return {"source": source_name, "is_external": source_name not in (None, "employer"),
            "source_url": m.get("freehire_url"), "employment_type": m.get("employment_type"),
            "seniority": m.get("seniority"), "work_mode": m.get("work_mode"),
            "education_level": m.get("education_level"), "requirements": m.get("requirements") or [],
            "summary": m.get("summary"),
            "experience_years_min": m.get("experience_years_min"), "skills_raw": m.get("skills_raw") or [],
            "freshness": {"class": reality.get("class"), "age_days": reality.get("age_days"),
                          "repost_count": reality.get("repost_count"), "warning": warn} if reality else None}


def _stages(db: Session, user: User) -> dict:
    return {a.job_id: a.stage for a in db.execute(select(Application).where(Application.user_id == user.id)).scalars()}


def recommended(db: Session, user: User, lang: str, *, role_id: str | None = None, location: str | None = None,
                assam_only: bool = False, limit: int = 10, min_fit: float = 0, max_fit: float = 100,
                kind: str | None = None, source: str | None = None, with_reasons: bool = True,
                q: str | None = None, sort: str = "best", offset: int = 0) -> dict:
    """Real postings only (FreeHire, and openings the student's placement cell posted), ranked for this student.

    fit (shown as the match %) = match_factors: 0.60 skills + 0.10 experience + 0.10 education + 0.10 role + 0.10 place.
    rank (sort=best) = 0.45 fit + 0.25 semantic similarity + 0.10 recency + 0.05 Assam employer + 0.15 same role.
    """
    from .freehire import too_senior
    from .semantic import transferable
    have, names = _student_skill_ids(db, user)
    prof = db.get(StudentProfile, user.id)
    target = None
    if role_id:
        try:
            target = db.get(Role, uuid.UUID(role_id))
        except ValueError as exc:
            raise AppError("validation_error", detail="role_id") from exc
    elif prof and prof.target_role_ids:
        target = db.get(Role, prof.target_role_ids[0])
    d = (prof.details if prof else None) or {}
    query_text = " ".join(filter(None, [target.title_en if target else "", " ".join(d.get("preferred_roles") or []),
                                        " ".join(names[:20]), " ".join((prof.interests or []) if prof else [])])) \
        or "graduate job in Assam"
    vec = embed_one(query_text, "query")
    where = ("j.is_live AND (j.expires_at IS NULL OR j.expires_at > now()) "
             "AND j.source_id IN (SELECT id FROM job_sources WHERE name IN ('freehire', 'employer'))")
    params: dict = {"v": str(vec)}
    if location:
        where += " AND j.location ILIKE :loc"
        params["loc"] = f"%{location}%"
    if assam_only:
        where += " AND c.is_assam"
    if kind:
        where += " AND j.meta->>'employment_type' = :kind"
        params["kind"] = kind
    if source:
        where += " AND j.source_id = (SELECT id FROM job_sources WHERE name = :src)"
        params["src"] = source
    if q and q.strip():
        where += " AND (j.title ILIKE :q OR c.name ILIKE :q OR j.description ILIKE :q)"
        params["q"] = f"%{q.strip()[:80]}%"
    base = f"FROM jobs j LEFT JOIN companies c ON c.id = j.company_id WHERE {where}"
    available = int(db.execute(text(f"SELECT count(*) {base}"), params).scalar() or 0)
    rows = db.execute(text(
        f"SELECT j.id, CASE WHEN j.embedding IS NULL THEN NULL ELSE 1 - (j.embedding <=> CAST(:v AS vector)) END AS sim "
        f"{base} ORDER BY (j.embedding IS NULL), j.embedding <=> CAST(:v AS vector) LIMIT 200"), params).all()
    ids = [r.id for r in rows]
    # an imported posting whose embedding is still being computed ranks with a neutral similarity until it arrives
    sims = {r.id: (float(r.sim) if r.sim is not None else 0.8) for r in rows}
    jobs = {j.id: j for j in db.execute(select(Job).where(Job.id.in_(ids))).scalars()} if ids else {}
    comps = {c.id: c for c in db.execute(select(Company)).scalars()}
    sources = {s.id: s.name for s in db.execute(select(JobSource)).scalars()}
    # This app is for students and recent graduates. A placement officer's own openings always stay.
    ids = [i for i in ids if not (sources.get(jobs[i].source_id) == "freehire" and too_senior(jobs[i].title, jobs[i].meta))]
    jskills = _job_skills(db, ids) if ids else {}
    missing_all = {sk["skill_id"] for v in jskills.values() for sk in v if sk["skill_id"] not in have}
    transfer = transferable(db, list(have), list(missing_all)) if have and missing_all else {}
    now = datetime.now(UTC)
    ranked = []
    ctx = _student_ctx(db, user, target)
    families = {r.id: r.role_family for r in db.execute(select(Role)).scalars()}
    factor_by_job, est_by_job, transfer_by_job = {}, {}, {}
    for jid in ids:
        j = jobs[jid]
        skills = jskills.get(jid, [])
        skill_fit, matched, missing = _fit(have, skills, transfer)
        est_by_job[jid] = not skills
        if not skills:
            skill_fit = semantic_skill_fit(sims[jid])
        transfer_by_job[jid] = [{"skill": sk["name_en"], "via": transfer[sk["skill_id"]]["via"]}
                                for sk in skills if sk["skill_id"] in transfer and sk["skill_id"] not in have][:3]
        fm = _factors(ctx, j, skill_fit, families)
        factor_by_job[jid] = fm["factors"]
        fit = fm["fit"]
        age = (now - j.posted_at).days if j.posted_at else 30
        recency = max(0.0, 1 - age / 60)
        comp = comps.get(j.company_id)
        boost = 1.0 if (comp and comp.is_assam) else 0.0
        same_role = 1.0 if (target and j.role_id == target.id) else 0.0
        rank = 0.45 * fit / 100 + 0.25 * sims[jid] + 0.10 * recency + 0.05 * boost + 0.15 * same_role
        if not (min_fit <= fit <= max_fit):
            continue
        ranked.append((rank, j, comp, fit, matched, missing))
    if sort == "recent":
        ranked.sort(key=lambda t: -(t[1].posted_at or now).timestamp())
    elif sort == "fit":
        ranked.sort(key=lambda t: (-t[3], -t[0]))
    else:
        ranked.sort(key=lambda t: -t[0])
    matched_total = len(ranked)
    top = ranked[offset:offset + limit]
    reasons_in = {"student": {"skills": names[:20], "target_role": target.title_en if target else None,
                              "location_pref": prof.location_pref if prof else None},
                  "jobs": [{"id": str(j.id), "title": j.title, "company": c.name if c else "", "location": j.location,
                            "matched_skills": m, "missing_skills": mi[:4], "fit": round(f)} for _, j, c, f, m, mi in top]}
    reasons = {}
    reasons_source = None
    if top and with_reasons:   # the UI lists jobs first (with_reasons=False) and fetches the AI reasons after
        res = gateway.generate("job_reasons", reasons_in, lang, user_id=str(user.id))
        reasons_source = gateway.public_source(res.source)
        valid = {str(j.id) for _, j, *_ in top}
        reasons = {r["id"]: r["reason"] for r in (res.output or {}).get("reasons", []) if r.get("id") in valid}
    out = []
    stages = _stages(db, user)
    for rank, j, c, fit, matched, missing in top:
        next_action = "apply" if fit >= 70 else ("tailor" if fit >= 45 else "learn")
        out.append({"id": str(j.id), "title": j.title, "company": c.name if c else None, "is_assam": bool(c and c.is_assam),
                    "location": j.location, "posted_at": j.posted_at.isoformat() if j.posted_at else None,
                    "fit": round(fit, 1), "rank": round(rank, 4), "matched_skills": matched, "missing_skills": missing,
                    "transferable": transfer_by_job[j.id], "skills_estimated": est_by_job[j.id],
                    "reason": reasons.get(str(j.id)) or "", "next_action": next_action, "original_url": j.original_url,
                    "is_demo": False, "stage": stages.get(j.id), "description_preview": " ".join(j.description.split())[:280],
                    "factors": factor_by_job[j.id],
                    "role_id": str(j.role_id) if j.role_id else None, **source_facts(j, sources.get(j.source_id))})
    empty_reason = None
    if not out:
        total_live = int(db.execute(text("SELECT count(*) FROM jobs j JOIN job_sources s ON s.id = j.source_id "
                                         "WHERE j.is_live AND s.name IN ('freehire', 'employer')")).scalar() or 0)
        empty_reason = "no_jobs_fetched" if total_live == 0 else "no_match"
    return {"jobs": out, "reasons_source": reasons_source, "total": matched_total, "available": available,
            "offset": offset, "has_more": offset + limit < matched_total, "sort": sort, "empty_reason": empty_reason,
            "target_role": target.title_as if (target and lang == "as") else (target.title_en if target else None)}


def market_insights(db: Session, user: User, limit_jobs: int = 200) -> dict:
    """Job-market readiness from the real postings fetched for this student's searches: how many are relevant, the
    best matches, the average match of the top 10, the most demanded skills and which of them the student lacks."""
    from collections import Counter
    res = recommended(db, user, "en", limit=10, with_reasons=False)
    jobs = res["jobs"]
    ids = [uuid.UUID(j["id"]) for j in jobs]
    relevant = [j for j in jobs if j["fit"] >= 40]
    have, _ = _student_skill_ids(db, user)
    # demand: skills across the relevant pool (up to limit_jobs postings close to the student's searches)
    pool = recommended(db, user, "en", limit=min(limit_jobs, 50), with_reasons=False)["jobs"]
    pool_ids = [uuid.UUID(j["id"]) for j in pool]
    js = _job_skills(db, pool_ids) if pool_ids else {}
    demand = Counter(sk["name_en"] for v in js.values() for sk in v)
    have_names = {sk["name_en"] for v in js.values() for sk in v if sk["skill_id"] in have}
    top_demand = [{"skill": n, "postings": c, "have": n in have_names} for n, c in demand.most_common(10)]
    return {"jobs_considered": res["available"], "relevant_jobs": len(relevant),
            "average_fit_top10": round(sum(j["fit"] for j in jobs) / len(jobs), 1) if jobs else None,
            "best": [{k: j[k] for k in ("id", "title", "company", "location", "fit", "missing_skills")} for j in jobs[:3]],
            "most_demanded": top_demand,
            "frequently_missing": [d for d in top_demand if not d["have"]][:5],
            "pool_size": len(pool_ids), "has_ids": bool(ids)}


def job_detail(db: Session, user: User, job_id: uuid.UUID) -> dict:
    j = db.get(Job, job_id)
    if not j:
        raise AppError("not_found")
    src = db.get(JobSource, j.source_id)
    if src and src.name == "freehire":
        from . import freehire
        freehire.recheck(db, j)         # a closed posting stops being live (best effort, at most every 12 h)
    c = db.get(Company, j.company_id) if j.company_id else None
    have, _ = _student_skill_ids(db, user)
    skills = _job_skills(db, [j.id]).get(j.id, [])
    skill_fit, matched, missing = _fit(have, skills)
    prof = db.get(StudentProfile, user.id)
    target = db.get(Role, prof.target_role_ids[0]) if prof and prof.target_role_ids else None
    families = {r.id: r.role_family for r in db.execute(select(Role)).scalars()}
    fm = _factors(_student_ctx(db, user, target), j, skill_fit, families)
    fit = fm["fit"]
    return {"id": str(j.id), "title": j.title, "company": c.name if c else None, "location": j.location,
            "description": j.description, "original_url": j.original_url, "source": src.name if src else None,
            "posted_at": j.posted_at.isoformat() if j.posted_at else None, "fit": round(fit, 1),
            "skills": skills, "matched_skills": matched, "missing_skills": missing,
            "role_id": str(j.role_id) if j.role_id else None, "is_demo": False,
            "salary": (j.meta or {}).get("salary"),
            "stage": _stages(db, user).get(j.id), "is_assam": bool(c and c.is_assam), "factors": fm["factors"],
            "your_skills": _student_skill_ids(db, user)[1], "is_live": j.is_live, **source_facts(j, src.name if src else None)}


def post_job(db: Session, officer: User, body: dict) -> dict:
    src = db.execute(select(JobSource).where(JobSource.name == "employer")).scalar_one_or_none()
    if not src:
        src = JobSource(name="employer", tier=1)
        db.add(src)
        db.flush()
    company = db.execute(select(Company).where(func.lower(Company.name) == body["company"].lower())).scalar_one_or_none()
    if not company:
        company = Company(name=body["company"], website=body.get("original_url"), is_assam=bool(body.get("is_assam", True)))
        db.add(company)
        db.flush()
    dedupe = hashlib.sha256(f"{company.name}|{body['title']}|{body.get('location', '')}".lower().encode()).hexdigest()
    if db.execute(select(Job).where(Job.dedupe_hash == dedupe)).scalar_one_or_none():
        raise AppError("bad_request", detail="duplicate job")
    from .embeddings import embed
    try:
        role_id = uuid.UUID(body["role_id"]) if body.get("role_id") else None
    except ValueError as exc:
        raise AppError("validation_error", detail="role_id") from exc
    job = Job(source_id=src.id, company_id=company.id, title=body["title"], location=body.get("location"),
              description=body["description"], lang=body.get("lang", "en"), original_url=body["original_url"],
              dedupe_hash=dedupe, posted_at=datetime.now(UTC), institution_id=officer.institution_id,
              role_id=role_id,
              embedding=embed([f"{body['title']}. {body['description']}"])[0])
    db.add(job)
    db.flush()
    from . import skills as skill_svc
    for f in skill_svc.scan_lines(db, body["description"].split("\n")):
        db.add(JobSkill(job_id=job.id, skill_id=f.skill_id, must_have=False))
    audit(db, officer.id, "admin.post_job", f"job:{job.id}", {"title": job.title})
    db.commit()
    return {"id": str(job.id)}


# ── Drafts / outreach writer ────────────────────────────────────────────────
DRAFT_TYPES = ("cover_letter", "cold_email", "linkedin_note", "referral_request", "follow_up", "thank_you")
WITH_SUBJECT = {"cold_email", "referral_request", "follow_up", "thank_you"}


def create_draft(db: Session, user: User, job_id: uuid.UUID | None, lang: str, draft_type: str = "cover_letter",
                 tone: str = "formal", company: str | None = None, title: str | None = None,
                 recipient: str | None = None) -> OutreachDraft:
    """One outreach message (prompt draft_v2). Every claim must quote a resume line; unsupported claims are flagged."""
    job = db.get(Job, job_id) if job_id else None
    if job_id and not job:
        raise AppError("not_found")
    if not job and not (company or "").strip():
        raise AppError("validation_error", detail="job_id or company")
    resume = resume_svc.current_resume(db, user.id)
    if not resume:
        raise AppError("no_resume")
    tone = "warm" if tone == "friendly" else tone
    lines = neutralise_lines(resume.raw_text.split("\n"))
    comp = db.get(Company, job.company_id) if job and job.company_id else None
    target = {"title": job.title if job else (title or ""), "company": comp.name if comp else (company or ""),
              "location": job.location if job else "", "description": job.description[:3000] if job else ""}
    inputs = {"draft_type": draft_type, "tone": tone, "student_name": user.full_name, "job": target,
              "recipient": recipient or None, "resume_lines": numbered(lines)}
    res = gateway.generate("outreach", inputs, lang, user_id=str(user.id))
    out = res.output if isinstance(res.output, dict) else {"body": "", "claims": []}
    claims = []
    for c in out.get("claims", []):
        ln = c.get("line")
        if isinstance(ln, int) and 1 <= ln <= len(lines) and lines[ln - 1].strip():
            claims.append({"claim": c.get("claim", ""), "line": ln, "resume_line": lines[ln - 1].strip()})
        else:
            claims.append({"claim": c.get("claim", ""), "line": None, "resume_line": None, "unsupported": True})
    body = out.get("body", "")
    if draft_type == "linkedin_note":
        body = body[:300]
    meta = {"subject": (out.get("subject") or None) if draft_type in WITH_SUBJECT else None, "tone": tone,
            "target": target["title"], "company": target["company"], "recipient": recipient or None,
            "source": gateway.public_source(res.source)}
    draft = OutreachDraft(user_id=user.id, job_id=job.id if job else None, draft_type=draft_type, lang=lang, body=body,
                          claims=claims, meta=meta)
    db.add(draft)
    if job:   # the tracker moves a saved job to "drafted"; it never moves an application backwards
        app = db.execute(select(Application).where(Application.user_id == user.id, Application.job_id == job.id)
                         ).scalar_one_or_none()
        if not app:
            db.add(Application(user_id=user.id, job_id=job.id, stage="drafted"))
        elif app.stage == "saved":
            app.stage = "drafted"
    db.commit()
    return draft


def draft_view(d: OutreachDraft) -> dict:
    meta = d.meta or {}
    return {"id": str(d.id), "job_id": str(d.job_id) if d.job_id else None, "draft_type": d.draft_type, "lang": d.lang,
            "subject": meta.get("subject"), "tone": meta.get("tone"), "target": meta.get("target"),
            "company": meta.get("company"), "recipient": meta.get("recipient"), "source": meta.get("source", "live"),
            "body": d.body, "claims": d.claims, "all_claims_supported": all(not c.get("unsupported") for c in d.claims),
            "created_at": d.created_at.isoformat() if d.created_at else None}


def list_drafts(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(OutreachDraft).where(OutreachDraft.user_id == user.id)
                      .order_by(OutreachDraft.created_at.desc()).limit(50)).scalars().all()
    return [draft_view(d) for d in rows]


# ── Placement-cell cohort ───────────────────────────────────────────────────
BUCKETS = ((0, 20), (20, 40), (40, 60), (60, 80), (80, 101))


def _cohort_students(db: Session, officer: User) -> tuple[list[User], list[User]]:
    q = select(User).where(User.role == "student", User.deleted_at.is_(None))
    if officer.role != "admin" and officer.institution_id:
        q = q.where(User.institution_id == officer.institution_id)
    students = db.execute(q).scalars().all()
    return students, [s for s in students if latest_consent(db, s.id, "share_with_placement_cell")]


def _student_rows(db: Session, consented: list[User], lang: str) -> tuple[list[dict], dict, dict]:
    """Per consented student: latest score per role, readiness, must-have gaps. Only consented students are read."""
    from .dashboard import dashboard
    roles = {r.id: r for r in db.execute(select(Role)).scalars()}
    rows, per_role, gap_counts = [], {}, {}
    for s in consented:
        resume_ids = [r.id for r in db.execute(select(Resume).where(Resume.user_id == s.id)).scalars()]
        latest: dict = {}
        if resume_ids:
            for sc in db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(resume_ids))
                                 .order_by(ResumeScore.created_at)).scalars():
                latest[sc.role_id] = sc
        gaps_here: set = set()
        for role_id, sc in latest.items():
            per_role.setdefault(role_id, {"scores": [], "readiness": []})["scores"].append(float(sc.total))
            for m in sc.components.get("_meta", {}).get("missing_skills", []):
                if m.get("must_have"):
                    g = gap_counts.setdefault(m["name_en"], {"skill": m["name_en"], "skill_as": m.get("name_as"), "students": set()})
                    g["students"].add(s.id)
                    gaps_here.add(m["name_en"])
        rm = db.execute(select(Roadmap).where(Roadmap.user_id == s.id).order_by(Roadmap.created_at.desc()).limit(1)
                        ).scalar_one_or_none()
        if rm:
            for g in rm.gaps.get("must_have", []):
                gg = gap_counts.setdefault(g["skill"], {"skill": g["skill"], "skill_as": g.get("skill_as"), "students": set()})
                gg["students"].add(s.id)
        d = dashboard(db, s, lang, include_market=False)   # no live job fetch per student in the cohort view
        target = d["role"]
        if target:
            per_role.setdefault(uuid.UUID(target["id"]), {"scores": [], "readiness": []})["readiness"].append(d["readiness"]["score"])
        rows.append({"id": str(s.id), "name": s.full_name, "target_role": target["title"] if target else None,
                     "latest_score": d["latest_score"]["total"] if d["latest_score"] else None,
                     "readiness": d["readiness"]["score"], "roadmap_percent": (d["roadmap"] or {}).get("percent"),
                     "applications": sum(d["applications"].values()), "top_gaps": sorted(gaps_here)[:3]})
    return rows, per_role, gap_counts


def cohort(db: Session, officer: User, lang: str) -> dict:
    students, consented = _cohort_students(db, officer)
    rows, per_role, gap_counts = _student_rows(db, consented, lang)
    roles = {r.id: r for r in db.execute(select(Role)).scalars()}
    t = (lambda rid: roles[rid].title_as if lang == "as" else roles[rid].title_en)
    role_rows = [{"role_id": str(rid), "role": t(rid), "students": len(v["scores"]),
                  "average_score": round(sum(v["scores"]) / len(v["scores"]), 2) if v["scores"] else None,
                  "average_readiness": round(sum(v["readiness"]) / len(v["readiness"]), 2) if v["readiness"] else None}
                 for rid, v in per_role.items() if v["scores"]]   # only roles with a scored, consenting student
    role_rows.sort(key=lambda r: (-r["students"], r["role"]))
    gaps = sorted(gap_counts.values(), key=lambda g: (-len(g["students"]), g["skill"]))
    latest_scores = [r["latest_score"] for r in rows if r["latest_score"] is not None]
    histogram = [{"range": f"{lo}-{min(hi, 100)}", "students": sum(1 for x in latest_scores if lo <= x < hi)}
                 for lo, hi in BUCKETS]
    readiness = [r["readiness"] for r in rows]
    openings = db.execute(select(func.count()).select_from(Job).where(Job.institution_id == officer.institution_id)
                          ).scalar() if officer.institution_id else 0
    audit(db, officer.id, "admin.view_cohort", f"institution:{officer.institution_id}",
          {"students_total": len(students), "students_consented": len(consented)})
    db.commit()
    return {"students_total": len(students), "students_consented": len(consented), "roles": role_rows,
            "top_gaps": [{"skill": g["skill"], "skill_as": g["skill_as"], "students": len(g["students"])} for g in gaps[:5]],
            "gaps": [{"skill": g["skill"], "skill_as": g["skill_as"], "students": len(g["students"])} for g in gaps[:10]],
            "histogram": histogram,
            "average_readiness": round(sum(readiness) / len(readiness), 2) if readiness else None,
            "with_score": len(latest_scores), "openings_posted": int(openings or 0)}


def cohort_students(db: Session, officer: User, lang: str) -> list[dict]:
    _, consented = _cohort_students(db, officer)
    rows, _, _ = _student_rows(db, consented, lang)
    audit(db, officer.id, "admin.view_students", f"institution:{officer.institution_id}", {"students": len(rows)})
    db.commit()
    return sorted(rows, key=lambda r: (-(r["readiness"] or 0), r["name"]))


def cohort_csv(db: Session, officer: User, lang: str) -> str:
    """Aggregated cohort data only (no names, no per-student rows)."""
    import csv
    import io
    c = cohort(db, officer, lang)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "label", "students", "average_score", "average_readiness"])
    w.writerow(["cohort", "students_total", c["students_total"], "", ""])
    w.writerow(["cohort", "students_sharing", c["students_consented"], "", c["average_readiness"] or ""])
    for r in c["roles"]:
        w.writerow(["role", r["role"], r["students"], r["average_score"] or "", r["average_readiness"] or ""])
    for g in c["gaps"]:
        w.writerow(["gap", g["skill"], g["students"], "", ""])
    for h in c["histogram"]:
        w.writerow(["score_range", h["range"], h["students"], "", ""])
    return buf.getvalue()


def openings(db: Session, officer: User) -> list[dict]:
    q = select(Job, Company).outerjoin(Company, Company.id == Job.company_id)
    if officer.institution_id:
        q = q.where(Job.institution_id == officer.institution_id)
    rows = db.execute(q.order_by(Job.posted_at.desc().nullslast()).limit(100)).all()
    return [{"id": str(j.id), "title": j.title, "company": c.name if c else None, "location": j.location,
             "posted_at": j.posted_at.isoformat() if j.posted_at else None, "original_url": j.original_url,
             "is_live": j.is_live} for j, c in rows]
