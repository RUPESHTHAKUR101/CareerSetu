"""Rule-based Roman -> Assamese transliteration: the last fallback when IndicXlit and the LLM are both unavailable.

Greedy longest-match over Roman letter groups. A consonant takes the inherent vowel when followed by 'o' (Assamese
pronounces অ as 'o') or by nothing at the end of a word; a consonant followed by another consonant gets a hasanta (্)
so they form a conjunct. 'r' is always ৰ and 'w' is ৱ, so the output never contains Bengali র.
A few alternative readings ('s' as চ / ছ / স, 'oi' as ৈ or ই) give up to four candidates.
"""
from __future__ import annotations

import itertools
import re

HASANTA = "্"

CONSONANTS = {
    "kh": "খ", "gh": "ঘ", "chh": "ছ", "ch": "ছ", "jh": "ঝ", "th": "থ", "dh": "ধ", "ph": "ফ", "bh": "ভ",
    "sh": "শ", "ng": "ং", "k": "ক", "g": "গ", "c": "ক", "q": "ক", "j": "জ", "z": "জ", "t": "ত", "d": "দ",
    "n": "ন", "p": "প", "f": "ফ", "b": "ব", "m": "ম", "y": "য়", "r": "ৰ", "l": "ল", "w": "ৱ", "v": "ভ",
    "s": "চ", "x": "স", "h": "হ",
}
# roman: (independent, matra)
VOWELS = {
    "aa": ("আ", "া"), "ai": ("ঐ", "ৈ"), "au": ("ঔ", "ৌ"), "ou": ("ঔ", "ৌ"), "oi": ("ঐ", "ৈ"),
    "ee": ("ঈ", "ী"), "ii": ("ঈ", "ী"), "oo": ("উ", "ু"),
    "a": ("আ", "া"), "i": ("ই", "ি"), "u": ("উ", "ু"), "e": ("এ", "ে"), "o": ("অ", ""),
}
_C_KEYS = sorted(CONSONANTS, key=len, reverse=True)
_V_KEYS = sorted(VOWELS, key=len, reverse=True)


def _tokens(word: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    i = 0
    w = word.lower()
    while i < len(w):
        for k in _V_KEYS:
            if w.startswith(k, i):
                out.append(("v", k))
                i += len(k)
                break
        else:
            for k in _C_KEYS:
                if w.startswith(k, i):
                    out.append(("c", k))
                    i += len(k)
                    break
            else:
                out.append(("x", w[i]))
                i += 1
    # 's' directly before another consonant is স (prostuti -> প্ৰস্তুতি, assam -> অসম-like clusters)
    for j in range(len(out) - 1):
        if out[j] == ("c", "s") and out[j + 1][0] == "c":
            out[j] = ("c", "x")
    return out


def _render(tokens: list[tuple[str, str]], s_map: str, oi_split: bool) -> str:
    out: list[str] = []
    prev = None  # 'c' (bare consonant waiting for a vowel), 'v', or None
    for kind, val in tokens:
        if kind == "v" and val == "oi" and oi_split and prev == "c":
            out.append("ই")       # m-o-i -> মই (inherent o, then independent ই)
            prev = "v"
            continue
        if kind == "c":
            ch = s_map if val == "s" else CONSONANTS[val]
            if prev == "c" and val != "ng":
                out.append(HASANTA)
            out.append(ch)
            prev = "c" if val != "ng" else "v"
        elif kind == "v":
            indep, matra = VOWELS[val]
            if prev == "c":
                out.append(matra)
            else:
                out.append(indep)
            prev = "v"
        else:
            out.append(val)
            prev = None
    return "".join(out)


def transliterate_word(word: str, topk: int = 4) -> list[str]:
    if not word or not re.search(r"[A-Za-z]", word):
        return [word] if word else []
    toks = _tokens(word)
    seen: list[str] = []
    has_s = any(v == "s" for k, v in toks if k == "c")
    has_oi = any(v == "oi" for k, v in toks if k == "v")
    for oi_split, s_map in itertools.product((True, False) if has_oi else (False,), ("চ", "ছ", "স") if has_s else ("চ",)):
        cand = _render(toks, s_map, oi_split)
        if cand not in seen:
            seen.append(cand)
        if len(seen) >= topk:
            break
    return seen[:topk]


def transliterate_text(text: str) -> str:
    """Whole sentence, first candidate per Latin word; Assamese-script words and punctuation pass through."""
    def repl(m: re.Match) -> str:
        c = transliterate_word(m.group(0), 1)
        return c[0] if c else m.group(0)
    return re.sub(r"[A-Za-z]+", repl, text or "")
