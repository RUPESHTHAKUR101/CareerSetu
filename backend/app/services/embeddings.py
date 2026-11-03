"""Embeddings: sentence-transformers intfloat/multilingual-e5-base (768 dims), run locally.

e5 expects a "query: " or "passage: " prefix. Vectors are L2-normalised, so cosine distance works with pgvector's
vector_cosine_ops. EMBEDDINGS_BACKEND=hash gives a deterministic character-trigram vector of the same size for
offline tests (no model download); it is never used for the demo.
"""
from __future__ import annotations

import hashlib
import logging
import math
import threading
import unicodedata

from ..core.config import settings

logger = logging.getLogger(__name__)
DIM = 768
_model = None
_lock = threading.Lock()


def _e5():
    global _model
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer
            logger.info("loading embedding model %s", settings.embeddings_model)
            try:  # cached copy first: no network round trips on a flaky venue connection
                _model = SentenceTransformer(settings.embeddings_model, device="cpu", local_files_only=True)
            except Exception:  # noqa: BLE001 — not cached yet: download once
                _model = SentenceTransformer(settings.embeddings_model, device="cpu")
    return _model


def is_ready() -> bool:
    """True once the embedding model is loaded (always true for the hash test backend)."""
    return settings.embeddings_backend != "e5" or _model is not None


def warm_up() -> None:
    """Load the model in the background at API start, so the first job search does not wait ~a minute for it."""
    if settings.embeddings_backend != "e5":
        return
    threading.Thread(target=lambda: embed(["warm up"]), name="e5-warmup", daemon=True).start()


def _hash_vec(text: str) -> list[float]:
    t = unicodedata.normalize("NFC", (text or "").lower())
    t = f"  {t}  "
    v = [0.0] * DIM
    for i in range(len(t) - 2):
        h = int.from_bytes(hashlib.blake2b(t[i:i + 3].encode(), digest_size=4).digest(), "little")
        v[h % DIM] += 1.0 if (h >> 31) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed(texts: list[str], kind: str = "passage") -> list[list[float]]:
    if not texts:
        return []
    if settings.embeddings_backend == "hash":
        return [_hash_vec(t) for t in texts]
    prefix = "query: " if kind == "query" else "passage: "
    vecs = _e5().encode([prefix + (t or "") for t in texts], normalize_embeddings=True, batch_size=32,
                        show_progress_bar=False)
    return [list(map(float, v)) for v in vecs]


def embed_one(text: str, kind: str = "query") -> list[float]:
    return embed([text], kind)[0]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
