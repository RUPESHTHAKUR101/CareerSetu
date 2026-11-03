"""Skill levels and gap priority for a scored role, computed in code (never by the LLM).

Level of each role skill, from how it was matched and its rubric evidence (0-5):
  strong        confirmed skill with evidence >= 4 (a project, result or real use is shown)
  intermediate  confirmed skill with evidence 3, or a stated level >= 3
  beginner      confirmed with weak evidence (<= 2), or only mentioned in the text
  missing       not found
Priority of acting on it, from must-have status and the role weight:
  high    missing must-have
  medium  missing skill with weight >= 0.6, or a must-have at beginner level
  low     everything else
"""
from __future__ import annotations

LEVELS = ("strong", "intermediate", "beginner", "missing")
PRIORITIES = ("high", "medium", "low")


def level_of(how: str | None, evidence: int | None, stated_level: int | None = None) -> str:
    if how is None:
        return "missing"
    if how != "confirmed":
        return "beginner"
    e = 2 if evidence is None else int(evidence)
    if e >= 4:
        return "strong"
    if e == 3 or (stated_level or 0) >= 3:
        return "intermediate"
    return "beginner"


def priority_of(level: str, must_have: bool, weight: float) -> str:
    if level == "missing":
        return "high" if must_have else ("medium" if weight >= 0.6 else "low")
    if level == "beginner" and must_have:
        return "medium"
    return "low"


def skill_levels(meta: dict) -> dict:
    """meta: a score's `_meta` (matched_skills, missing_skills, rubric_evidence). Returns rows and counts."""
    ev = meta.get("rubric_evidence") or {}
    rows = []
    for m in meta.get("matched_skills", []):
        lvl = level_of(m.get("how"), ev.get(m["skill_id"]), m.get("level"))
        rows.append({"skill_id": m["skill_id"], "name_en": m["name_en"], "name_as": m.get("name_as"), "level": lvl,
                     "must_have": bool(m.get("must_have")), "weight": float(m.get("weight", 0)),
                     "priority": priority_of(lvl, bool(m.get("must_have")), float(m.get("weight", 0))),
                     "evidence_line": m.get("evidence_line")})
    for m in meta.get("missing_skills", []):
        rows.append({"skill_id": m["skill_id"], "name_en": m["name_en"], "name_as": m.get("name_as"), "level": "missing",
                     "must_have": bool(m.get("must_have")), "weight": float(m.get("weight", 0)),
                     "priority": priority_of("missing", bool(m.get("must_have")), float(m.get("weight", 0))),
                     "evidence_line": None})
    order = {p: i for i, p in enumerate(PRIORITIES)}
    rows.sort(key=lambda r: (order[r["priority"]], LEVELS.index(r["level"]) * -1, -r["weight"], r["name_en"]))
    return {"skills": rows,
            "levels": {lv: sum(1 for r in rows if r["level"] == lv) for lv in LEVELS},
            "priorities": {p: sum(1 for r in rows if r["priority"] == p) for p in PRIORITIES}}
