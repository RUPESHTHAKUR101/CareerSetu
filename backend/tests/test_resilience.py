"""Workstream A: model fallback chains, record/replay demo mode and the live|cache|fallback source label."""
from __future__ import annotations

import re

import pytest

from app.core.config import settings
from app.llm import demo_cache, gateway, providers
from app.llm.providers import Completion, ProviderError


class FakeProvider:
    name = "fake"

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, system, user, *, tier, want_json, max_tokens):
        self.calls += 1
        return Completion(text=self.replies.pop(0), model="fake-model")

    def stream(self, system, user, *, tier, max_tokens):
        self.calls += 1
        yield from re.findall(r"\S+\s*", self.replies.pop(0))


@pytest.fixture
def iso(monkeypatch, tmp_path):
    """Gateway with no DB, an empty demo cache in tmp_path, and a provider the test installs."""
    gateway._MEM_CACHE.clear()
    monkeypatch.setattr(gateway, "_db_cache_get", lambda k: None)
    monkeypatch.setattr(gateway, "_db_cache_put", lambda *a: None)
    monkeypatch.setattr(gateway, "_log_call", lambda **k: None)
    monkeypatch.setattr(settings, "var_dir", tmp_path)
    demo_cache.reload()

    def install(provider, mode="off"):
        monkeypatch.setattr(gateway, "get_provider", lambda: provider)
        monkeypatch.setattr(settings, "llm_demo_cache", mode)
        gateway._MEM_CACHE.clear()
    yield install
    demo_cache.reload()


# ── model chains ────────────────────────────────────────────────────────────
def test_model_lists_are_parsed_in_order(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model_smart", " gemini-a , gemini-b,gemini-c ")
    monkeypatch.setattr(settings, "llm_model_fast", "")
    assert providers.models_for("smart") == ["gemini-a", "gemini-b", "gemini-c"]
    assert providers.model_for("smart") == "gemini-a"
    assert providers.models_for("fast") == providers.DEFAULT_MODELS["gemini"]["fast"].split(",")


def _fake_gemini(monkeypatch, behaviour):
    """A GeminiProvider whose client answers per model: behaviour[model] is an exception or a text."""
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model_smart", "m1,m2,m3")
    monkeypatch.setattr(settings, "llm_model_fast", "m1")
    providers.GeminiProvider._exhausted_until.clear()
    tried: list[str] = []

    class Resp:
        def __init__(self, text):
            self.text, self.usage_metadata = text, None

    class Models:
        def generate_content(self, model, contents, config):
            tried.append(model)
            b = behaviour[model]
            if isinstance(b, Exception):
                raise b
            return Resp(b)

    g = providers.GeminiProvider.__new__(providers.GeminiProvider)
    g._client = type("C", (), {"models": Models()})()
    monkeypatch.setattr(providers.GeminiProvider, "_config", lambda self, *a: None)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return g, tried


def test_quota_error_falls_through_to_next_model(monkeypatch):
    quota = RuntimeError("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel 'retryDelay': '120s'")
    g, tried = _fake_gemini(monkeypatch, {"m1": quota, "m2": "hello", "m3": "unused"})
    out = g.complete("s", "u", tier="smart", want_json=False, max_tokens=10)
    assert out.text == "hello" and out.model == "m2"
    assert tried == ["m1", "m2"]                      # no same-model retry on a quota error
    assert "m1" in providers.GeminiProvider.skipped()
    # the exhausted model is skipped at once on the next call
    tried.clear()
    g.complete("s", "u", tier="smart", want_json=False, max_tokens=10)
    assert tried == ["m2"]
    providers.GeminiProvider._exhausted_until.clear()


def test_all_models_exhausted_raises_provider_error(monkeypatch):
    q = RuntimeError("429 RESOURCE_EXHAUSTED")
    g, _ = _fake_gemini(monkeypatch, {"m1": q, "m2": q, "m3": q})
    with pytest.raises(ProviderError):
        g.complete("s", "u", tier="smart", want_json=False, max_tokens=10)
    providers.GeminiProvider._exhausted_until.clear()


def test_chain_provider_uses_secondary_on_failure():
    class Bad:
        name = "bad"

        def complete(self, *a, **k):
            raise ProviderError("down")

    chain = providers.ChainProvider(Bad(), FakeProvider(["ok"]))
    assert chain.complete("s", "u", tier="fast", want_json=False, max_tokens=5).text == "ok"


# ── record / replay ─────────────────────────────────────────────────────────
RUBRIC_IN = {"role": "Data Analyst", "lines": ["1: Python and SQL projects"],
             "skills": [{"skill_id": "uuid-python-1", "name": "Python", "evidence_line": "Python"}]}


def test_record_then_replay_with_no_provider(iso):
    iso(FakeProvider(['{"evidence": {"uuid-python-1": 4}, "recency_depth": 3, "clarity": 4}']), mode="record")
    live = gateway.generate("score_rubric", RUBRIC_IN, "en")
    assert live.source == "llm" and gateway.public_source(live.source) == "live"
    assert len(demo_cache.entries()) == 1

    # replay, no provider at all (no key, no network) and a re-seeded DB (new skill id)
    iso(None, mode="replay")
    reseeded = {**RUBRIC_IN, "skills": [{**RUBRIC_IN["skills"][0], "skill_id": "uuid-python-2"}]}
    res = gateway.generate("score_rubric", reseeded, "en")
    assert res.source == "demo" and gateway.public_source(res.source) == "cache"
    assert res.output["evidence"] == {"uuid-python-2": 4} and res.output["clarity"] == 4


def test_replay_miss_falls_back_and_is_labelled(iso):
    iso(None, mode="replay")
    res = gateway.generate("score_explain", {"total": 61.5, "summary_lines": {"en": ["x"], "as": ["x"]}}, "en")
    assert gateway.public_source(res.source) == "fallback"


def test_job_reasons_replay_remaps_job_ids(iso):
    jobs = [{"id": "a1", "title": "Analyst"}, {"id": "b2", "title": "Developer"}]
    iso(FakeProvider(['{"reasons": [{"id": "a1", "reason": "fits"}, {"id": "b2", "reason": "close"}]}']), mode="record")
    gateway.generate("job_reasons", {"student": {}, "jobs": jobs}, "en")
    iso(None, mode="replay")
    new_jobs = [{"id": "x9", "title": "Analyst"}, {"id": "y8", "title": "Developer"}]
    res = gateway.generate("job_reasons", {"student": {}, "jobs": new_jobs}, "en")
    assert res.output["reasons"] == [{"id": "x9", "reason": "fits"}, {"id": "y8", "reason": "close"}]


def test_counsellor_stream_record_and_replay_by_question(iso):
    answer = "মই আপোনাক SQL আৰু Excel শিকিবলৈ পৰামৰ্শ দিওঁ।"
    iso(FakeProvider([answer]), mode="record")
    ctx = {"question": "মই কি শিকিম?", "history": [], "profile": {"skills": ["Python"]}}
    events = list(gateway.stream("counsellor", ctx, "as"))
    assert events[-1]["source"] == "llm"
    iso(None, mode="replay")
    # same question, different chat history: the loose key still finds it
    events = list(gateway.stream("counsellor", {**ctx, "history": [{"sender": "user", "content": "hi"}]}, "as"))
    assert events[-1]["source"] == "demo" and events[-1]["text"] == answer
    assert sum(1 for e in events if e["type"] == "delta") > 1      # still streams word by word
    # language matters: the English UI does not get the Assamese answer
    events = list(gateway.stream("counsellor", ctx, "en"))
    assert events[-1]["source"] == "mock"


def test_fallbacks_are_never_recorded(iso):
    iso(None, mode="record")
    gateway.generate("score_explain", {"total": 10, "summary_lines": {"en": ["x"], "as": ["x"]}}, "en")
    assert demo_cache.entries() == []


def test_export_and_import_round_trip(iso, tmp_path):
    iso(FakeProvider(['{"evidence": {}, "recency_depth": 2, "clarity": 2}']), mode="record")
    gateway.generate("score_rubric", RUBRIC_IN, "en")
    f = tmp_path / "export.json"
    assert demo_cache.export(f) == 1
    for p in settings.demo_cache_dir.glob("*.json"):
        p.unlink()
    demo_cache.reload()
    assert demo_cache.entries() == []
    assert demo_cache.import_file(f) == 1
    iso(None, mode="replay")
    assert gateway.generate("score_rubric", RUBRIC_IN, "en").source == "demo"


def test_public_source_mapping():
    assert [gateway.public_source(s) for s in ("llm", "cache", "demo", "fallback", "mock", None)] == \
        ["live", "cache", "cache", "fallback", "fallback", "fallback"]


# ── two keys ─────────────────────────────────────────────────────────────────
def _two_keys(monkeypatch, guidance="key-for-guidance"):
    import app.llm.providers as p
    made = []

    class FakeClient:
        def __init__(self, api_key, http_options=None):
            self.key = api_key
            made.append(api_key)
    from google import genai
    monkeypatch.setattr(genai, "Client", FakeClient)
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "key-for-parsing")
    monkeypatch.setattr(settings, "llm_api_key_guidance", guidance)
    monkeypatch.setattr(settings, "openrouter_api_key", "")
    p.reset_provider()
    return p


