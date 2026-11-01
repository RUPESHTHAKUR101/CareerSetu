"""Unicode helpers. All Assamese text is stored NFC so the same word always matches (spec 10.1)."""
from __future__ import annotations

import unicodedata
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.types import String, Text


def nfc(value: Any) -> Any:
    """NFC-normalise a string, or every string inside a list / dict (recursively). Other values pass through."""
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [nfc(v) for v in value]
    if isinstance(value, tuple):
        return tuple(nfc(v) for v in value)
    if isinstance(value, dict):
        return {nfc(k) if isinstance(k, str) else k: nfc(v) for k, v in value.items()}
    return value


def nfc_normalize_instance(obj: Any) -> None:
    """Normalise every text-like column (text, varchar, citext, text[], jsonb) on an ORM instance in place."""
    try:
        mapper = sa_inspect(obj).mapper
    except Exception:  # not an ORM instance
        return
    for col in mapper.columns:
        key = col.key
        if key not in obj.__dict__:
            continue
        value = obj.__dict__[key]
        if value is None:
            continue
        type_ = col.type
        is_textual = isinstance(type_, (String, Text)) or type_.__class__.__name__ in ("CITEXT", "ARRAY", "JSONB", "JSON")
        if is_textual:
            normalised = nfc(value)
            if normalised != value:
                setattr(obj, key, normalised)


def clip(text: str | None, limit: int) -> str:
    return (text or "")[:limit]
