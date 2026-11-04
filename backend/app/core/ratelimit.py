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
        if len(_mem) > 10_000:  # logged-out callers choose their own keys, so old windows must not pile up
            for old in [k for k, (_, began) in _mem.items() if now - began >= 300]:
                del _mem[old]
        count, start = _mem.get(key, (0, now))
        if now - start >= window_s:
            count, start = 0, now
        count += 1
        _mem[key] = (count, start)
        return count <= limit


def check_ai(user_id: str) -> None:
    if not hit(f"ai:{user_id}", settings.ai_rate_limit_per_minute):
        raise AppError("rate_limited")


def _count(key: str, window_s: int) -> int:
    r = _redis_client()
    if r:
        try:
            return int(r.get(f"rl:{key}") or 0)
        except Exception:  # noqa: BLE001 — fall through to memory
            pass
    with _lock:
        count, start = _mem.get(key, (0, time.time()))
        return 0 if time.time() - start >= window_s else count


def check_login(email: str, address: str) -> None:
    """Refuses further tries after too many wrong passwords for this email FROM THIS ADDRESS, or too many from one address
    overall. Counting by email alone let anyone lock a student out on purpose. Only failures count, so someone logging
    in normally is never slowed down."""
    limit = settings.login_failures_allowed
    if limit and (_count(f"login:{email.lower()}|{address}", 300) >= limit or _count(f"login-from:{address}", 300) >= limit * 5):
        raise AppError("login_limited")


def note_login_failure(email: str, address: str) -> None:
    limit = settings.login_failures_allowed
    if limit:
        hit(f"login:{email.lower()}|{address}", limit, 300)
        hit(f"login-from:{address}", limit * 5, 300)


def check_forgot(address: str) -> None:
    limit = settings.forgot_rate_limit_per_minute
    if limit and not hit(f"forgot:{address}", limit):
        raise AppError("rate_limited")


def check_register(address: str) -> None:
    limit = settings.register_rate_limit_per_minute
    if limit and not hit(f"register:{address}", limit):
        raise AppError("rate_limited")


def reset() -> None:
    with _lock:
        _mem.clear()