def test_each_kind_of_task_uses_its_own_key(monkeypatch):
    p = _two_keys(monkeypatch)
    main = p.get_provider()
    for task in ("resume_extract", "profile_from_text"):
        assert p.for_task(main, task)._client.key == "key-for-parsing"
    for task in ("counsellor", "career_advice", "career_reasons", "job_reasons", "roadmap", "score_rubric", "skill_gap"):
        assert p.for_task(main, task)._client.key == "key-for-guidance"
    p.reset_provider()


def test_one_key_does_everything_when_there_is_no_second(monkeypatch):
    p = _two_keys(monkeypatch, guidance="")
    main = p.get_provider()
    assert p.for_task(main, "resume_extract") is main and p.for_task(main, "counsellor") is main
    assert main._client.key == "key-for-parsing"
    p.reset_provider()


def test_a_used_up_model_on_one_key_stays_usable_on_the_other(monkeypatch):
    p = _two_keys(monkeypatch)
    main = p.get_provider()
    parsing = p.for_task(main, "resume_extract")
    p.GeminiProvider._exhausted_until.clear()
    p.ParsingGemini._exhausted_until.clear()
    parsing._note_quota("m1", Exception("429 RESOURCE_EXHAUSTED"))
    assert not parsing._usable("m1") and main._usable("m1")
    p.ParsingGemini._exhausted_until.clear()
    p.reset_provider()


def test_health_never_shows_a_key(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    _two_keys(monkeypatch)
    body = TestClient(app).get("/api/v1/health").text
    assert "key-for-parsing" not in body and "key-for-guidance" not in body
    assert '"separate_parsing_key":true' in body.replace(" ", "")
    providers.reset_provider()
