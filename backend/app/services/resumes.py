"""Resume intelligence (module M2): upload or free text -> parsed resume -> skills with evidence -> confirmation."""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..core.deps import audit
from ..core.errors import AppError
from ..llm import fallbacks, gateway
from ..llm.language import detect_lang, input_kind
from ..llm.untrusted import neutralise_lines, numbered, scan
from ..models import Resume, ResumeScore, ResumeSkill, Role, SkillTaxonomy, StudentProfile, User
from ..parsers.resume_parser import ParseError, ParsedResume, parse_plain_text, safe_parse
from ..translit.service import transliterate_sentence
from . import skills as skill_svc

MAX_BYTES = 5 * 1024 * 1024
MAX_RESUMES = 10        # per student; the library page shows them all


def clean_label(label: str | None) -> str | None:
    label = " ".join((label or "").split())[:80]
    return label or None


def _default_label(filename: str) -> str:
    stem = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
    return clean_label(stem) or filename[:80]


def _check_limit(db: Session, user: User) -> None:
    n = db.execute(select(func.count()).select_from(Resume).where(Resume.user_id == user.id)).scalar_one()
    if n >= MAX_RESUMES:
        raise AppError("resume_limit")


def _set_current(db: Session, user_id, resume: Resume) -> None:
    # two statements: the partial unique index (one active resume per student) is checked row by row
    db.execute(update(Resume).where(Resume.user_id == user_id, Resume.is_current.is_(True), Resume.id != resume.id)
               .values(is_current=False))
    db.flush()
    resume.is_current = True


def _store(db: Session, user: User, parsed: ParsedResume, *, file_key: str | None, source: str,
           found: list, extra: dict | None = None, label: str | None = None, file_name: str | None = None) -> Resume:
    db.execute(update(Resume).where(Resume.user_id == user.id, Resume.is_current.is_(True)).values(is_current=False))
    db.flush()
    parsed_json = parsed.to_json() | {"source": source} | (extra or {})
    resume = Resume(user_id=user.id, file_key=file_key, raw_text=parsed.raw_text, parsed=parsed_json,
                    detected_lang=parsed.detected_lang, is_current=True, label=clean_label(label), file_name=file_name)
    db.add(resume)
    db.flush()
    for f in found:
        db.add(ResumeSkill(resume_id=resume.id, skill_id=f.skill_id, evidence_line=f.evidence_line,
                           level=f.level, confirmed=False))
    db.flush()
    return resume


# When the engine finds one of these, it wins over the AI: figures are copied straight from the text, and degree, branch and
# institution come out in one canonical form whichever language the resume is in ("B.Tech", never also "বি.টেক").
_ENGINE_WINS = ("cgpa", "cgpa_scale", "backlogs", "degree", "branch", "institution")
_EXTRACT_LISTS = ("projects", "internships", "experience", "certifications", "hackathons", "achievements")


def _ai_answered(result) -> bool:
    return result.source not in ("fallback", "mock") and isinstance(result.output, dict)


def combine_reads(engine: dict, ai: dict | None) -> dict:
    """One reading of a resume from both readers. The engine always runs and never needs a network, so a resume is read
    whatever happens to the AI. The AI adds what rules cannot see (project titles, roles, interests, skills in sentences).
    Field by field: a gap in one is filled by the other, and exact figures come from the engine's literal reading, so an
    AI slip cannot change a student's CGPA."""
    if not ai:
        return engine
    out = {**engine, **ai, "_offline": False}
    for key in ("full_name", "location"):
        out[key] = ai.get(key) or engine.get(key)
    ai_edu, engine_edu = list(ai.get("education") or []), list(engine.get("education") or [])
    if ai_edu and engine_edu:
        first = {**ai_edu[0]}
        for key, value in engine_edu[0].items():
            if value is not None and (first.get(key) is None or key in _ENGINE_WINS):
                first[key] = value
        out["education"] = [first, *ai_edu[1:]]
    else:
        out["education"] = ai_edu or engine_edu
    for key in _EXTRACT_LISTS:     # one reader's list, not both: the same project in two wordings would appear twice
        out[key] = ai.get(key) or engine.get(key) or []
    return out


def _read_lines(db: Session, user: User, lines: list[str]) -> tuple[dict, object, list]:
    """Both readers over a resume's lines: the combined details, the AI's result, and every skill either one found."""
    rows = numbered(lines)
    extract = gateway.generate("resume_extract", {"lines": rows}, "en", user_id=str(user.id))
    ai = extract.output if _ai_answered(extract) else None
    details = combine_reads(fallbacks.resume_extract({"lines": rows}, "en"), ai)
    found = skill_svc.merge_extracted(db, lines, (ai or {}).get("skills", []), skill_svc.scan_lines(db, lines))
    return details, extract, found


