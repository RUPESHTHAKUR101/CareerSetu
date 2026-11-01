"""Per-user fixed-window rate limit for AI endpoints.

ADAPTED from ResumeDOG `services/ratelimit.py` (fixed window: INCR + TTL when the key is new, keys under `rl:`).
Redis when REDIS_URL is set; otherwise an in-process window (fine for a single API process / the demo).
"""
from __future__ import annotations

import threading
import time

from .config import settings
from .errors import AppError

_mem: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()
_redis = None


def _redis_client():
    global _redis
    if _redis is None and settings.redis_url:
        try:
            import redis
            _redis = redis.Redis.from_url(settings.redis_url, socket_timeout=0.5)
            _redis.ping()
        except Exception:  # noqa: BLE001
            _redis = False
    return _redis or None


def hit(key: str, limit: int, window_s: int = 60) -> bool:
    """True when this hit is allowed."""
    r = _redis_client()
    if r:
        try:
            k = f"rl:{key}"
            n = r.incr(k)
            if n == 1 or r.ttl(k) < 0:
                r.expire(k, window_s)
            return n <= limit
        except Exception:  # noqa: BLE001 — fall through to memory
            pass
    now = time.time()
    with _lock:
        count, start = _mem.get(key, (0, now))
        if now - start >= window_s:
            count, start = 0, now
        count += 1
        _mem[key] = (count, start)
        return count <= limit


def check_ai(user_id: str) -> None:
    if not hit(f"ai:{user_id}", settings.ai_rate_limit_per_minute):
        raise AppError("rate_limited")


def reset() -> None:
    with _lock:
        _mem.clear()
