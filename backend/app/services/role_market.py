"""Live demand per role for the role-choosing screen, from real FreeHire postings.

A background thread refreshes it while the app runs, and opening the screen starts a refresh when the data is stale. Students
read from memory, so the screen never waits on the network. When a refresh fails, the last real result stays and is marked
stale; nothing is ever made up.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import select

from ..core.config import settings
from ..models import Role
from . import freehire

logger = logging.getLogger(__name__)

_cache: dict[str, dict] = {}
_state = {"refreshed_at": 0.0, "running": False, "error": None}
_lock = threading.Lock()
SAMPLE_SIZE = 30


def summarise(role: Role, raws: list[dict], meta: dict) -> dict:
    """Openings, top places and top skills, counted from the postings themselves."""
    places, skills = Counter(), Counter()
    for raw in raws:
        for city in (raw.get("cities") or [])[:2]:
            places[str(city)] += 1
        for slug in raw.get("skills") or []:
            skills[freehire.SLUG_NAMES.get(slug, str(slug).replace("-", " "))] += 1
    fit_for_students = [r for r in raws if not freehire.too_senior(r.get("title") or "", freehire._meta(r))]
    return {"role_id": str(role.id), "openings": int(meta.get("total") or len(raws)), "top_locations": [p for p, _ in places.most_common(3)],
            "top_skills": [s for s, _ in skills.most_common(5)],
            "samples": [{"title": r.get("title"), "company": r.get("company"), "url": r.get("url"), "posted_at": r.get("posted_at")} for r in fit_for_students[:3]],
            "updated_at": datetime.now(UTC).isoformat()}


def refresh(db, client=None) -> int:
    """Refresh every role. Returns how many roles were updated."""
    client = client or freehire.Client()
    done = 0
    for role in db.execute(select(Role)).scalars():
        try:
            raws, meta = client.search(q=freehire.role_query(role), **freehire.fresher_filters(), limit=SAMPLE_SIZE)
        except freehire.FreeHireError as exc:
            _state["error"] = exc.code
            logger.warning("role market refresh stopped at %s: %s", role.title_en, exc.code)
            if exc.code == "rate_limited":
                break
            continue
        _cache[str(role.id)] = summarise(role, raws, meta)
        done += 1
    if done:
        _state.update(refreshed_at=time.time(), error=None)
    return done


def _refresh_in_background() -> None:
    from ..core.db import SessionLocal
    with _lock:
        if _state["running"]:
            return
        _state["running"] = True
    try:
        with SessionLocal() as db:
            refresh(db)
    except Exception:  # noqa: BLE001 - keep the last real data
        logger.exception("role market refresh failed")
        _state["error"] = "unavailable"
    finally:
        _state["running"] = False


def stale() -> bool:
    return time.time() - _state["refreshed_at"] > max(1, settings.role_market_refresh_minutes) * 60


def view() -> dict:
    """What the screen shows now. Starts a refresh if the data is old."""
    enabled = freehire.enabled() and settings.role_market_refresh_minutes > 0
    if enabled and stale() and not _state["running"]:
        threading.Thread(target=_refresh_in_background, name="role-market", daemon=True).start()
    return {"enabled": enabled, "roles": dict(_cache), "stale": stale(), "refreshing": _state["running"], "error": _state["error"],
            "refreshed_at": datetime.fromtimestamp(_state["refreshed_at"], UTC).isoformat() if _state["refreshed_at"] else None}


def start_scheduler() -> None:
    """Keeps the data fresh while the app runs."""
    minutes = settings.role_market_refresh_minutes
    if not freehire.enabled() or minutes <= 0:
        return

    def loop():
        while True:
            _refresh_in_background()
            time.sleep(minutes * 60)
    threading.Thread(target=loop, name="role-market-scheduler", daemon=True).start()
