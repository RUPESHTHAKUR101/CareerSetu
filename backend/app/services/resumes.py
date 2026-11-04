"""Resume intelligence (module M2): upload or free text -> parsed resume -> skills with evidence -> confirmation."""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.deps import audit
from ..core.errors import AppError
from ..llm import gateway
from ..llm.language import detect_lang, input_kind
from ..llm.untrusted import neutralise_lines, numbered, scan
from ..models import Resume, ResumeSkill, Role, SkillTaxonomy, StudentProfile, User
from ..parsers.resume_parser import ParseError, ParsedResume, ResumeParser, parse_plain_text
from ..translit.service import transliterate_sentence
from . import skills as skill_svc

MAX_BYTES = 5 * 1024 * 1024


def _store(db: Session, user: User, parsed: ParsedResume, *, file_key: str | None, source: str,
           found: list, extra: dict | None = None) -> Resume:
    db.execute(update(Resume).where(Resume.user_id == user.id, Resume.is_current.is_(True)).values(is_current=False))
    parsed_json = parsed.to_json() | {"source": source} | (extra or {})
    resume = Resume(user_id=user.id, file_key=file_key, raw_text=parsed.raw_text, parsed=parsed_json,
                    detected_lang=parsed.detected_lang, is_current=True)
    db.add(resume)
    db.flush()
    for f in found:
        db.add(ResumeSkill(resume_id=resume.id, skill_id=f.skill_id, evidence_line=f.evidence_line,
                           level=f.level, confirmed=False))
    db.flush()
    return resume


def _flag_untrusted(db: Session, user: User, resume: Resume, parsed: ParsedResume) -> list[str]:
    hits = scan(parsed.raw_text) + [h for t in parsed.hidden_text for h in scan(t)]
    if parsed.hidden_text or hits:
        audit(db, user.id, "resume.untrusted_content", f"resume:{resume.id}", {
            "hidden_text": [t[:200] for t in parsed.hidden_text][:5], "injection_lines": hits[:5]})
    return hits


def upload(db: Session, user: User, data: bytes, filename: str) -> dict:
    if len(data) > MAX_BYTES:
        raise AppError("file_too_large")
    try:
        parsed = ResumeParser().parse(data, filename)
    except ParseError as exc:
        raise AppError(exc.code if exc.code in ("unsupported_type", "bad_file", "empty_file", "too_many_pages") else "bad_file") from exc
    clean_lines = neutralise_lines(parsed.lines)
    if sum(len(ln.strip()) for ln in clean_lines) < 20:   # nothing readable (blank, or a scanned image)
        raise AppError("empty_file")
    extract = gateway.generate("resume_extract", {"lines": numbered(clean_lines)}, "en", user_id=str(user.id))
    llm_skills = extract.output.get("skills", []) if isinstance(extract.output, dict) else []
    scanned = skill_svc.scan_lines(db, clean_lines)
    found = skill_svc.merge_extracted(db, clean_lines, llm_skills, scanned)
    file_key = f"uploads/{user.id}/{hashlib.sha256(data).hexdigest()[:16]}-{filename[-60:]}"
    resume = _store(db, user, parsed, file_key=file_key, source="upload", found=found,
                    extra={"education": extract.output.get("education", []) if isinstance(extract.output, dict) else [],
                           "ai_source": extract.source})
    hits = _flag_untrusted(db, user, resume, parsed)
    db.commit()
    return resume_view(db, resume) | {"warnings": _warnings(parsed, hits)}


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


def from_text(db: Session, user: User, text: str, session_lang: str) -> dict:
    text = (text or "").strip()[:4000]
    if len(text) < 5:
        raise AppError("validation_error", detail="text")
    kind = input_kind(text, session_lang)
    converted = transliterate_sentence(db, text) if kind == "romanized_as" else None
    roles = [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as} for r in db.execute(select(Role)).scalars()]
    llm_text = text if not converted else f"{text}\n(Assamese script: {converted})"
    prof = gateway.generate("profile_from_text", {"text": llm_text, "input_kind": kind, "roles": roles}, "en",
                            user_id=str(user.id))
    out = prof.output if isinstance(prof.output, dict) else {}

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
                           "education": [{"degree": out.get("degree"), "branch": out.get("branch"),
                                          "institution": out.get("institution"), "year": out.get("grad_year")}]})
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


def resume_view(db: Session, resume: Resume) -> dict:
    rows = db.execute(select(ResumeSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id)
                      .where(ResumeSkill.resume_id == resume.id)).all()
    return {
        "id": str(resume.id), "detected_lang": resume.detected_lang, "source": resume.parsed.get("source"),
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
    resume = db.get(Resume, resume_id)
    if not resume or resume.user_id != user.id:
        raise AppError("not_found")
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
