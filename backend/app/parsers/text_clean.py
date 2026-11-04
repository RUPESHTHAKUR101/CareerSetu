"""Text cleaning for extracted resume text.

Ported (ADAPT) from ResumeDOG `vendor/rw/services/parser_service.py`:
`_INVISIBLE_CHARS_RE` (line 40) and the generic rules of `_clean_text` (line 1793).
The Japanese-specific rules (overprinted headings, 雇用形態 re-joins) are dropped.

ZWNJ (U+200C) and ZWJ (U+200D) are deliberately KEPT: they are meaningful in Assamese/Bengali
orthography (e.g. র‍্য), so stripping them would corrupt real content.
"""
from __future__ import annotations

import re
import unicodedata

_INVISIBLE_CHARS_RE = re.compile(
    "["
    "​"        # ZERO WIDTH SPACE
    "‎‏"  # LEFT-TO-RIGHT / RIGHT-TO-LEFT MARK
    "⁠"        # WORD JOINER
    "﻿"        # ZERO WIDTH NO-BREAK SPACE (BOM)
    "­"        # SOFT HYPHEN
    "]"
)
# Symbol / Wingdings list markers extracted as private-use code points
_PUA_BULLETS_RE = re.compile("[]")
_PUA_ANY_RE = re.compile("[-]")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_DECORATIVE_LINE_RE = re.compile(r"^[_\-=*#|~.]{5,}\s*$", re.MULTILINE)


_ASSAMESE_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def to_ascii_digits(text: str) -> str:
    """Assamese digits as 0-9, for reading numbers (CGPA, years, phone). The stored text keeps what the student wrote."""
    return (text or "").translate(_ASSAMESE_DIGITS)


def looks_like_legacy_font(text: str) -> bool:
    """Text from an old non-Unicode Assamese font comes out of a PDF as private-use or accented Latin letters. It is
    not readable text, and must not be sent on as if it were."""
    letters = [c for c in (text or "") if c.isalpha() or "\ue000" <= c <= "\uf8ff"]
    if len(letters) < 40:
        return False
    odd = sum(1 for c in letters if "\ue000" <= c <= "\uf8ff" or "\u00c0" <= c <= "\u024f")
    return odd / len(letters) >= 0.25


def clean_text(text: str) -> str:
    """Normalise whitespace and junk characters, NFC-normalise, de-duplicate blank and repeated lines."""
    if not text:
        return ""
    text = _INVISIBLE_CHARS_RE.sub("", text)
    text = unicodedata.normalize("NFC", text)
    text = text.replace("–", "-").replace("—", "-")
    text = text.replace("‘", "'").replace("’", "'")
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("●", "•").replace("▪", "•")
    text = _PUA_BULLETS_RE.sub("•", text)
    text = _PUA_ANY_RE.sub("", text)
    text = _CONTROL_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = _DECORATIVE_LINE_RE.sub("", text)
    lines = [re.sub(r"[  ]{2,}", " ", ln).rstrip() for ln in text.split("\n")]
    deduped: list[str] = []
    prev = None
    for ln in lines:
        if ln != prev or not ln:
            deduped.append(ln)
        prev = ln
    out = "\n".join(deduped)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()
