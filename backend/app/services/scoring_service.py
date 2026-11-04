"""Market-fit scoring (module M4-lite): DB rows -> ScoringEngine -> resume_scores.

The rubric call is language-independent (its cache key carries no lang), so the same resume gives the identical
total whichever language the student reads it in. Explanations are generated per language and stored in
explanation_as / explanation_en; the one not yet asked for is written on first GET in that language.
"""
from __future__ import annotations

import copy

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from ..core.errors import AppError
from ..llm import gateway
from ..llm.untrusted import neutralise_lines, numbered
from ..models import (
    AssessmentSnapshot, Resume, ResumeScore, RoleMarketSnapshot, ResumeSkill, Role, RoleSkill, ScoringConfig, SkillAlias, SkillTaxonomy, User,
)
from ..scoring import texts
from ..scoring.levels import skill_levels
from ..scoring.engine import ResumeFacts, ResumeSkill as RS, RoleProfile, RoleSkill as RoleSk, Rubric, ScoringEngine
from . import market
from .resumes import current_resume


from . import quality  # noqa: E402


def latest_config(db: Session, family: str) -> ScoringConfig:
    cfg = db.execute(select(ScoringConfig).where(ScoringConfig.role_family == family)
                     .order_by(ScoringConfig.version.desc()).limit(1)).scalar_one_or_none()
    if not cfg:
        raise AppError("not_found", detail=f"no scoring config for {family}")
    return cfg


def role_profile(db: Session, role: Role) -> RoleProfile:
    cfg = latest_config(db, role.role_family)
    rows = db.execute(select(RoleSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)
                      .where(RoleSkill.role_id == role.id)).all()
    ids = [s.id for _, s in rows]
    aliases: dict = {}
    for a, sid, script in db.execute(select(SkillAlias.alias, SkillAlias.skill_id, SkillAlias.script)
                                     .where(SkillAlias.skill_id.in_(ids))).all():
        aliases.setdefault(sid, []).append(a)
    # Market-adaptive weights: the latest snapshot's calibrated weights (within +/-30% of the curated baseline).
    snap = market.latest_snapshot(db, role.id)
    calibrated = market.calibrated_weights(snap)
    skills = [RoleSk(skill_id=str(s.id), name_en=s.name_en, name_as=s.name_as,
                     weight=calibrated.get(str(s.id), float(rs.weight)),
                     must_have=rs.must_have, aliases=aliases.get(s.id, [])) for rs, s in rows]
    skills.sort(key=lambda x: (-x.weight, x.name_en))
    return RoleProfile(role_id=str(role.id), title_en=role.title_en, title_as=role.title_as, role_family=role.role_family,
                       skills=skills, config=role.config or {}, weights=cfg.weights, config_id=str(cfg.id),
                       config_version=cfg.version, snapshot_id=str(snap.id) if snap else None,
                       confidence=snap.confidence if snap else "medium")


