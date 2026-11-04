"""Deterministic rubric used when the LLM is unavailable or its JSON fails validation twice.

Same 0-5 scale as the LLM rubric, so the engine treats both alike; `Rubric.source` records which one ran.
"""
from __future__ import annotations

import re

_EVIDENCE_WORDS = re.compile(
    r"(project|built|developed|implemented|designed|deployed|intern|internship|certif|course|hackathon|"
    r"published|research|thesis|freelance|client|award|won|led|প্ৰকল্প|ইণ্টাৰ্ণ|প্ৰমাণপত্ৰ|তৈয়াৰ|নিৰ্মাণ)",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d+(\.\d+)?\s*(%|x|k|\+|users|records|rows|students|ms|sec)", re.IGNORECASE)
_YEAR = re.compile(r"\b(20\d{2})\b")
_ACTION_VERBS = {
    "built", "developed", "designed", "implemented", "created", "led", "managed", "analysed", "analyzed",
    "improved", "reduced", "increased", "automated", "deployed", "wrote", "organised", "organized", "trained",
    "launched", "optimised", "optimized", "delivered", "conducted", "coordinated", "taught", "researched",
}


def evidence_score(line: str | None) -> int:
    if not line or line == "(planned)":
        return 1
    s = 1
    used = bool(_EVIDENCE_WORDS.search(line))
    if used:
        s += 2
    elif line.count(",") + line.count("|") + line.count(";") >= 3:
        return 1          # a bare list of skills: only listed, however long the list is (SCORING_REVIEW F-4)
    if _NUMBER.search(line):
        s += 1
    if len(line) > 60:
        s += 1
    return min(5, s)


def recency_depth_score(lines: list[str], current_year: int = 2026) -> int:
    years = [int(y) for y in _YEAR.findall("\n".join(lines))]
    recent = any(current_year - y <= 1 for y in years)
    projects = sum(1 for ln in lines if _EVIDENCE_WORDS.search(ln))
    s = 1 + (1 if recent else 0) + min(3, projects // 2)
    return min(5, s)


def clarity_score(lines: list[str]) -> int:
    bullets = [ln.strip("•-* ").strip() for ln in lines if ln.strip().startswith(("•", "-", "*"))]
    content = bullets or [ln.strip() for ln in lines if len(ln.strip()) > 30]
    if not content:
        return 1
    action = sum(1 for b in content if b.split(" ", 1)[0].lower().rstrip(",.") in _ACTION_VERBS)
    quantified = sum(1 for b in content if _NUMBER.search(b))
    ratio = (action + quantified) / (2 * len(content))
    return max(1, min(5, 1 + round(ratio * 5)))
