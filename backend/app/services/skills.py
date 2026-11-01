"""Skill normalisation: map any name (English, Assamese, romanized Assamese) to the taxonomy.

Order: exact alias -> pg_trgm similarity on skill_aliases (spec 10.4 key query) -> embedding nearest neighbour.
`scan_lines` is the deterministic pass: every taxonomy alias found in the text (boundary-safe `tag_test`), with
the line it was found on. ADAPTED from ResumeDOG jobfit.py:131 ("never add a skill the source lacks"): a skill
only enters a resume with a line of that resume as evidence.
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import SkillAlias, SkillTaxonomy
from ..scoring.match import haystack, tag_test
from .embeddings import embed_one

TRIGRAM_MIN = 0.45
EMBED_MIN = 0.90

_alias_cache: list[tuple[str, uuid.UUID, object]] | None = None
_lock = threading.Lock()


@dataclass
class FoundSkill:
    skill_id: uuid.UUID
    name_en: str
    evidence_line: str | None
    line_no: int | None
    level: int
    how: str


def _aliases(db: Session):
    global _alias_cache
    with _lock:
        if _alias_cache is None:
            rows = db.execute(select(SkillAlias.alias, SkillAlias.skill_id)).all()
            # longest first so "Power BI" wins over "BI"-like shorter aliases
            _alias_cache = sorted(((a, sid, tag_test(a)) for a, sid in rows if len(a) >= 2),
                                  key=lambda t: -len(t[0]))
    return _alias_cache


def invalidate_cache() -> None:
    global _alias_cache
    with _lock:
        _alias_cache = None


def names_by_id(db: Session, ids) -> dict:
    ids = list(ids)
    if not ids:
        return {}
    return {r.id: r for r in db.execute(select(SkillTaxonomy).where(SkillTaxonomy.id.in_(ids))).scalars()}


def scan_lines(db: Session, lines: list[str]) -> list[FoundSkill]:
    found: dict[uuid.UUID, FoundSkill] = {}
    aliases = _aliases(db)
    for no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        hay = haystack(line)
        for alias, sid, test in aliases:
            if sid in found:
                continue
            if test(hay):
                found[sid] = FoundSkill(sid, "", line.strip()[:300], no, 2, "alias")
    meta = names_by_id(db, found)
    for sid, f in found.items():
        f.name_en = meta[sid].name_en if sid in meta else ""
    return list(found.values())


def map_name(db: Session, name: str) -> tuple[uuid.UUID | None, str]:
    term = (name or "").strip()
    if not term:
        return None, "none"
    exact = db.execute(select(SkillAlias.skill_id).where(func.lower(SkillAlias.alias) == term.lower()).limit(1)).scalar()
    if exact:
        return exact, "alias"
    exact_name = db.execute(select(SkillTaxonomy.id).where(func.lower(SkillTaxonomy.name_en) == term.lower())).scalar()
    if exact_name:
        return exact_name, "alias"
    row = db.execute(text(
        "SELECT skill_id, similarity(alias, :t) AS s FROM skill_aliases WHERE alias % :t ORDER BY s DESC LIMIT 1"
    ), {"t": term}).first()
    if row and row.s >= TRIGRAM_MIN:
        return row.skill_id, "trigram"
    if settings.embeddings_backend == "e5":
        vec = embed_one(term, "query")
        row = db.execute(text(
            "SELECT id, 1 - (embedding <=> CAST(:v AS vector)) AS s FROM skill_taxonomy "
            "WHERE embedding IS NOT NULL ORDER BY embedding <=> CAST(:v AS vector) LIMIT 1"
        ), {"v": str(vec)}).first()
        if row and row.s >= EMBED_MIN:
            return row.id, "embedding"
    return None, "none"


def search_aliases(db: Session, term: str, limit: int = 5) -> list[dict]:
    """Fuzzy skill lookup from any script ('paithon' -> Python)."""
    rows = db.execute(text(
        "SELECT a.skill_id, a.alias, similarity(a.alias, :t) AS s, t.name_en, t.name_as "
        "FROM skill_aliases a JOIN skill_taxonomy t ON t.id = a.skill_id "
        "WHERE a.alias % :t ORDER BY s DESC LIMIT :n"), {"t": term, "n": limit * 3}).all()
    out, seen = [], set()
    for r in rows:
        if r.skill_id in seen:
            continue
        seen.add(r.skill_id)
        out.append({"skill_id": str(r.skill_id), "name_en": r.name_en, "name_as": r.name_as, "alias": r.alias,
                    "similarity": round(float(r.s), 3)})
    return out[:limit]


def merge_extracted(db: Session, lines: list[str], llm_skills: list[dict], scanned: list[FoundSkill]) -> list[FoundSkill]:
    """Union of the deterministic scan and the LLM extraction. LLM skills need a valid evidence line."""
    by_id = {f.skill_id: f for f in scanned}
    for s in llm_skills:
        line_no = s.get("line")
        if not isinstance(line_no, int) or not (1 <= line_no <= len(lines)) or not lines[line_no - 1].strip():
            continue  # no evidence in the resume -> never added
        sid, how = map_name(db, s.get("name", ""))
        if not sid:
            continue
        level = max(1, min(5, int(s.get("level") or 2)))
        if sid in by_id:
            by_id[sid].level = max(by_id[sid].level, level)
            continue
        by_id[sid] = FoundSkill(sid, "", lines[line_no - 1].strip()[:300], line_no, level, "llm_" + how)
    meta = names_by_id(db, by_id)
    for sid, f in by_id.items():
        f.name_en = meta[sid].name_en if sid in meta else f.name_en
    return sorted(by_id.values(), key=lambda f: (f.line_no or 10**6, f.name_en))
