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

REAL_LLM = bool(os.environ.get("LLM_API_KEY")) and os.environ.get("LLM_PROVIDER", "") in ("gemini", "anthropic")
if not REAL_LLM:
    os.environ["LLM_PROVIDER"] = "mock"
    os.environ["LLM_API_KEY"] = ""
os.environ.setdefault("EMBEDDINGS_BACKEND", "hash")
os.environ.setdefault("XLIT_URL", "")
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