def _extra(details: dict, extract) -> dict:
    return {"education": details.get("education", []), "ai_source": extract.source, "ai_error": extract.error,
            "read_by": ["engine", "ai"] if _ai_answered(extract) else ["engine"],
            # the structured profile (projects, internships, CGPA ...) for "Let AI build your profile"
            "profile_extract": {k: v for k, v in details.items() if k != "skills"}}


def _flag_untrusted(db: Session, user: User, resume: Resume, parsed: ParsedResume) -> list[str]:
    hits = scan(parsed.raw_text) + [h for t in parsed.hidden_text for h in scan(t)]
    if parsed.hidden_text or hits:
        audit(db, user.id, "resume.untrusted_content", f"resume:{resume.id}", {
            "hidden_text": [t[:200] for t in parsed.hidden_text][:5], "injection_lines": hits[:5]})
    return hits


def upload(db: Session, user: User, data: bytes, filename: str, label: str | None = None) -> dict:
    if len(data) > MAX_BYTES:
        raise AppError("file_too_large")
    file_key = f"uploads/{user.id}/{hashlib.sha256(data).hexdigest()[:16]}-{filename[-60:]}"
    same = db.execute(select(Resume).where(Resume.user_id == user.id, Resume.file_key == file_key)
                      .order_by(Resume.created_at.desc()).limit(1)).scalar_one_or_none()
    if same:
        # The identical file is already in the library: make it active again instead of parsing it and paying for
        # another extraction call (this also keeps the skills the student already confirmed on it).
        _set_current(db, user.id, same)
        if label:
            same.label = clean_label(label)
        if same.parsed.get("ai_source") == "fallback":
            _read_again_with_ai(db, user, same)
        db.commit()
        return resume_view(db, same) | {"warnings": [], "duplicate": True}
    _check_limit(db, user)
    try:
        parsed = safe_parse(data, filename)
    except ParseError as exc:
        raise AppError(exc.code if exc.code in ("unsupported_type", "bad_file", "empty_file", "too_many_pages", "legacy_font") else "bad_file") from exc
    clean_lines = neutralise_lines(parsed.lines)
    if sum(len(ln.strip()) for ln in clean_lines) < 20:   # nothing readable (blank, or a scanned image)
        raise AppError("empty_file")
    details, extract, found = _read_lines(db, user, clean_lines)
    resume = _store(db, user, parsed, file_key=file_key, source="upload", found=found, extra=_extra(details, extract),
                    label=label or _default_label(filename), file_name=filename[-120:])
    hits = _flag_untrusted(db, user, resume, parsed)
    db.commit()
    return resume_view(db, resume) | {"warnings": _warnings(parsed, hits)}


def _read_again_with_ai(db: Session, user: User, resume: Resume) -> None:
    """The AI was unavailable when this file was first uploaded. It may be back: add what it finds now, keeping every
    skill the student already confirmed or removed from the rest of the list."""
    details, extract, found = _read_lines(db, user, neutralise_lines(resume.raw_text.split("\n")))
    if extract.source == "fallback":
        return
    have = set(db.execute(select(ResumeSkill.skill_id).where(ResumeSkill.resume_id == resume.id)).scalars())
    for f in found:
        if f.skill_id not in have:
            db.add(ResumeSkill(resume_id=resume.id, skill_id=f.skill_id, evidence_line=f.evidence_line, level=f.level, confirmed=False))
    resume.parsed = {**resume.parsed, **_extra(details, extract)}


def _warnings(parsed: ParsedResume, hits: list[str]) -> list[dict]:
    w = []
    if parsed.hidden_text:
        w.append({"code": "hidden_text_removed", "message_en": "Hidden or white text was found and ignored.",
                  "message_as": "লুকুৱাই ৰখা বা বগা ৰঙৰ লেখা পোৱা গ'ল আৰু তাক আওকাণ কৰা হ'ল।"})
    if hits:
        w.append({"code": "instructions_ignored", "message_en": "Instruction-like text in the resume was ignored.",
                  "message_as": "ৰিজিউমত থকা নিৰ্দেশনাৰ দৰে লেখা আওকাণ কৰা হ'ল।"})
    if parsed.unreadable_reasons:
        w.append({"code": "unreadable", "message_en": "Part of the file could not be read as text.",
                  "message_as": "ফাইলৰ কিছু অংশ লেখা হিচাপে পঢ়িব পৰা নগ'ল।"})
    return w


