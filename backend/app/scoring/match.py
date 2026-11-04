"""Boundary-safe keyword matching.

KEPT from ResumeDOG `services/finder/search.py:40 tag_test` (port of the prototype's `tagPattern`):
a needle that starts with a Latin letter/digit must not follow one, and one that ends with one must not be
followed by one, so 'java' finds 'Java/Spring' but not 'JavaScript'; 'c++' and '.net' work; a needle in
Assamese script is found wherever it is written (never `\\b`: it does not fire beside Indic letters).
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_SPACES = re.compile(r"\s+")
_ALNUM = set("abcdefghijklmnopqrstuvwxyz0123456789")


def needle(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").casefold()


@lru_cache(maxsize=16384)
def tag_test(tag: str):
    """A predicate `hay -> bool` for one needle. Pure, so it is compiled once per distinct tag."""
    t = _SPACES.sub(" ", needle(tag)).strip()
    if not t:
        return lambda text: False
    left = "(?<![a-z0-9])" if t[0] in _ALNUM else ""
    right = "(?![a-z0-9])" if t[-1] in _ALNUM else ""
    if not left and not right:
        return lambda text: t in text
    found = re.compile(left + re.escape(t) + right).search
    return lambda text: t in text and found(text) is not None


def haystack(text: str) -> str:
    return _SPACES.sub(" ", needle(text))


def mentions(text: str, names: list[str]) -> str | None:
    """The first of `names` mentioned in `text` (as a whole token), or None."""
    hay = haystack(text)
    for n in names:
        if n and tag_test(n)(hay):
            return n
    return None


def line_mentioning(lines: list[str], names: list[str]) -> str | None:
    for ln in lines:
        if ln.strip() and mentions(ln, names):
            return ln.strip()
    return None
