"""Code-only checks: parseability/format and completeness (spec 6.2). No LLM.

The text-layer item is ADAPTED from ResumeDOG `services/textlayer.py:92 unreadable_reasons` (cid / tofu ratio,
computed by the parser and passed in as `unreadable_reasons`).
"""
from __future__ import annotations

import re

CORE_SECTIONS = ("education", "skills", "projects", "experience")
IDEAL_WORDS = (250, 900)
_WORD_RE = re.compile(r"[\wঀ-৿]+")


def word_count(r) -> int:
    return len(_WORD_RE.findall("\n".join(r.lines)))


def parseability_items(r) -> list[dict]:
    words = word_count(r)
    present = [s for s in CORE_SECTIONS if s in r.sections]
    if r.is_text_profile:
        # A written profile (no-resume path) has no file to parse: format checks do not apply, so they neither
        # lower the score nor produce "fix your layout" advice.
        return [{"key": k, "ok": True, "points": p} for k, p in
                (("text_layer", 3.0), ("sections", 2.0), ("length", 1.5), ("pages", 1.0), ("simple_layout", 0.5))]
    items = [
        # Hidden text is stripped by the parser and flagged in audit_log, but never scored: an injected copy must
        # score exactly like the clean copy (test EN-2).
        {"key": "text_layer", "ok": not r.unreadable_reasons, "points": 3.0},
        {"key": "sections", "ok": len(present) >= 3 or (r.is_text_profile and len(present) >= 1), "points": 2.0},
        {"key": "length", "ok": r.is_text_profile or IDEAL_WORDS[0] <= words <= IDEAL_WORDS[1] * 1.5, "points": 1.5},
        {"key": "pages", "ok": r.page_count <= 2, "points": 1.0},
        {"key": "simple_layout", "ok": not (r.has_tables and r.has_images), "points": 0.5},
    ]
    return items


def completeness_items(r) -> list[dict]:
    c = r.contact or {}
    return [
        {"key": "contact", "ok": bool(c.get("emails")) and bool(c.get("phones")), "points": 2.0},
        {"key": "education", "ok": "education" in r.sections, "points": 2.0},
        {"key": "skills", "ok": "skills" in r.sections or len(r.skills) >= 3, "points": 1.5},
        {"key": "projects", "ok": "projects" in r.sections or "experience" in r.sections, "points": 2.0},
        {"key": "links", "ok": bool(c.get("github") or c.get("linkedin") or c.get("urls")), "points": 1.0},
        {"key": "summary", "ok": "summary" in r.sections, "points": 0.5},
    ]
