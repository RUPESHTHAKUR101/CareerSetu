"""Heuristic section detector (no AI), English + Assamese headings.

ADAPTED from ResumeDOG `vendor/rw/services/section_detector.py` (SECTION_PATTERNS, line 22): the English
patterns are kept in spirit, Japanese patterns are dropped, Assamese headings are added.
Boundary checks avoid `\\b` next to Assamese letters (it does not fire beside them), like the source did for CJK.
"""
from __future__ import annotations

from .text_clean import to_ascii_digits

import re

SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": [r"(professional\s+summary|career\s+objective|objective|summary|profile|about\s+me)",
                r"(সাৰাংশ|উদ্দেশ্য|মোৰ\s*বিষয়ে|পৰিচয়)"],
    "education": [r"(education(al)?(\s+qualifications?)?|academic(s|\s+background|\s+details)?|qualifications?)",
                  r"(শিক্ষা|শৈক্ষিক|শিক্ষাগত)"],
    "experience": [r"(work\s+experience|professional\s+experience|experience|employment|internships?|work\s+history)",
                   r"(অভিজ্ঞতা|কৰ্ম\s*অভিজ্ঞতা|ইণ্টাৰ্ণশ্বিপ)"],
    "projects": [r"(academic\s+projects?|personal\s+projects?|projects?)", r"(প্ৰকল্প|প্ৰজেক্ট)"],
    "skills": [r"(technical\s+skills?|key\s+skills?|core\s+competencies|skills?(\s+&\s+tools)?|tools\s+(&|and)\s+technologies)",
               r"(দক্ষতা|কৌশল|পাৰদৰ্শিতা)"],
    "certifications": [r"(certifications?|certificates?|courses|trainings?|licenses?)", r"(প্ৰমাণপত্ৰ|পাঠ্যক্ৰম|প্ৰশিক্ষণ)"],
    "achievements": [r"(achievements?|awards?|honou?rs?|accomplishments?)", r"(সাফল্য|বঁটা|পুৰস্কাৰ)"],
    "languages": [r"(languages?(\s+known)?)", r"(ভাষা)"],
    "interests": [r"(interests?|hobbies|extra[-\s]?curricular(\s+activities)?)", r"(ৰুচি|আগ্ৰহ|চখ)"],
    "contact": [r"(contact(\s+(info(rmation)?|details))?|personal\s+(details|information))", r"(যোগাযোগ|ব্যক্তিগত\s+তথ্য)"],
}

_COMPILED = {
    key: [re.compile(r"^[\s•\-*#:]*" + p + r"[\s:：\-]*$", re.IGNORECASE) for p in pats]
    for key, pats in SECTION_PATTERNS.items()
}


def heading_of(line: str) -> str | None:
    s = line.strip()
    if not s or len(s) > 48:
        return None
    for key, pats in _COMPILED.items():
        if any(p.match(s) for p in pats):
            return key
    return None


def detect_sections(text: str) -> dict[str, str]:
    """{section: body}. Text before the first heading goes under 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.split("\n"):
        key = heading_of(line)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)")
LINKEDIN_RE = re.compile(r"linkedin\.com/in/[\w\-]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"github\.com/[\w\-]+", re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def _first(pattern: re.Pattern, text: str) -> str | None:
    m = pattern.search(text)
    return m.group(0) if m else None


def contact_facts(text: str) -> dict:
    text = to_ascii_digits(text)
    return {
        "emails": sorted(set(EMAIL_RE.findall(text)))[:3],
        "phones": sorted(set(PHONE_RE.findall(text)))[:3],
        "linkedin": _first(LINKEDIN_RE, text),
        "github": _first(GITHUB_RE, text),
        "urls": sorted(set(URL_RE.findall(text)))[:5],
    }