def resume_facts(db: Session, resume: Resume, role: RoleProfile, user_id: str | None = None) -> ResumeFacts:
    lines = neutralise_lines(resume.raw_text.split("\n"))
    rows = db.execute(select(ResumeSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                      .where(ResumeSkill.resume_id == resume.id)).all()
    skills = [RS(skill_id=str(s.id), name_en=s.name_en, evidence_line=rs.evidence_line, level=rs.level,
                 confirmed=rs.confirmed) for rs, s in sorted(rows, key=lambda r: r[1].name_en)]
    # Skills the student typed into the profile but the resume does not show: half credit, capped evidence.
    from ..models import StudentProfile
    from .profile import declared_skill_names
    from .skills import map_name
    on_resume = {x.skill_id for x in skills}
    for name in declared_skill_names(db.get(StudentProfile, resume.user_id)):
        sid, _ = map_name(db, name, semantic=False)
        if sid and str(sid) not in on_resume:
            on_resume.add(str(sid))
            skills.append(RS(skill_id=str(sid), name_en=name, confirmed=False, declared_only=True))
    role_ids = {s.skill_id for s in role.skills}
    rubric_inputs = {
        "role": role.title_en,
        "skills": [{"skill_id": s.skill_id, "name": s.name_en, "evidence_line": s.evidence_line}
                   for s in skills if s.skill_id in role_ids],
        "lines": numbered(lines),
    }
    res = gateway.generate("score_rubric", rubric_inputs, "en", user_id=user_id)
    out = res.output if isinstance(res.output, dict) else {}
    rubric = Rubric(evidence={str(k): int(v) for k, v in (out.get("evidence") or {}).items()},
                    recency_depth=int(out.get("recency_depth", 0)), clarity=int(out.get("clarity", 0)),
                    source="llm" if res.source in ("llm", "cache") else "heuristic")
    p = resume.parsed or {}
    sections = dict(p.get("sections") or {})
    if p.get("source") == "text" and any(e.get("degree") or e.get("branch") for e in (p.get("education") or [])):
        sections.setdefault("education", "(from profile)")   # education stated in the written profile
    return ResumeFacts(raw_text=resume.raw_text, lines=lines, sections=sections, skills=skills,
                       rubric=rubric, hidden_text=list(p.get("hidden_text") or []),
                       unreadable_reasons=list(p.get("unreadable_reasons") or []), page_count=int(p.get("page_count") or 1),
                       has_tables=bool(p.get("has_tables")), has_images=bool(p.get("has_images")),
                       contact=dict(p.get("contact") or {}), is_text_profile=p.get("source") == "text")


def explain(score: ResumeScore, role: Role, lang: str, result_json: dict, user_id: str | None) -> tuple[str, str]:
    """The explanation text in `lang`, and where it came from (live | cache | fallback)."""
    summary = {
        "as": texts.summary_lines("as", float(score.total), role, score.components, score.top_fixes),
        "en": texts.summary_lines("en", float(score.total), role, score.components, score.top_fixes),
    }
    inputs = {
        "role": role.title_as if lang == "as" else role.title_en,
        "total": round(float(score.total), 1),   # the gauge shows one decimal; so must the explanation
        "components": {k: {"name": texts.COMPONENT_NAMES[k][1 if lang == "as" else 0], "score": round(v["score"], 1),
                           "weight": v["weight"]} for k, v in score.components.items()},
        "top_fixes": [{"title": f["title_as"] if lang == "as" else f["title_en"], "gain": f["gain"]} for f in score.top_fixes],
        "matched_skills": [m["name_en"] for m in result_json.get("matched_skills", [])],
        "missing_skills": [m["name_en"] for m in result_json.get("missing_skills", [])],
        "confidence": result_json.get("confidence"),
        "summary_lines": summary,
    }
    res = gateway.generate("score_explain", inputs, lang, user_id=user_id)
    if isinstance(res.output, str) and res.output.strip():
        return res.output, gateway.public_source(res.source)
    return "\n".join(summary[lang]), "fallback"


def score_range(facts: ResumeFacts, profile: RoleProfile, total: float, lang: str) -> list[float]:
    """How far the total moves if every judged part (evidence, depth, clarity) were one point lower or higher. The judged
    parts are the uncertain ones; everything else is counted in code."""
    def shifted(step: int) -> float:
        f = copy.copy(facts)
        r = facts.rubric
        f.rubric = Rubric(evidence={k: max(0, min(5, v + step)) for k, v in r.evidence.items()}, recency_depth=max(0, min(5, r.recency_depth + step)),
                          clarity=max(0, min(5, r.clarity + step)), source=r.source)
        return ScoringEngine().score(f, profile, lang).total
    low, high = shifted(-1), shifted(1)
    return [round(min(low, total), 1), round(max(high, total), 1)]


def create_score(db: Session, user: User, role_id: uuid.UUID, lang: str, job_id: uuid.UUID | None = None,
                 resume_id: uuid.UUID | None = None) -> ResumeScore:
    role = db.get(Role, role_id)
    if not role:
        raise AppError("not_found", detail="role")
    resume = db.get(Resume, resume_id) if resume_id else current_resume(db, user.id)
    if not resume or resume.user_id != user.id:
        raise AppError("no_resume")
    profile = role_profile(db, role)
    facts = resume_facts(db, resume, profile, str(user.id))
    result = ScoringEngine().score(facts, profile, lang)
    data = result.to_json()
    components = data["components"]
    components["_meta"] = {"matched_skills": data["matched_skills"], "missing_skills": data["missing_skills"],
                           "confidence": data["confidence"], "config_version": profile.config_version,
                           "rubric_source": facts.rubric.source, "hidden_text_found": bool(facts.hidden_text),
                           "rubric_evidence": {k: int(v) for k, v in facts.rubric.evidence.items()},
                           "market_snapshot_id": profile.snapshot_id, "range": score_range(facts, profile, result.total, lang)}
    score = ResumeScore(resume_id=resume.id, role_id=role.id, job_id=job_id, config_id=uuid.UUID(profile.config_id),
                        snapshot_id=uuid.UUID(profile.snapshot_id) if profile.snapshot_id else None,
                        total=result.total, components=components, top_fixes=data["top_fixes"])
    db.add(score)
    db.flush()
    comps = {k: v for k, v in components.items() if not k.startswith("_")}
    view_score = _ScoreView(score, comps)
    text, source = explain(view_score, role, lang, data, str(user.id))
    components["_meta"]["explain_source"] = {lang: source}
    flag_modified(score, "components")       # JSONB changed in place after the flush
    if lang == "as":
        score.explanation_as = text
    else:
        score.explanation_en = text
    db.commit()
    save_snapshot(db, user, score)
    return score


def save_snapshot(db: Session, user: User, score: ResumeScore, *, is_demo: bool = False, at=None) -> AssessmentSnapshot:
    """Every new score is also an assessment snapshot (progress over time), with the readiness at that moment."""
    from .dashboard import readiness_snapshot
    readiness = readiness_snapshot(db, user, score.role_id)["score"]
    comps = {k: v["score"] for k, v in score.components.items() if not k.startswith("_")}
    snap = AssessmentSnapshot(user_id=user.id, role_id=score.role_id, score_id=score.id, total=score.total,
                              readiness=readiness, components=comps, market_snapshot_id=score.snapshot_id, is_demo=is_demo)
    if at is not None:
        snap.created_at = at
    db.add(snap)
    db.commit()
    return snap


class _ScoreView:
    """A ResumeScore with `_meta` removed from components, for the explanation."""

    def __init__(self, score: ResumeScore, comps: dict):
        self.total, self.components, self.top_fixes = score.total, comps, score.top_fixes


def _category_coverage(db: Session, meta: dict) -> list[dict]:
    """Role skill weight covered per skill category (confirmed = full weight, mentioned only = half), for the radar."""
    matched, missing = meta.get("matched_skills", []), meta.get("missing_skills", [])
    ids = [uuid.UUID(m["skill_id"]) for m in matched + missing]
    if not ids:
        return []
    cat = {str(s.id): s.category or "other" for s in db.execute(select(SkillTaxonomy).where(SkillTaxonomy.id.in_(ids))).scalars()}
    acc: dict[str, list[float]] = {}
    for m in matched:
        a = acc.setdefault(cat.get(m["skill_id"], "other"), [0.0, 0.0])
        a[0] += float(m["weight"]) * (1.0 if m.get("how") == "confirmed" else 0.5)
        a[1] += float(m["weight"])
    for m in missing:
        acc.setdefault(cat.get(m["skill_id"], "other"), [0.0, 0.0])[1] += float(m["weight"])
    return [{"category": k, "you": round(100 * v[0] / v[1], 1) if v[1] else 0.0, "role": 100} for k, v in sorted(acc.items())]


def score_view(db: Session, score: ResumeScore, lang: str, user_id: str | None = None) -> dict:
    role = db.get(Role, score.role_id)
    comps = {k: v for k, v in score.components.items() if not k.startswith("_")}
    meta = score.components.get("_meta", {})
    explanation = score.explanation_as if lang == "as" else score.explanation_en
    if not explanation:
        explanation, source = explain(_ScoreView(score, comps), role, lang, meta, user_id)
        if lang == "as":
            score.explanation_as = explanation
        else:
            score.explanation_en = explanation
        new_components = dict(score.components)
        new_components["_meta"] = {**meta, "explain_source": {**(meta.get("explain_source") or {}), lang: source}}
        score.components = new_components
        meta = new_components["_meta"]
        db.commit()
    i = 1 if lang == "as" else 0
    resume = db.get(Resume, score.resume_id)
    return {
        "categories": _category_coverage(db, meta),
        "range": meta.get("range"), "data_quality": quality.data_quality_of(resume) if resume else None,
        "config_version": meta.get("config_version"),
        "skill_levels": skill_levels(meta),
        "id": str(score.id), "resume_id": str(score.resume_id), "role_id": str(score.role_id),
        "resume": {"label": resume.label, "file_name": resume.file_name, "source": (resume.parsed or {}).get("source"),
                   "is_current": resume.is_current} if resume else None,
        "role_title": role.title_as if lang == "as" else role.title_en, "lang": lang,
        "total": float(score.total),
        "components": [{"key": k, "name": texts.COMPONENT_NAMES[k][i], "score": v["score"], "weight": v["weight"],
                        "points": v["points"], "details": v.get("details", {})} for k, v in comps.items()],
        "top_fixes": [{"code": f["code"], "title": f["title_as"] if lang == "as" else f["title_en"],
                       "gain": f["gain"], "skill": f.get("skill")} for f in score.top_fixes],
        "matched_skills": meta.get("matched_skills", []), "missing_skills": meta.get("missing_skills", []),
        "confidence": meta.get("confidence"), "config_version": meta.get("config_version"),
        "rubric_source": meta.get("rubric_source"), "hidden_text_found": meta.get("hidden_text_found", False),
        "explanation": explanation,
        "explanation_source": (meta.get("explain_source") or {}).get(lang, "live"),
        "market": market.snapshot_view(db.get(RoleMarketSnapshot, score.snapshot_id) if score.snapshot_id else None, lang),
        "created_at": score.created_at.isoformat() if score.created_at else None,
    }
