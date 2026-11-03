"""Unit tests: detect_lang, bengali_drift, NFC helper, transliteration rules and ranking."""
from __future__ import annotations

import unicodedata

from app.core.text import nfc
from app.llm.language import bengali_drift, detect_lang, drift_details, input_kind, repair_ra
from app.translit.rules import transliterate_word
from app.translit.service import rank


# ── detect_lang ─────────────────────────────────────────────────────────────
def test_assamese_script_is_as():
    assert detect_lang("মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ ছাত্ৰ।") == "as"


def test_english_is_en():
    assert detect_lang("I know Python and SQL and want to be a data analyst") == "en"


def test_latin_in_assamese_session_is_romanized_assamese():
    # Latin text with no clear English in an Assamese session is read as romanized Assamese (pasted WhatsApp text)
    assert detect_lang("python sql data analyst", session_lang="as") == "as"
    assert input_kind("python sql data analyst", session_lang="as") == "romanized_as"
    assert input_kind("moi python aru sql jano", session_lang="as") == "romanized_as"


def test_plain_english_stays_english_in_assamese_session():
    # D-43: a real English sentence must not be transliterated into Assamese script
    text = "I am a B.Tech CSE student at Dibrugarh University. I know Python, SQL, Excel and Power BI."
    assert detect_lang(text, session_lang="as") == "en"
    assert input_kind(text, session_lang="as") == "english"
    assert input_kind("I know Python", session_lang="as") == "english"
    # romanized Assamese mixed with a few English words is still Assamese
    assert input_kind("moi data analyst hobo bisaru and i want a job", session_lang="as") == "romanized_as"


def test_romanized_assamese_detected_without_session():
    assert detect_lang("moi data analyst hobo bisaru") == "as"
    assert input_kind("moi data analyst hobo bisaru", "en") == "romanized_as"


def test_mixed_assamese_with_english_terms_is_as():
    assert detect_lang("APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?") == "as"


def test_empty_text_follows_session():
    assert detect_lang("", "as") == "as"
    assert detect_lang("123 456") == "en"


# ── bengali_drift ───────────────────────────────────────────────────────────
def test_correct_assamese_has_no_drift():
    assert bengali_drift("মোৰ নাম ৰাহুল আৰু মই Python শিকিছোঁ। আপোনাৰ বাবে এটা পৰিকল্পনা।") is False


def test_bengali_ra_without_assamese_ra_is_drift():
    assert bengali_drift("আমার নাম রাহুল") is True


def test_bengali_only_word_is_drift_even_with_assamese_ra():
    assert bengali_drift("মই ৰাহুল এবং মই ছাত্ৰ") is True
    assert drift_details("মই ৰাহুল এবং মই ছাত্ৰ")["bengali_words"] == ["এবং"]


def test_english_text_never_drifts():
    assert bengali_drift("Learn SQL and Power BI") is False


def test_repair_ra():
    assert repair_ra("রাহুল") == "ৰাহুল"
    assert not bengali_drift(repair_ra("আমার নাম রাহুল"))


# ── NFC helper ──────────────────────────────────────────────────────────────
def test_nfc_gives_one_canonical_form_for_assamese():
    # ড় can arrive precomposed (U+09DC) or as ড + nukta; U+09DC is a composition exclusion, so NFC is the
    # decomposed pair. Either input must be stored identically.
    precomposed, decomposed = "ড়", "ড়"
    assert nfc(precomposed) == nfc(decomposed) == unicodedata.normalize("NFC", decomposed)
    word_a, word_b = "ডিব্ৰুগড়", "ডিব্ৰুগড়"
    assert nfc(word_a) == nfc(word_b)
    assert nfc({"a": [precomposed], "b": 3}) == {"a": [decomposed], "b": 3}


def test_nfc_passes_non_strings():
    assert nfc(None) is None and nfc(5) == 5


# ── transliteration ─────────────────────────────────────────────────────────
def test_translit_uses_assamese_ra_never_bengali():
    for w in ["sakori", "porikha", "kori", "bisaru", "prostuti"]:
        for c in transliterate_word(w, 4):
            assert "র" not in c, (w, c)
    assert "ৰ" in transliterate_word("sakori", 1)[0]


def test_translit_known_words():
    assert transliterate_word("moi", 1)[0] == "মই"
    assert "প্ৰস্তুতি" in transliterate_word("prostuti", 4)


def test_translit_topk_bound():
    assert 1 <= len(transliterate_word("bisaru", 4)) <= 4


def test_rank_puts_assamese_ra_first():
    assert rank(["চাকরি", "চাকৰি", "চাকৰি"]) == ["চাকৰি", "চাকরি"]
