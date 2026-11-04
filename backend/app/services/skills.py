"""Skill normalisation: map any name (English, Assamese, romanized Assamese) to the taxonomy.

Order: exact alias -> pg_trgm similarity on skill_aliases (spec 10.4 key query) -> embedding nearest neighbour.
`scan_lines` is the deterministic pass: every taxonomy alias found in the text (boundary-safe `tag_test`), with
the line it was found on. ADAPTED from ResumeDOG jobfit.py:131 ("never add a skill the source lacks"): a skill
only enters a resume with a line of that resume as evidence.
"""
from __future__ import annotations

import re
import threading
import uuid
from difflib import SequenceMatcher
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..core.config import settings
from ..llm.language import allow_latin
from ..models import SkillAlias, SkillTaxonomy
from ..scoring.match import haystack, tag_test
from .embeddings import embed_one

TRIGRAM_MIN = 0.45
WORD_MATCH_MIN = 0.8     # a fuzzy match may fix spelling, never swap or drop a word (see _plausible)
EMBED_MIN = 0.90

# Too general to mean the skill when found in a resume: "Computer Science" is a degree, not the exam subject General Science.
# Typing the word still finds the skill (exact lookup); only the scan of resume and job text skips it.
_NOT_ALONE = {"science"}

_alias_cache: list[tuple[str, uuid.UUID, object]] | None = None
_alias_exact: dict[str, uuid.UUID] = {}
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
    global _alias_cache, _alias_exact
    with _lock:
        if _alias_cache is None:
            rows = db.execute(select(SkillAlias.alias, SkillAlias.skill_id)).all()
            # longest first so "Power BI" wins over "BI"-like shorter aliases
            _alias_cache = sorted(((a, sid, tag_test(a)) for a, sid in rows if len(a) >= 2 and a.lower() not in _NOT_ALONE),
                                  key=lambda t: -len(t[0]))
            exact: dict[str, uuid.UUID] = {}
            for a, sid in rows:
                exact.setdefault(a.strip().lower(), sid)
            _alias_exact = exact
            allow_latin(a for a, _ in rows)
    return _alias_cache


def invalidate_cache() -> None:
    global _alias_cache, _alias_exact
    with _lock:
        _alias_cache = None
        _alias_exact = {}


def names_by_id(db: Session, ids) -> dict:
    """skill id -> row with .id / .name_en / .name_as / .category (no embedding: decoding 768 floats per skill was
    most of a scan's time)."""
    ids = list(ids)
    if not ids:
        return {}
    rows = db.execute(select(SkillTaxonomy.id, SkillTaxonomy.name_en, SkillTaxonomy.name_as, SkillTaxonomy.category)
                      .where(SkillTaxonomy.id.in_(ids))).all()
    return {r.id: r for r in rows}


def scan_lines(db: Session, lines: list[str]) -> list[FoundSkill]:
    """Every taxonomy alias found in the text, with the first line it appears on as evidence.

    One pass over the whole text first keeps only the aliases that occur anywhere (a few dozen of ~2,600), and only
    those are tested line by line. Lines are joined with a space, which every boundary test treats like a line
    break, so an alias found in a line is always found in the whole text: the result is the same as testing every
    alias on every line, about 20x faster."""
    found: dict[uuid.UUID, FoundSkill] = {}
    aliases = _aliases(db)
    hays = [(no, line, haystack(line)) for no, line in enumerate(lines, 1) if line.strip()]
    if not hays:
        return []
    whole = " ".join(h for _, _, h in hays)
    present = [(sid, test) for _alias, sid, test in aliases if test(whole)]
    for no, line, hay in hays:
        for sid, test in present:
            if sid not in found and test(hay):
                found[sid] = FoundSkill(sid, "", line.strip()[:300], no, 2, "alias")
    meta = names_by_id(db, found)
    for sid, f in found.items():
        f.name_en = meta[sid].name_en if sid in meta else ""
    return list(found.values())


def map_name(db: Session, name: str, *, semantic: bool = True) -> tuple[uuid.UUID | None, str]:
    """Name -> taxonomy skill: exact alias, exact name, spelling-only trigram match, then (semantic=True) the nearest
    embedding. Callers mapping many machine-made tags (FreeHire slugs) pass semantic=False: one embedding per tag is
    slow on CPU and a tag that is not a spelling variant of a skill is better left unmapped."""
    term = (name or "").strip()
    if not term:
        return None, "none"
    _aliases(db)
    if term.lower() in _alias_exact:      # in-memory first: most LLM-extracted names are exact aliases
        return _alias_exact[term.lower()], "alias"
    exact = db.execute(select(SkillAlias.skill_id).where(func.lower(SkillAlias.alias) == term.lower()).limit(1)).scalar()
    if exact:
        return exact, "alias"
    exact_name = db.execute(select(SkillTaxonomy.id).where(func.lower(SkillTaxonomy.name_en) == term.lower())).scalar()
    if exact_name:
        return exact_name, "alias"
    rows = db.execute(text(
        "SELECT skill_id, alias, similarity(alias, :t) AS s FROM skill_aliases WHERE alias % :t ORDER BY s DESC LIMIT 5"
    ), {"t": term}).all()
    for row in rows:
        if row.s >= TRIGRAM_MIN and _plausible(term, row.alias):
            return row.skill_id, "trigram"
    if semantic and settings.embeddings_backend == "e5":
        vec = embed_one(term, "query")
        row = db.execute(text(
            "SELECT id, 1 - (embedding <=> CAST(:v AS vector)) AS s FROM skill_taxonomy "
            "WHERE embedding IS NOT NULL ORDER BY embedding <=> CAST(:v AS vector) LIMIT 1"
        ), {"v": str(vec)}).first()
        if row and row.s >= EMBED_MIN:
            return row.id, "embedding"
    return None, "none"


_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def _plausible(term: str, alias: str) -> bool:
    """Is `alias` a spelling variant of `term`, not a different skill that shares a word?

    Trigram similarity alone matched "data science" to General Science (alias "science"), "risk assessment" to
    Assessment and Evaluation, "financial reporting" to Journalism ("reporting") and "vendor management" to Event
    Management. Every one of those drops or swaps a word of the term, while the real fixes ("javascrpt",
    "machine learnin", "postgre sql") only fix letters or spacing. So: the two match with spaces removed, or every
    word of the term is a close spelling (ratio >= 0.8) of a word of the alias. The alias may have extra words
    ("rest" -> "rest api")."""
    t_words = [w.casefold() for w in _WORD.findall(term)]
    a_words = [w.casefold() for w in _WORD.findall(alias)]
    if not t_words or not a_words:
        return False
    if SequenceMatcher(None, "".join(t_words), "".join(a_words)).ratio() >= 0.9:
        return True
    return all(max(SequenceMatcher(None, tw, aw).ratio() for aw in a_words) >= WORD_MATCH_MIN for tw in t_words)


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
        level = max(1, min(5, int(s.get("level") or 1)))   # no stated level = only listed (proficiency unknown)
        if sid in by_id:
            by_id[sid].level = max(by_id[sid].level, level)
            continue
        by_id[sid] = FoundSkill(sid, "", lines[line_no - 1].strip()[:300], line_no, level, "llm_" + how)
    meta = names_by_id(db, by_id)
    for sid, f in by_id.items():
        f.name_en = meta[sid].name_en if sid in meta else f.name_en
    return sorted(by_id.values(), key=lambda f: (f.line_no or 10**6, f.name_en))
