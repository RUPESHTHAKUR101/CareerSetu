"""POST /transliterate backend (spec 12.5).

Order: override dictionary (translit_overrides + romanized skill aliases) -> IndicXlit sidecar
(XlitEngine("as", beam_width=10, rescore=True), loaded once in its own Python 3.9 container) -> LLM read-as-Assamese
fallback -> rule-based transliteration. Candidates with Assamese ৰ always rank above any containing Bengali র.
"""
from __future__ import annotations

import logging
import re
import unicodedata

import httpx
from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..core.config import settings
from ..llm import gateway
from ..llm.language import ASSAMESE_RA, BENGALI_RA
from ..models import SkillAlias, SkillTaxonomy, TranslitAccept, TranslitOverride, User
from . import rules

logger = logging.getLogger(__name__)
_xlit_down_until = 0.0
MIN_STUDENTS_TO_LEARN = 5      # a pair students taught us appears for everyone only once this many have accepted it
_ASSAMESE_ONLY = re.compile(r"^[\u0980-\u09ff\u200c\u200d ]+$")
_ROMAN_ONLY = re.compile(r"^[a-z' -]+$")


def rank(candidates: list[str]) -> list[str]:
    """Stable: Assamese-ৰ forms first, Bengali-র forms last, duplicates removed."""
    seen: list[str] = []
    for c in candidates:
        c = unicodedata.normalize("NFC", (c or "").strip())
        if c and c not in seen:
            seen.append(c)

    def bad(c: str) -> int:
        return 1 if (BENGALI_RA in c and ASSAMESE_RA not in c) else 0
    return sorted(seen, key=bad)


def _overrides(db: Session, roman: str) -> list[str]:
    key = roman.lower()
    rows = db.execute(
        select(TranslitOverride.assamese).where(
            func.lower(TranslitOverride.roman) == key,
            or_(TranslitOverride.source != "user_accepted", TranslitOverride.hit_count >= MIN_STUDENTS_TO_LEARN))
        # the reviewed dictionary always comes first
        .order_by(case((TranslitOverride.source == "user_accepted", 1), else_=0), TranslitOverride.hit_count.desc())
    ).scalars().all()
    skill_rows = db.execute(
        select(SkillTaxonomy.name_as).join(SkillAlias, SkillAlias.skill_id == SkillTaxonomy.id)
        .where(func.lower(SkillAlias.alias) == key, SkillAlias.script.in_(("romanized_as", "latin")),
               SkillTaxonomy.name_as.is_not(None))
    ).scalars().all()
    return list(rows) + [s.replace("REVIEW_AS", "").strip() for s in skill_rows]


def _xlit(word: str, topk: int) -> list[str]:
    import time
    global _xlit_down_until
    if not settings.xlit_url or time.time() < _xlit_down_until:
        return []
    try:
        r = httpx.post(settings.xlit_url.rstrip("/") + "/tl", json={"text": word, "topk": topk}, timeout=2.5)
        r.raise_for_status()
        return list(r.json().get("candidates", []))
    except Exception as exc:  # noqa: BLE001
        logger.info("xlit unavailable (%s); falling back", type(exc).__name__)
        _xlit_down_until = time.time() + 60
        return []


def transliterate(db: Session, text: str, topk: int = 4) -> dict:
    text = (text or "").strip()[:64]
    topk = max(1, min(topk, 8))
    if not text:
        return {"candidates": [], "source": "empty"}
    over = _overrides(db, text)
    source = "override" if over else ""
    model = _xlit(text, topk)
    if model:
        source = source or "indicxlit"
    else:
        res = gateway.generate("translit", {"text": text, "topk": topk}, "as")
        if res.source in ("llm", "cache"):
            model = res.output.get("candidates", [])
            source = source or "llm"
        else:
            model = rules.transliterate_word(text, topk)
            source = source or "rules"
    return {"candidates": rank(over + model)[:topk], "source": source}


def transliterate_sentence(db: Session, text: str) -> str:
    """Romanized Assamese sentence -> Assamese script, word by word (override -> IndicXlit -> rules; no LLM call
    per word). Words already in Assamese script and punctuation are kept."""
    import re

    def one(word: str) -> str:
        over = _overrides(db, word)
        if over:
            return rank(over)[0]
        model = _xlit(word, 1)
        if model:
            return rank(model)[0]
        cands = rules.transliterate_word(word, 1)
        return cands[0] if cands else word
    return re.sub(r"[A-Za-z]+", lambda m: one(m.group(0)), text or "")


def record_accept(db: Session, user: User, roman: str, assamese: str) -> None:
    """A student tapped a chip: count it, so accepted pairs grow the override dictionary (spec 12.5 step 5). Each student
    counts once and throwaway demo accounts not at all, so one person cannot put their own text in front of everyone."""
    roman = roman.strip().lower()[:64]
    assamese = unicodedata.normalize("NFC", assamese.strip())[:64]
    if not _ROMAN_ONLY.match(roman) or not _ASSAMESE_ONLY.match(assamese) or str(user.email).startswith("demo-"):
        return
    row = db.execute(select(TranslitOverride).where(func.lower(TranslitOverride.roman) == roman,
                                                    TranslitOverride.assamese == assamese)).scalars().first()
    if row is None:
        row = TranslitOverride(roman=roman, assamese=assamese, source="user_accepted", hit_count=0)
        db.add(row)
        db.flush()
    added = db.execute(insert(TranslitAccept).values(user_id=user.id, override_id=row.id).on_conflict_do_nothing()
                       .returning(TranslitAccept.user_id)).first()
    if added:
        row.hit_count += 1
    db.commit()