def from_text(db: Session, user: User, text: str, session_lang: str, label: str | None = None) -> dict:
    text = (text or "").strip()[:4000]
    if len(text) < 5:
        raise AppError("validation_error", detail="text")
    _check_limit(db, user)
    kind = input_kind(text, session_lang)
    converted = transliterate_sentence(db, text) if kind == "romanized_as" else None
    roles = [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as} for r in db.execute(select(Role)).scalars()]
    llm_text = text if not converted else f"{text}\n(Assamese script: {converted})"
    inputs = {"text": llm_text, "input_kind": kind, "roles": roles}
    prof = gateway.generate("profile_from_text", inputs, "en", user_id=str(user.id))
    # The engine reads the text too, and fills whatever the AI left empty.
    out = fallbacks.profile_from_text(inputs, "en")
    if _ai_answered(prof):
        out.update({k: v for k, v in prof.output.items() if v not in (None, "", [])})

    stored_text = converted or text
    parsed = parse_plain_text(stored_text if not converted else f"{stored_text}\n{text}")
    lines = neutralise_lines(parsed.lines)
    scanned = skill_svc.scan_lines(db, lines)
    llm_skills = []
    for s in out.get("skills", []):
        ev = (s.get("evidence") or "").strip()
        line_no = next((i for i, ln in enumerate(lines, 1) if ev and ev[:20] in ln), None) or (1 if lines else None)
        llm_skills.append({"name": s.get("name"), "line": line_no, "level": 2})
    found = skill_svc.merge_extracted(db, lines, llm_skills, scanned)

    profile = db.get(StudentProfile, user.id) or StudentProfile(user_id=user.id)
    profile.bio_text = stored_text
    profile.bio_lang = "as" if detect_lang(text, session_lang) == "as" else "en"
    for k in ("degree", "branch", "grad_year"):
        if out.get(k):
            setattr(profile, k, out[k])
    if out.get("interests"):
        profile.interests = [str(i)[:60] for i in out["interests"]][:10]
    target = None
    if out.get("target_role_id"):
        try:
            target = uuid.UUID(out["target_role_id"])
            if db.get(Role, target):
                profile.target_role_ids = [target]
            else:
                target = None
        except ValueError:
            target = None
    db.merge(profile)
    resume = _store(db, user, parsed, file_key=None, source="text", found=found,
                    extra={"input_kind": kind, "original_text": text if converted else None, "ai_source": prof.source,
                           "read_by": ["engine", "ai"] if _ai_answered(prof) else ["engine"],
                           "education": [{"degree": out.get("degree"), "branch": out.get("branch"),
                                          "institution": out.get("institution"), "year": out.get("grad_year")}]},
                    label=label)
    _flag_untrusted(db, user, resume, parsed)
    db.commit()
    view = resume_view(db, resume)
    return view | {"profile": {"degree": profile.degree, "branch": profile.branch, "grad_year": profile.grad_year,
                               "institution": out.get("institution"), "interests": profile.interests or [],
                               "target_role_id": str(target) if target else None, "summary_en": out.get("summary_en")},
                   "input_kind": kind, "converted_text": converted}


def current_resume(db: Session, user_id) -> Resume | None:
    return db.execute(select(Resume).where(Resume.user_id == user_id, Resume.is_current.is_(True))
                      .order_by(Resume.created_at.desc()).limit(1)).scalar_one_or_none()


def owned_resume(db: Session, user: User, resume_id: uuid.UUID) -> Resume:
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise AppError("not_found")
    return resume


def list_resumes(db: Session, user: User, lang: str) -> dict:
    """The library: every resume with its skill count and its latest score for each role it was scored against."""
    resumes = db.execute(select(Resume).where(Resume.user_id == user.id)
                         .order_by(Resume.is_current.desc(), Resume.created_at.desc())).scalars().all()
    ids = [r.id for r in resumes]
    counts, scores = {}, {}
    if ids:
        counts = dict(db.execute(select(ResumeSkill.resume_id, func.count()).where(ResumeSkill.resume_id.in_(ids))
                                 .group_by(ResumeSkill.resume_id)).all())
        roles = {r.id: r for r in db.execute(select(Role)).scalars()}
        for s in db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(ids))
                            .order_by(ResumeScore.created_at.desc())).scalars():
            per = scores.setdefault(s.resume_id, {})
            if s.role_id not in per and s.role_id in roles:
                role = roles[s.role_id]
                per[s.role_id] = {"score_id": str(s.id), "role_id": str(s.role_id), "total": float(s.total),
                                  "role": role.title_as if lang == "as" else role.title_en,
                                  "created_at": s.created_at.isoformat() if s.created_at else None}
    items = []
    for r in resumes:
        p = r.parsed or {}
        items.append({
            "id": str(r.id), "label": r.label, "file_name": r.file_name, "source": p.get("source"),
            "is_current": r.is_current, "detected_lang": r.detected_lang,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "page_count": p.get("page_count"), "file_type": p.get("file_type"),
            "sections": sorted((p.get("sections") or {}).keys()),
            "text_layer_ok": not p.get("unreadable_reasons"), "hidden_text_removed": bool(p.get("hidden_text")),
            "skill_count": int(counts.get(r.id, 0)), "preview": " ".join((r.raw_text or "").split())[:160],
            "scores": sorted(scores.get(r.id, {}).values(), key=lambda x: x["created_at"] or "", reverse=True),
        })
    return {"items": items, "limit": MAX_RESUMES}


