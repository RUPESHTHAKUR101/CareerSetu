"""The hard spending cap for the paid AI service.

Spend is kept in a small ledger file, not the database, so restarts and database resets cannot wipe it. A call first
reserves its worst possible cost; if that would pass the cap the call is never sent. Afterwards the reservation is
replaced by the real cost from the API's usage figures, and it stays at the worst case whenever the real cost is unknown
(a dropped connection, a stream stopped early, a crash). Anything unreadable refuses the call: the cap fails closed.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ..core.config import settings

logger = logging.getLogger(__name__)

# LLM_BUDGET_USD can lower the cap but never raise it past this.
HARD_CEILING_USD = 9.50

# Claude Sonnet 5.5, US dollars per million tokens.
PRICE_INPUT, PRICE_OUTPUT, PRICE_CACHE_READ, PRICE_CACHE_WRITE = 2.00, 10.00, 0.20, 2.50

_THREADS = threading.Lock()
_STALE_LOCK_SECONDS = 30


def cap_usd() -> float:
    return max(0.0, min(settings.llm_budget_usd, HARD_CEILING_USD))


def _path() -> Path:
    return Path(settings.var_dir) / "llm_budget.json"


@contextmanager
def _locked() -> Iterator[None]:
    """One writer at a time, across threads and processes (the API, scripts)."""
    lock = _path().with_suffix(".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with _THREADS:
        deadline = time.monotonic() + 5
        while True:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except (FileExistsError, PermissionError):
                try:
                    if time.time() - lock.stat().st_mtime > _STALE_LOCK_SECONDS:
                        lock.unlink()    # left behind by a crash
                except OSError:
                    pass
                if time.monotonic() > deadline:
                    raise TimeoutError("budget ledger is busy") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            os.close(fd)
            lock.unlink(missing_ok=True)


def _read() -> dict:
    path = _path()
    if not path.exists():
        return {"spent_usd": 0.0, "calls": 0}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data.get("spent_usd"), (int, float)) or data["spent_usd"] < 0:
        raise ValueError("bad budget ledger")
    return data


def _write(data: dict) -> None:
    data["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, _path())


def worst_case_usd(system: str, user: str, max_tokens: int) -> float:
    # A token is never shorter than one byte, so the byte count is a true upper bound on the input tokens.
    input_tokens = len(system.encode("utf-8")) + len(user.encode("utf-8")) + 64
    return (input_tokens * PRICE_INPUT + max_tokens * PRICE_OUTPUT) / 1_000_000


def actual_usd(usage) -> float:
    def n(field: str) -> int:
        return getattr(usage, field, 0) or 0
    return (n("input_tokens") * PRICE_INPUT + n("output_tokens") * PRICE_OUTPUT
            + n("cache_read_input_tokens") * PRICE_CACHE_READ
            + n("cache_creation_input_tokens") * PRICE_CACHE_WRITE) / 1_000_000


def reserve(amount: float) -> bool:
    """Count this call's worst case now. False means it must not be sent."""
    try:
        with _locked():
            data = _read()
            if data["spent_usd"] + amount > cap_usd():
                return False
            data["spent_usd"] += amount
            data["calls"] = data.get("calls", 0) + 1
            _write(data)
            return True
    except (OSError, ValueError) as exc:
        logger.error("budget ledger unavailable, refusing the AI call: %s", type(exc).__name__)
        return False


def settle(reserved: float, actual: float) -> None:
    """Replace a reservation with the real cost. If this fails the higher worst case simply stays counted."""
    try:
        with _locked():
            data = _read()
            data["spent_usd"] = max(0.0, data["spent_usd"] - reserved + actual)
            _write(data)
    except (OSError, ValueError) as exc:
        logger.error("budget ledger not updated: %s", type(exc).__name__)


def status() -> dict:
    """For GET /health. Holds amounts only."""
    cap = cap_usd()
    try:
        data = _read()
    except (OSError, ValueError):
        return {"cap_usd": cap, "spent_usd": None, "remaining_usd": 0.0, "calls": None, "ledger_ok": False}
    spent = data["spent_usd"]
    return {"cap_usd": cap, "spent_usd": round(spent, 4), "remaining_usd": round(max(0.0, cap - spent), 4),
            "calls": data.get("calls", 0), "ledger_ok": True}
