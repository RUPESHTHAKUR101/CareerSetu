"""Test setup.

Unit tests run with the deterministic mock LLM and hash embeddings (no network, no model download).
Scenario tests (test_scenarios.py) need TEST_DATABASE_URL; they use the real LLM when LLM_API_KEY is set.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# Pick up TEST_DATABASE_URL / LLM settings from the repo-root .env without exporting them by hand.
_env = BACKEND.parent / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        _k, _, _v = _line.partition("=")
        if _k.strip() in ("TEST_DATABASE_URL", "LLM_PROVIDER", "LLM_API_KEY", "SEED_DEMO_PASSWORD") and _v.strip():
            os.environ.setdefault(_k.strip(), _v.strip())

REAL_LLM = bool(os.environ.get("LLM_API_KEY")) and os.environ.get("LLM_PROVIDER", "") in ("gemini", "anthropic")
if not REAL_LLM:
    os.environ["LLM_PROVIDER"] = "mock"
    os.environ["LLM_API_KEY"] = ""
os.environ.setdefault("EMBEDDINGS_BACKEND", "hash")
# Most tests register and go straight on; tests/test_auth_profile.py switches verification on and reads the code
# from the response (EMAIL_DEV_ECHO). FreeHire is never called from tests (they pass a fake client).
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "false"
os.environ["EMAIL_DEV_ECHO"] = "true"
os.environ.setdefault("FREEHIRE_ENABLED", "true")
os.environ.setdefault("XLIT_URL", "")
# The suite signs up many accounts from one address, and tries wrong passwords on purpose.
os.environ.setdefault("REGISTER_RATE_LIMIT_PER_MINUTE", "0")
os.environ.setdefault("LOGIN_FAILURES_ALLOWED", "0")
os.environ.setdefault("FORGOT_RATE_LIMIT_PER_MINUTE", "0")
os.environ.setdefault("ROLE_MARKET_REFRESH_MINUTES", "0")
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