def activate(db: Session, user: User, resume_id: uuid.UUID) -> dict:
    resume = owned_resume(db, user, resume_id)
    _set_current(db, user.id, resume)
    db.commit()
    return resume_view(db, resume)


def rename(db: Session, user: User, resume_id: uuid.UUID, label: str | None) -> dict:
    resume = owned_resume(db, user, resume_id)
    resume.label = clean_label(label)
    db.commit()
    return resume_view(db, resume)


def delete(db: Session, user: User, resume_id: uuid.UUID) -> dict:
    """Delete a resume with its skills and scores (roadmaps built from it stay, without the score link). If it was the
    active one, the newest remaining resume becomes active."""
    resume = owned_resume(db, user, resume_id)
    was_current = resume.is_current
    db.delete(resume)
    db.flush()
    nxt = None
    if was_current:
        nxt = db.execute(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())
                         .limit(1)).scalar_one_or_none()
        if nxt:
            nxt.is_current = True
    audit(db, user.id, "resume.deleted", f"resume:{resume_id}", {})
    db.commit()
    return {"deleted": str(resume_id), "current_id": str(nxt.id) if nxt else None}


def resume_view(db: Session, resume: Resume) -> dict:
    rows = db.execute(select(ResumeSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                      .where(ResumeSkill.resume_id == resume.id)).all()
    return {
        "id": str(resume.id), "detected_lang": resume.detected_lang, "source": resume.parsed.get("source"),
        "label": resume.label, "file_name": resume.file_name, "is_current": resume.is_current,
        "ai_fallback": resume.parsed.get("ai_source") == "fallback",
        "read_by": resume.parsed.get("read_by") or ["engine"],
        "created_at": resume.created_at.isoformat() if resume.created_at else None,
        "parsed": {k: v for k, v in resume.parsed.items() if k in ("sections", "page_count", "contact", "file_type",
                                                                    "education", "input_kind")},
        "quality": {"text_layer_ok": not resume.parsed.get("unreadable_reasons"),
                    "unreadable_reasons": list(resume.parsed.get("unreadable_reasons") or []),
                    "hidden_text_removed": bool(resume.parsed.get("hidden_text")),
                    "has_tables": bool(resume.parsed.get("has_tables")), "sections": sorted((resume.parsed.get("sections") or {}).keys())},
        "skills": sorted([{"skill_id": str(s.id), "name_en": s.name_en, "name_as": s.name_as, "category": s.category,
                           "evidence_line": rs.evidence_line, "level": rs.level, "confirmed": rs.confirmed}
                          for rs, s in rows], key=lambda x: x["name_en"]),
    }


def _skill_id(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError as exc:
        raise AppError("validation_error", detail="skill_id") from exc


def update_skills(db: Session, user: User, resume_id: uuid.UUID, items: list[dict], remove: list[str]) -> dict:
    resume = owned_resume(db, user, resume_id)
    for sid in remove:
        row = db.get(ResumeSkill, (resume.id, _skill_id(sid)))
        if row:
            db.delete(row)
    for it in items:
        sid = it.get("skill_id")
        if not sid and it.get("name"):
            mapped, _ = skill_svc.map_name(db, it["name"])
            sid = str(mapped) if mapped else None
        if not sid:
            continue
        key = (resume.id, _skill_id(sid))
        row = db.get(ResumeSkill, key) or ResumeSkill(resume_id=resume.id, skill_id=key[1])
        row.confirmed = bool(it.get("confirmed", True))
        if it.get("level"):
            row.level = max(1, min(5, int(it["level"])))
        if it.get("evidence_line") is not None:
            row.evidence_line = str(it["evidence_line"])[:300]
        db.merge(row)
    db.commit()
    return resume_view(db, resume)
