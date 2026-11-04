"""Resume Quality: how good the document itself is, separate from Role Fit (how well the student matches a role).

Every metric is computed here from stated rules, with the evidence it found and what to fix. No AI, so the same file
gives the same result on every run and in both languages.
"""
from __future__ import annotations

import re

from ..parsers.resume_parser import ParsedResume, parse_plain_text

ACTION_VERBS = frozenset("""built created developed designed implemented led managed improved reduced increased automated analysed
analyzed wrote tested deployed organised organized trained launched solved optimised optimized delivered presented researched
coordinated achieved completed fixed migrated integrated maintained prepared conducted""".split())
OUTCOME_WORDS = re.compile(r"\b(reduced|increased|improved|saved|grew|won|users?|customers?|students?|clients?|accuracy|faster|revenue)\b", re.I)
NUMBER = re.compile(r"[0-9০-৯]")
BULLET = re.compile(r"^[\s•\-*·●▪◦–]+")
DATE_STYLES = {"month_name": re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(19|20)\d\d\b", re.I),
               "numeric": re.compile(r"\b\d{1,2}[/-](19|20)?\d\d\b")}
WEIGHTS = {"completeness": 0.30, "ats": 0.20, "impact": 0.20, "clarity": 0.15, "consistency": 0.15}


def _pct(part: float, whole: float) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def _content_lines(parsed: ParsedResume) -> list[str]:
    """Lines describing work: the Projects and Experience sections, or every long line when those were not found."""
    sections = parsed.sections or {}
    body = "\n".join(str(sections.get(k) or "") for k in ("projects", "experience", "internships"))
    lines = [BULLET.sub("", ln).strip() for ln in (body or parsed.raw_text).split("\n")]
    return [ln for ln in lines if len(ln.split()) >= 4]


def completeness(parsed: ParsedResume) -> dict:
    sections = set(parsed.sections or {})
    contact = parsed.contact or {}
    checks = {"email": bool(contact.get("emails")), "phone": bool(contact.get("phones")), "education": "education" in sections,
              "skills": "skills" in sections, "projects_or_experience": bool(sections & {"projects", "experience", "internships"})}
    return {"key": "completeness", "score": _pct(sum(checks.values()), len(checks)), "found": [k for k, v in checks.items() if v],
            "missing": [k for k, v in checks.items() if not v]}


def ats(parsed: ParsedResume) -> dict:
    standard = set(parsed.sections or {}) & {"education", "skills", "projects", "experience", "internships", "certifications", "summary"}
    checks = {"readable_text": not parsed.unreadable_reasons, "no_hidden_text": not parsed.hidden_text,
              "standard_sections": len(standard) >= 3, "single_layout": not parsed.has_tables}
    return {"key": "ats", "score": _pct(sum(checks.values()), len(checks)), "found": [k for k, v in checks.items() if v],
            "missing": [k for k, v in checks.items() if not v]}


def impact(parsed: ParsedResume) -> dict:
    lines = _content_lines(parsed)
    strong = [ln for ln in lines if NUMBER.search(ln) or OUTCOME_WORDS.search(ln)]
    return {"key": "impact", "score": _pct(len(strong), len(lines)), "counted": len(lines), "matched": len(strong), "evidence": strong[:2]}


def clarity(parsed: ParsedResume) -> dict:
    lines = _content_lines(parsed)
    words = len(parsed.raw_text.split())
    verbs = [ln for ln in lines if ln.split()[0].lower().strip(",:.") in ACTION_VERBS]
    good_length = [ln for ln in lines if 6 <= len(ln.split()) <= 30]
    length_ok = 150 <= words <= 900
    parts = [_pct(len(verbs), len(lines)), _pct(len(good_length), len(lines)), 100.0 if length_ok else 40.0]
    return {"key": "clarity", "score": round(sum(parts) / 3, 1), "words": words, "action_verb_lines": len(verbs), "counted": len(lines),
            "evidence": verbs[:2]}


def consistency(parsed: ParsedResume) -> dict:
    lines = [ln.strip().lower() for ln in parsed.raw_text.split("\n") if len(ln.split()) >= 3]
    repeats = len(lines) - len(set(lines))
    styles = [k for k, rx in DATE_STYLES.items() if rx.search(parsed.raw_text)]
    score = 100.0 - min(60.0, repeats * 15.0) - (25.0 if len(styles) > 1 else 0.0)
    return {"key": "consistency", "score": round(max(0.0, score), 1), "repeated_lines": repeats, "date_styles": styles}


def data_quality(parsed: ParsedResume) -> str:
    """How far the text we read can be trusted, shown beside the score."""
    if parsed.unreadable_reasons or len(parsed.raw_text.split()) < 40:
        return "low"
    return "medium" if len(parsed.raw_text.split()) < 120 else "high"


def assess_parsed(parsed: ParsedResume) -> dict:
    metrics = [completeness(parsed), ats(parsed), impact(parsed), clarity(parsed), consistency(parsed)]
    total = round(sum(m["score"] * WEIGHTS[m["key"]] for m in metrics), 1)
    for m in metrics:
        m["weight"] = WEIGHTS[m["key"]]
    return {"total": total, "metrics": metrics, "data_quality": data_quality(parsed)}


def assess_text(text: str) -> dict:
    return assess_parsed(parse_plain_text(text))


def data_quality_of(resume) -> str:
    return assess_resume(resume)["data_quality"]


def assess_resume(resume) -> dict:
    """From a stored resume: its saved reading facts plus its text."""
    p = resume.parsed or {}
    parsed = ParsedResume(raw_text=resume.raw_text or "", lines=(resume.raw_text or "").split("\n"), sections=p.get("sections") or {},
                          detected_lang=resume.detected_lang or "en", file_type=p.get("file_type") or "txt", page_count=p.get("page_count") or 1,
                          hidden_text=p.get("hidden_text") or [], has_tables=bool(p.get("has_tables")), has_images=bool(p.get("has_images")),
                          unreadable_reasons=p.get("unreadable_reasons") or [], contact=p.get("contact") or {})
    return assess_parsed(parsed)
