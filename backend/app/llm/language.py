"""Language engine: script detection, romanized-Assamese detection and the Bengali-drift check (spec 12.3).

Assamese and Bengali share the Unicode block U+0980-U+09FF. The cheap, reliable signal that separates them
in writing is the letter RA: Assamese writes ৰ (U+09F0) and ৱ (U+09F1); Bengali writes র (U+09B0) and has no ৱ.
"""
from __future__ import annotations

import re
import unicodedata

ASSAMESE_RA = "ৰ"   # ৰ
ASSAMESE_WA = "ৱ"   # ৱ
BENGALI_RA = "র"    # র

_BLOCK_RE = re.compile(r"[ঀ-৿]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_WORD_RE = re.compile(r"[ঀ-৿‌‍]+|[A-Za-z']+")

# Words that are Bengali, not Assamese (Assamese equivalent in the comment). Words containing র are already
# caught by the RA rule, so this list targets drift that has no র in it.
BENGALI_ONLY_WORDS = frozenset({
    "এবং",      # আৰু
    "জন্য",     # বাবে
    "নেই",      # নাই
    "সাথে",     # লগত
    "কেমন",     # কেনে
    "কোথায়",    # ক'ত
    "গুলো",     # বোৰ
    "গুলি",     # বোৰ / সমূহ
    "হবে",      # হ'ব
    "দিয়ে",     # দি
    "হয়েছে",    # হৈছে
    "আপনি",     # আপুনি
    "একটি",     # এটা
    "এটি",      # এইটো
    "তাহলে",    # তেন্তে
    "শুধু",      # কেৱল
    "খুব",      # বৰ / অতি
    "কিছু",     # কিছুমান
    "পেতে",     # পাবলৈ
    "দেখুন",    # চাওক
    "যাবে",     # যাব
    "নিন",      # লওক
})
# Text is checked in NFC (য়, ড় stay decomposed), so the word list must be NFC too.
BENGALI_ONLY_WORDS = frozenset(unicodedata.normalize("NFC", w) for w in BENGALI_ONLY_WORDS)

# Frequent romanized-Assamese words (WhatsApp style). Two or more of them mark a Latin text as Assamese.
ROMANIZED_AS_MARKERS = frozenset({
    "moi", "mur", "mor", "mok", "apuni", "apunar", "tumi", "tomar", "ami", "amar",
    "hobo", "hob", "hoi", "hoy", "nohoy", "nohoi", "bisaru", "bisarû", "bichoru", "bisari", "bisaro",
    "kene", "kenekoi", "kenekua", "kiman", "kot", "kio", "kiyo", "ki",
    "kori", "koru", "korim", "koribo", "korisu", "kora", "kam", "kaam",
    "ase", "asu", "ase", "nai", "aru", "babe", "buli", "lagi", "lage", "lagibo",
    "pora", "porhi", "porhim", "porhibo", "porisu", "xikhim", "sikhim", "xikhibo", "sikhibo", "xikhu", "sikhu",
    "sakori", "chakori", "sakoti", "bhal", "bhaal", "jano", "janu", "jani", "paru", "pari", "parim",
    "etiya", "ekhon", "dorkar", "lobo", "lom", "prostuti", "prastuti", "porikha", "porikkha", "pariksha",
    "biswabidyalay", "bishwabidyalay", "xutro", "chatra", "satro", "hoi", "kenedore", "kiba",
})


# Frequent English function words. A Latin text made of them is English even inside an Assamese session.
ENGLISH_MARKERS = frozenset({
    "i", "am", "is", "are", "was", "were", "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "from", "by", "my", "me", "we", "our", "you", "your", "have", "has", "had", "know", "want", "would",
    "like", "this", "that", "it", "be", "can", "will", "should", "how", "what", "which", "do", "does", "did",
    "student", "studying", "worked", "built", "using", "experience", "about", "also", "good", "job",
})


def assamese_ratio(text: str) -> float:
    """Share of letters (Assamese/Bengali block + Latin) that are in the Assamese/Bengali block."""
    block = len(_BLOCK_RE.findall(text or ""))
    latin = len(_LATIN_RE.findall(text or ""))
    total = block + latin
    return block / total if total else 0.0


def script_of(text: str) -> str:
    """'assamese' | 'latin' | 'mixed' | 'none'."""
    block = len(_BLOCK_RE.findall(text or ""))
    latin = len(_LATIN_RE.findall(text or ""))
    if block == 0 and latin == 0:
        return "none"
    ratio = block / (block + latin)
    if ratio >= 0.6:
        return "assamese"
    if ratio <= 0.1:
        return "latin"
    return "mixed"


def looks_romanized_assamese(text: str) -> bool:
    """True when Latin text reads as romanized Assamese ('moi data analyst hobo bisaru')."""
    words = [w.lower() for w in re.findall(r"[A-Za-z']+", text or "")]
    if not words:
        return False
    hits = sum(1 for w in words if w in ROMANIZED_AS_MARKERS)
    return hits >= 2 and hits / len(words) >= 0.25


def looks_english(text: str) -> bool:
    """True when Latin text clearly reads as English ('I am a B.Tech student and I know Python'): at least two
    English function words making up 20% of the words, and fewer than two romanized-Assamese markers."""
    words = [w.lower() for w in re.findall(r"[A-Za-z']+", text or "")]
    if not words:
        return False
    en = sum(1 for w in words if w in ENGLISH_MARKERS)
    ro = sum(1 for w in words if w in ROMANIZED_AS_MARKERS)
    return en >= 2 and en / len(words) >= 0.2 and ro < 2


def detect_lang(text: str, session_lang: str | None = None) -> str:
    """'as' or 'en'.

    * Assamese/Bengali block letters dominate -> 'as'.
    * Latin text that reads as romanized Assamese -> 'as' in any session.
    * Latin text that clearly reads as English -> 'en' in any session (D-43: it used to be transliterated into
      Assamese-script nonsense in an Assamese session, which also hid its skills from the scan).
    * Other Latin text inside an Assamese session -> 'as' (romanized Assamese, spec: pasted WhatsApp text).
    * Otherwise 'en'.
    """
    script = script_of(text)
    if script == "assamese":
        return "as"
    if script == "mixed":
        return "as" if assamese_ratio(text) >= 0.35 or session_lang == "as" else "en"
    if script == "latin":
        if looks_romanized_assamese(text):
            return "as"
        if looks_english(text):
            return "en"
        return "as" if session_lang == "as" else "en"
    return session_lang or "en"


def input_kind(text: str, session_lang: str | None = None) -> str:
    """'assamese' | 'romanized_as' | 'english' | 'mixed' (used to tell the LLM how to read the input)."""
    script = script_of(text)
    if script == "assamese":
        return "assamese"
    if script == "latin":
        return "romanized_as" if detect_lang(text, session_lang) == "as" else "english"
    if script == "mixed":
        return "mixed"
    return "english"


def bengali_drift(text: str) -> bool:
    """True if Assamese-script text shows Bengali drift.

    Rule (spec 12.3 step 4): Bengali র (U+09B0) present and Assamese ৰ (U+09F0) absent, OR any Bengali-only word.
    """
    if not text:
        return False
    t = unicodedata.normalize("NFC", text)
    if BENGALI_RA in t and ASSAMESE_RA not in t:
        return True
    words = set(_WORD_RE.findall(t))
    return bool(words & BENGALI_ONLY_WORDS)


def drift_details(text: str) -> dict:
    t = unicodedata.normalize("NFC", text or "")
    words = sorted(set(_WORD_RE.findall(t)) & BENGALI_ONLY_WORDS)
    return {
        "bengali_ra": t.count(BENGALI_RA),
        "assamese_ra": t.count(ASSAMESE_RA),
        "assamese_wa": t.count(ASSAMESE_WA),
        "bengali_words": words,
        "drift": bengali_drift(t),
    }


def repair_ra(text: str) -> str:
    """Char-level repair: in Assamese script, Bengali র is always a mis-encoding of ৰ."""
    return (text or "").replace(BENGALI_RA, ASSAMESE_RA)


_WORDS_RE = re.compile(r"[A-Za-z']+")


def english_heavy(text: str) -> bool:
    """An 'Assamese' answer that is really English prose: many English function words and under half the letters in
    the Assamese block. Skill/tool names alone (Python, SQL, Power BI) do not trigger it: they are not function words."""
    t = text or ""
    if len(t) < 40:
        return False
    fn = sum(1 for w in _WORDS_RE.findall(t) if w.lower() in ENGLISH_MARKERS)
    return fn >= 6 and assamese_ratio(t) < 0.5


def assamese_in_english(text: str) -> bool:
    """An 'English' answer that contains Assamese/Bengali-script sentences (more than a few words)."""
    t = text or ""
    return len(_BLOCK_RE.findall(t)) >= 25 and assamese_ratio(t) > 0.15


MIN_ASSAMESE_SHARE = 0.85
_URLISH = re.compile(r"https?://\S+|www\.\S+|\S+@\S+")
_USED_LINE = re.compile(r"^\s*(ব্যৱহৃত তথ্য|Used)\s*:.*$", re.M)
_LATIN_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#._/-]*")
_allowed_latin: set[str] = set()


def allow_latin(names) -> None:
    """Skill and tool names may stay in Latin letters inside Assamese text."""
    for name in names:
        _allowed_latin.update(w.lower() for w in _LATIN_TOKEN.findall(name or ""))


def assamese_share(text: str) -> float:
    """Assamese-script letters among all letters, leaving out what may stay in Latin: links, skill and tool names,
    and proper names (written with a capital). 1.0 when there are no letters to judge."""
    # The closing "data used" line names data fields, not language.
    t = _URLISH.sub(" ", _USED_LINE.sub(" ", text or ""))
    assamese = sum(1 for c in t if "\u0980" <= c <= "\u09ff" and unicodedata.category(c).startswith("L"))
    latin = sum(len(w) for w in _LATIN_TOKEN.findall(t)
                if not w[0].isupper() and "." not in w and "_" not in w and w.lower() not in _allowed_latin)
    total = assamese + latin
    return assamese / total if total else 1.0


def output_lang(text: str, ui_lang: str | None) -> str:
    """The language contract: Assamese script in the input, or an Assamese screen, means an Assamese answer, whatever the
    switch says. Romanized Assamese counts as Assamese. Otherwise English."""
    if ui_lang == "as" or _BLOCK_RE.search(text or "") or looks_romanized_assamese(text or ""):
        return "as"
    return "en"


def language_problem(text: str, lang: str) -> str | None:
    """None when the text follows the chosen language; else 'bengali' | 'english' | 'assamese'."""
    if lang == "as":
        if english_heavy(text):
            return "english"
        if len(text or "") >= 40 and assamese_share(text) < MIN_ASSAMESE_SHARE:
            return "english"
        if bengali_drift(text):
            return "bengali"
        return None
    return "assamese" if assamese_in_english(text) else None
