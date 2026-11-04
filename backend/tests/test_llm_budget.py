"""Claude runs Sonnet only, and the spending cap cannot be passed. No network: the SDK client is a fake."""
from __future__ import annotations

import json
import threading
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app.core.config import settings
from app.llm import budget, providers


def _usage(i=1000, o=500):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_read_input_tokens=0, cache_creation_input_tokens=0)


def _message(text="hello", usage=None, stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=usage or _usage(), stop_reason=stop)


class FakeStream:
    def __init__(self, final, cut=None):
        self.final = final
        self.cut = cut
        self.text_stream = self._pieces()

    def _pieces(self):
        yield "hel"
        if self.cut:
            raise self.cut
        yield "lo"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        if self.cut:
            raise self.cut
        return self.final


class FakeMessages:
    def __init__(self):
        self.calls, self.errors, self.cuts = [], [], []

    def stream(self, **kw):
        self.calls.append(kw)
        if self.errors:
            raise self.errors.pop(0)
        return FakeStream(_message(), self.cuts.pop(0) if self.cuts else None)


@pytest.fixture
def claude(monkeypatch, tmp_path):
    messages = FakeMessages()
    made = {}

    def client(**kw):
        made.update(kw)
        return SimpleNamespace(messages=messages)

    monkeypatch.setattr(anthropic, "Anthropic", client)
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_budget_usd", 9.50)
    monkeypatch.setattr(settings, "var_dir", tmp_path)
    monkeypatch.setattr(providers.AnthropicProvider, "RETRY_SECONDS", 0)
    providers.reset_provider()
    yield SimpleNamespace(messages=messages, made=made, provider=providers.AnthropicProvider())
    providers.reset_provider()


def _spent():
    return budget.status()["spent_usd"]


def _ask(provider, max_tokens=100):
    return provider.complete("sys", "user", tier="smart", want_json=False, max_tokens=max_tokens)


def _status_error(code):
    response = httpx.Response(code, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
    return anthropic.APIStatusError("error", response=response, body=None)


@pytest.mark.parametrize("fast,smart", [("", ""), ("claude-opus-5-5", "claude-fable-5-1"), ("gemini-3.8-flash,claude-haiku-5-5", "x")])
def test_only_sonnet_whatever_the_settings_say(claude, monkeypatch, fast, smart):
    monkeypatch.setattr(settings, "llm_model_fast", fast)
    monkeypatch.setattr(settings, "llm_model_smart", smart)
    assert providers.models_for("fast") == providers.models_for("smart") == ["claude-sonnet-5-5"]
    assert _ask(claude.provider).model == "claude-sonnet-5-5"
    list(claude.provider.stream("sys", "user", tier="fast", max_tokens=100))
    assert {c["model"] for c in claude.messages.calls} == {"claude-sonnet-5-5"}


def test_no_other_provider_can_answer_behind_claude(claude, monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "other-key")
    assert settings.openrouter_enabled is False
    assert isinstance(providers.get_provider(), providers.AnthropicProvider)


def test_requests_have_no_fallback_or_temperature_and_sdk_retries_are_off(claude):
    _ask(claude.provider)
    call = claude.messages.calls[0]
    assert "temperature" not in call and "fallbacks" not in call["extra_body"]
    assert call["extra_body"]["thinking"] == {"type": "between_tools"}
    assert claude.made["max_retries"] == 0


def test_real_usage_is_what_gets_counted(claude):
    _ask(claude.provider)
    assert _spent() == pytest.approx((1000 * 2 + 500 * 10) / 1_000_000)   # $2 and $10 per million
    list(claude.provider.stream("sys", "user", tier="fast", max_tokens=100))
    assert _spent() == pytest.approx(2 * (1000 * 2 + 500 * 10) / 1_000_000)
    assert budget.status()["calls"] == 2


def test_cache_tokens_are_priced():
    usage = SimpleNamespace(input_tokens=0, output_tokens=0, cache_read_input_tokens=1_000_000, cache_creation_input_tokens=1_000_000)
    assert budget.actual_usd(usage) == pytest.approx(0.20 + 2.50)


def test_spend_survives_a_restart(claude):
    _ask(claude.provider)
    before = _spent()
    providers.reset_provider()
    assert budget.status()["spent_usd"] == before and json.loads(budget._path().read_text())["spent_usd"] > 0


def test_cap_refuses_the_call_before_it_is_sent(claude):
    budget._write({"spent_usd": 9.4999, "calls": 1})
    with pytest.raises(providers.ProviderError, match="spending cap"):
        _ask(claude.provider)
    with pytest.raises(providers.ProviderError, match="spending cap"):
        list(claude.provider.stream("sys", "user", tier="fast", max_tokens=100))
    assert claude.messages.calls == [] and _spent() == 9.4999


def test_a_call_that_only_might_pass_the_cap_is_refused(claude):
    limit = budget.worst_case_usd("sys", "user", 2048)
    budget._write({"spent_usd": 9.50 - limit / 2, "calls": 1})
    with pytest.raises(providers.ProviderError):
        _ask(claude.provider, max_tokens=2048)
    assert claude.messages.calls == []


@pytest.mark.parametrize("configured,cap", [(500.0, 9.50), (10.0, 9.50), (3.0, 3.0), (-1.0, 0.0)])
def test_the_cap_cannot_be_raised_past_the_ceiling(claude, monkeypatch, configured, cap):
    monkeypatch.setattr(settings, "llm_budget_usd", configured)
    assert budget.cap_usd() == cap


def test_a_broken_ledger_refuses_rather_than_spends(claude):
    budget._path().write_text("not json", encoding="utf-8")
    with pytest.raises(providers.ProviderError, match="spending cap"):
        _ask(claude.provider)
    assert claude.messages.calls == [] and budget.status()["ledger_ok"] is False


def test_threads_together_cannot_pass_the_cap(claude):
    cost = budget.worst_case_usd("s", "u", 1000)
    budget._write({"spent_usd": budget.cap_usd() - cost * 5.5, "calls": 0})
    wins = []

    def go():
        if budget.reserve(cost):
            wins.append(1)

    threads = [threading.Thread(target=go) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(wins) == 5 and budget.status()["spent_usd"] <= budget.cap_usd()


def test_an_api_error_costs_nothing_and_busy_is_tried_once_more(claude):
    claude.messages.errors = [_status_error(529)]
    assert _ask(claude.provider).text == "hello"
    assert len(claude.messages.calls) == 2
    assert _spent() == pytest.approx((1000 * 2 + 500 * 10) / 1_000_000)


def test_a_bad_key_is_not_retried_and_costs_nothing(claude):
    claude.messages.errors = [_status_error(401)]
    with pytest.raises(providers.ProviderError):
        _ask(claude.provider)
    assert len(claude.messages.calls) == 1 and _spent() == 0


def _dropped():
    return anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))


def test_a_dropped_connection_is_tried_once_more_and_stays_counted(claude):
    claude.messages.errors = [_dropped()]
    assert _ask(claude.provider).text == "hello"
    assert len(claude.messages.calls) == 2
    assert _spent() == pytest.approx(budget.worst_case_usd("sys", "user", 100) + (1000 * 2 + 500 * 10) / 1_000_000, abs=1e-4)


def test_two_dropped_connections_give_up_with_both_counted(claude):
    claude.messages.errors = [_dropped(), _dropped()]
    with pytest.raises(providers.ProviderError):
        _ask(claude.provider)
    assert len(claude.messages.calls) == 2
    assert _spent() == pytest.approx(2 * budget.worst_case_usd("sys", "user", 100), abs=1e-4)


def test_a_timeout_is_not_retried(claude):
    claude.messages.errors = [anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.anthropic.com"))]
    with pytest.raises(providers.ProviderError):
        _ask(claude.provider)
    assert len(claude.messages.calls) == 1


def test_a_retry_stops_at_the_cap_too(claude):
    budget._write({"spent_usd": budget.cap_usd() - budget.worst_case_usd("sys", "user", 100) * 1.5, "calls": 0})
    claude.messages.errors = [_dropped()]
    with pytest.raises(providers.ProviderError, match="spending cap"):
        _ask(claude.provider)
    assert len(claude.messages.calls) == 1 and _spent() <= budget.cap_usd()


def test_a_connection_cut_mid_answer_is_a_clean_error_and_never_spliced(claude):
    claude.messages.cuts = [httpx.RemoteProtocolError("peer closed connection")]
    gen = claude.provider.stream("sys", "user", tier="fast", max_tokens=100)
    assert next(gen) == "hel"
    with pytest.raises(providers.ProviderError):
        next(gen)
    assert len(claude.messages.calls) == 1
    assert _spent() == pytest.approx(budget.worst_case_usd("sys", "user", 100), abs=1e-4)


def test_a_cut_before_any_text_of_a_stream_is_tried_once_more(claude):
    claude.messages.errors = [_dropped()]
    assert "".join(claude.provider.stream("sys", "user", tier="fast", max_tokens=100)) == "hello"
    assert len(claude.messages.calls) == 2


def test_a_stream_stopped_early_stays_counted_at_the_worst_case(claude):
    gen = claude.provider.stream("sys", "user", tier="fast", max_tokens=100)
    next(gen)
    gen.close()
    assert _spent() == pytest.approx(budget.worst_case_usd("sys", "user", 100), abs=1e-4)
