"""LLM providers behind the gateway: OpenRouter (free models), Google Gemini and Anthropic Claude. Keys come only
from settings (env) and never reach the browser.

Swapping the model provider changes this module, not the app (spec 12).
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass

from ..core.config import settings
from . import budget

logger = logging.getLogger(__name__)

# Free OpenRouter models (checked against https://openrouter.ai/api/v1/models, Nov 2026). Override with
# OPENROUTER_MODELS / LLM_MODEL_FAST / LLM_MODEL_SMART; "openrouter/free" lets OpenRouter pick any free model.
OPENROUTER_FREE_DEFAULT = "google/gemma-4-31b-it:free,nvidia/nemotron-3.5-super-vl:free,openrouter/free"

DEFAULT_MODELS = {
    "openrouter": {"fast": OPENROUTER_FREE_DEFAULT, "smart": OPENROUTER_FREE_DEFAULT},
    "gemini": {"fast": "gemini-3.5-flash-lite,gemini-flash-lite-latest", "smart": "gemini-3.8-flash,gemini-3.7-flash,gemini-3.5-flash-lite"},
    "anthropic": {"fast": "claude-sonnet-5-5", "smart": "claude-sonnet-5-5"},
}

# The only Claude model this app may call. LLM_MODEL_FAST / LLM_MODEL_SMART cannot change it.
CLAUDE_MODEL = "claude-sonnet-5-5"


class ProviderError(RuntimeError):
    pass


@dataclass
class Completion:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


def models_for(tier: str) -> list[str]:
    """The ordered model chain for a tier: LLM_MODEL_FAST / LLM_MODEL_SMART accept "a,b,c"."""
    if settings.llm_provider == "anthropic":
        return [CLAUDE_MODEL]
    configured = settings.llm_model_fast if tier == "fast" else settings.llm_model_smart
    if not configured and settings.llm_provider == "openrouter":
        configured = settings.openrouter_models
    chain = [m.strip() for m in (configured or "").split(",") if m.strip()]
    if not chain:
        default = DEFAULT_MODELS.get(settings.llm_provider, {}).get(tier, "")
        chain = [m.strip() for m in default.split(",") if m.strip()]
    return chain


def model_for(tier: str) -> str:
    """The first (preferred) model of a tier. Cache keys and logs use it."""
    chain = models_for(tier)
    return chain[0] if chain else ""


# What the last call did, for GET /health and the officer status dot. Never holds prompts or user data.
STATUS: dict = {"last_model": None, "last_provider": None, "last_error": None, "quota_hints": {}}


def note_success(provider: str, model: str) -> None:
    STATUS.update(last_model=model, last_provider=provider, last_error=None)


def note_error(provider: str, model: str, exc: Exception | str) -> None:
    msg = str(exc)
    STATUS["last_error"] = f"{provider}/{model}: {msg[:160]}"
    if any(k in msg for k in ("429", "RESOURCE_EXHAUSTED", "quota", "PerDay", "PerMinute")):
        STATUS["quota_hints"][model] = "per_day" if "PerDay" in msg else "rate_limited"


# The tasks that read a resume. They use LLM_API_KEY when a second key is set for everything else.
PARSING_TASKS = ("resume_extract", "profile_from_text")


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str | None = None) -> None:
        from google import genai
        self._genai = genai
        # A stuck model must not hold a student's upload open: past this time the chain moves on to the next model.
        self._client = genai.Client(api_key=api_key or settings.llm_api_key, http_options={"timeout": settings.llm_timeout_seconds * 1000})

    def _config(self, system: str, want_json: bool, tier: str, model: str, max_tokens: int):
        """Gemini 2.5+/3.x think by default and thinking tokens count against max_output_tokens, which cut JSON
        answers off mid-object. So: a generous output cap, no thinking for fast extraction on 2.5, low on 3.x."""
        types = self._genai.types
        kw = {"system_instruction": system, "temperature": 0.2 if tier == "smart" else 0.0,
              "max_output_tokens": max(max_tokens, 8192)}
        if want_json:
            kw["response_mime_type"] = "application/json"
        if model.startswith("gemini-2.5"):
            kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0 if "flash" in model and tier == "fast" else 1024)
        elif model.startswith("gemini-3"):
            kw["thinking_config"] = types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW)
        return types.GenerateContentConfig(**kw)

    # model -> unix time until which it is skipped (its daily quota is used up)
    _exhausted_until: dict[str, float] = {}

    @staticmethod
    def _transient(exc: Exception) -> bool:
        s = str(exc)
        return any(code in s for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "500", "DEADLINE", "timed out"))

    @classmethod
    def _note_quota(cls, model: str, exc: Exception) -> bool:
        """Quota is per model, so a 429 moves straight on to the next model in the chain. A per-DAY quota error
        (free tier: about 20 requests/day/model) will not clear on retry: skip the model until Gemini's retryDelay
        passes; a per-minute 429 skips it for its retryDelay (default 60 s)."""
        import re
        import time
        s = str(exc)
        if any(k in s for k in ("404", "NOT_FOUND")):      # retired for this key: asking again never helps
            cls._exhausted_until[model] = time.time() + 86400
            note_error("gemini", model, exc)
            logger.warning("gemini %s is not available to this key; skipping it for a day", model)
            return True
        if any(k in s for k in ("504", "DEADLINE", "timed out")):   # one wait is enough: try the next model
            cls._exhausted_until[model] = time.time() + 300
            note_error("gemini", model, exc)
            logger.warning("gemini %s timed out; skipping it for 5 minutes", model)
            return True
        if not any(k in s for k in ("429", "RESOURCE_EXHAUSTED")):
            return False
        m = re.search(r"'retryDelay': '(\d+)s'", s)
        per_day = "PerDay" in s
        delay = int(m.group(1)) if m else (3600 if per_day else 60)
        cls._exhausted_until[model] = time.time() + delay
        note_error("gemini", model, exc)
        logger.warning("gemini %s over quota (%s); skipping it for %s s", model, "day" if per_day else "minute", delay)
        return True

    @classmethod
    def skipped(cls) -> dict[str, int]:
        import time
        now = time.time()
        return {m: int(t - now) for m, t in cls._exhausted_until.items() if t > now}

    @classmethod
    def _usable(cls, model: str) -> bool:
        import time
        return cls._exhausted_until.get(model, 0) <= time.time()

    @staticmethod
    def _models(tier: str) -> list[str]:
        """This tier's chain, then the other tier's: Gemini models return 503 "high demand" spikes and per-model
        quota errors, and another model usually answers. The gateway's deterministic fallback is the last resort."""
        chain = models_for(tier)
        for m in models_for("smart" if tier == "fast" else "fast"):
            if m not in chain:
                chain.append(m)
        return chain

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        import time
        last: Exception | None = None
        for model in self._models(tier):
            if not self._usable(model):
                continue
            cfg = self._config(system, want_json, tier, model, max_tokens)
            for attempt in range(2):
                try:
                    resp = self._client.models.generate_content(model=model, contents=user, config=cfg)
                    usage = getattr(resp, "usage_metadata", None)
                    note_success("gemini", model)
                    return Completion(
                        text=resp.text or "", model=model,
                        input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
                        output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
                    )
                except Exception as exc:  # noqa: BLE001
                    last = exc
                    note_error("gemini", model, exc)
                    if self._note_quota(model, exc) or not self._transient(exc):
                        break
                    logger.info("gemini %s busy (%s), attempt %d", model, type(exc).__name__, attempt + 1)
                    if attempt == 0:
                        time.sleep(1.5)
        raise ProviderError(f"gemini: {type(last).__name__ if last else 'quota'}: {str(last)[:200] if last else 'all models over daily quota'}")

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        last: Exception | None = None
        for model in self._models(tier):
            if not self._usable(model):
                continue
            cfg = self._config(system, False, tier, model, max_tokens)
            started = False
            try:
                for chunk in self._client.models.generate_content_stream(model=model, contents=user, config=cfg):
                    if chunk.text:
                        started = True
                        yield chunk.text
                note_success("gemini", model)
                return
            except Exception as exc:  # noqa: BLE001
                last = exc
                note_error("gemini", model, exc)
                self._note_quota(model, exc)
                if started or not self._transient(exc):
                    break   # never splice two models' answers together
                logger.info("gemini stream %s busy (%s), trying next model", model, type(exc).__name__)
        raise ProviderError(f"gemini stream: {type(last).__name__ if last else 'quota'}: {str(last)[:200] if last else 'all models over daily quota'}")


class AnthropicProvider:
    """Claude Sonnet 5.5 and nothing else, behind the spending cap in budget.py. No temperature (rejected by the model) and
    no server-side fallback (it would answer from another model). The SDK's own retries are off: each try here reserves
    its own cost, so a retry can never spend money the cap has not counted."""

    name = "anthropic"
    RETRY_SECONDS = 1.5

    def __init__(self) -> None:
        import anthropic
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=settings.llm_api_key, timeout=float(settings.llm_timeout_seconds), max_retries=0)

    @staticmethod
    def _extra(tier: str) -> dict:
        # between_tools is this model's lowest thinking setting: the tokens paid for go to the answer.
        return {"extra_body": {"thinking": {"type": "between_tools"},
                               "output_config": {"effort": "low" if tier == "fast" else "medium"}}}

    @staticmethod
    def _busy(exc: Exception) -> bool:
        return getattr(exc, "status_code", None) in (429, 500, 503, 529)

    @staticmethod
    def _reserve(system: str, user: str, max_tokens: int) -> float:
        amount = budget.worst_case_usd(system, user, max_tokens)
        if not budget.reserve(amount):
            note_error("anthropic", CLAUDE_MODEL, "spending cap reached, AI call not sent")
            raise ProviderError("anthropic: spending cap reached, AI call not sent")
        return amount

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        if want_json:
            system = system + "\n\nReturn only one JSON object. No prose, no markdown fences."
        last: Exception | None = None
        for attempt in range(2):
            reserved = self._reserve(system, user, max_tokens)
            try:
                # Streamed even here: the timeout then limits silence, not the length of a long Assamese answer.
                with self._client.messages.stream(
                    model=CLAUDE_MODEL, max_tokens=max_tokens, system=system,
                    messages=[{"role": "user", "content": user}], **self._extra(tier),
                ) as stream:
                    resp = stream.get_final_message()
            except self._anthropic.APIStatusError as exc:
                budget.settle(reserved, 0.0)     # the API answered with an error: nothing was generated
                last = exc
                note_error("anthropic", CLAUDE_MODEL, exc)
                if attempt == 0 and self._busy(exc):
                    time.sleep(self.RETRY_SECONDS)
                    continue
                break
            except Exception as exc:  # noqa: BLE001 - a connection dropped mid-answer arrives as a raw transport error
                last = exc                       # the real cost is unknown, so the worst case stays counted
                note_error("anthropic", CLAUDE_MODEL, exc)
                if attempt == 0 and not isinstance(exc, self._anthropic.APITimeoutError):
                    time.sleep(self.RETRY_SECONDS)
                    continue
                break
            budget.settle(reserved, budget.actual_usd(resp.usage))
            if resp.stop_reason == "refusal":
                raise ProviderError("anthropic refusal")
            note_success("anthropic", CLAUDE_MODEL)
            text = "".join(b.text for b in resp.content if b.type == "text")
            return Completion(text=text, model=CLAUDE_MODEL, input_tokens=resp.usage.input_tokens,
                              output_tokens=resp.usage.output_tokens)
        raise ProviderError(f"anthropic: {type(last).__name__}: {str(last)[:200]}")

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        for attempt in range(2):
            reserved = self._reserve(system, user, max_tokens)
            started = False
            try:
                with self._client.messages.stream(
                    model=CLAUDE_MODEL, max_tokens=max_tokens, system=system,
                    messages=[{"role": "user", "content": user}], **self._extra(tier),
                ) as stream:
                    for text in stream.text_stream:
                        started = True
                        yield text
                    final = stream.get_final_message()
            except self._anthropic.APIStatusError as exc:
                if not started:
                    budget.settle(reserved, 0.0)
                note_error("anthropic", CLAUDE_MODEL, exc)
                if attempt == 0 and not started and self._busy(exc):
                    time.sleep(self.RETRY_SECONDS)
                    continue
                raise ProviderError(f"anthropic stream: {type(exc).__name__}: {str(exc)[:200]}") from exc
            except Exception as exc:  # noqa: BLE001 - a connection dropped mid-answer arrives as a raw transport error
                note_error("anthropic", CLAUDE_MODEL, exc)    # the real cost is unknown, so the worst case stays counted
                if attempt == 0 and not started and not isinstance(exc, self._anthropic.APITimeoutError):
                    time.sleep(self.RETRY_SECONDS)
                    continue     # never splice two answers together: only retried before any text went out
                raise ProviderError(f"anthropic stream: {type(exc).__name__}: {str(exc)[:200]}") from exc
            budget.settle(reserved, budget.actual_usd(final.usage))
            if final.stop_reason == "refusal":
                raise ProviderError("anthropic refusal")
            note_success("anthropic", CLAUDE_MODEL)
            return


class OpenRouterProvider:
    """OpenRouter's OpenAI-compatible chat API (free models). Primary provider when LLM_PROVIDER=openrouter, else the
    last-resort fallback behind Gemini/Claude. The gateway applies the same Pydantic validation and Bengali-drift
    check to its answers.

    * Model chain per tier; on 429 / 5xx / empty answers the next model is tried (free models are rate limited).
    * JSON tasks ask for `response_format: json_object`; a model that rejects the parameter is retried without it.
    * Streaming uses OpenRouter's SSE stream; models are never spliced once text has started arriving.
    """

    name = "openrouter"

    def __init__(self, primary: bool = False) -> None:
        import httpx
        self.primary = primary
        self._http = httpx.Client(base_url=settings.openrouter_base_url, timeout=float(settings.llm_timeout_seconds),
                                  headers={"Authorization": f"Bearer {settings.openrouter_key}",
                                           "HTTP-Referer": "https://github.com/RUPESHTHAKUR101/CareerSetu",
                                           "X-Title": "Career Setu"})

    # model -> unix time until which it is skipped after a 429
    _cooldown: dict[str, float] = {}

    def models(self, tier: str = "smart") -> list[str]:
        if self.primary:
            chain = models_for(tier)
            for m in models_for("smart" if tier == "fast" else "fast"):
                if m not in chain:
                    chain.append(m)
            return chain
        return [m.strip() for m in (settings.openrouter_models or OPENROUTER_FREE_DEFAULT).split(",") if m.strip()]

    def _usable(self, model: str) -> bool:
        import time
        return self._cooldown.get(model, 0) <= time.time()

    @staticmethod
    def _body(model: str, system: str, user: str, tier: str, max_tokens: int, want_json: bool, stream: bool) -> dict:
        body = {"model": model, "max_tokens": max_tokens, "temperature": 0.2 if tier == "smart" else 0.0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        if stream:
            body["stream"] = True
        return body

    def _note_status(self, model: str, status: int, text: str) -> None:
        import time
        note_error("openrouter", model, f"{status}: {text[:160]}")
        if status == 429:
            self._cooldown[model] = time.time() + 60
            STATUS["quota_hints"][model] = "rate_limited"

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        import time
        if want_json:
            system = system + "\n\nReturn only one JSON object. No prose, no markdown fences."
        last = "no OpenRouter model configured"
        for model in self.models(tier):
            if not self._usable(model):
                last = f"{model} cooling down after a rate limit"
                continue
            json_mode = want_json
            for attempt in range(3):
                try:
                    r = self._http.post("/chat/completions", json=self._body(model, system, user, tier, max_tokens,
                                                                             json_mode, False))
                except Exception as exc:  # noqa: BLE001
                    last = f"{model}: {type(exc).__name__}: {exc}"
                    note_error("openrouter", model, last)
                    time.sleep(1.0 + attempt)
                    continue
                if r.status_code == 400 and json_mode and "response_format" in r.text:
                    json_mode = False          # this model does not support JSON mode: ask in the prompt only
                    continue
                if r.status_code in (502, 503, 504) and attempt < 2:
                    last = f"{model}: {r.status_code}"
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if r.status_code != 200:
                    last = f"{model}: {r.status_code}: {r.text[:200]}"
                    self._note_status(model, r.status_code, r.text)
                    break
                data = r.json()
                if data.get("error"):
                    last = f"{model}: {str(data['error'])[:200]}"
                    note_error("openrouter", model, last)
                    break
                choice = (data.get("choices") or [{}])[0]
                text = (choice.get("message") or {}).get("content") or ""
                if not text.strip():
                    last = f"{model}: empty answer"
                    break
                usage = data.get("usage") or {}
                used = data.get("model") or model
                note_success("openrouter", used)
                return Completion(text=text, model=f"openrouter:{used}",
                                  input_tokens=int(usage.get("prompt_tokens") or 0),
                                  output_tokens=int(usage.get("completion_tokens") or 0))
        raise ProviderError(f"openrouter: {last}")

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        import json as _json
        last = "no OpenRouter model configured"
        for model in self.models(tier):
            if not self._usable(model):
                continue
            started = False
            try:
                with self._http.stream("POST", "/chat/completions",
                                       json=self._body(model, system, user, tier, max_tokens, False, True)) as r:
                    if r.status_code != 200:
                        body = r.read().decode("utf-8", "replace")
                        last = f"{model}: {r.status_code}: {body[:200]}"
                        self._note_status(model, r.status_code, body)
                        continue
                    for line in r.iter_lines():
                        if not line.startswith("data: "):
                            continue
                        payload = line[6:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            ev = _json.loads(payload)
                        except ValueError:
                            continue
                        if ev.get("error"):
                            raise ProviderError(f"openrouter stream: {str(ev['error'])[:200]}")
                        piece = ((ev.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
                        if piece:
                            started = True
                            yield piece
                if started:
                    note_success("openrouter", model)
                    return
                last = f"{model}: empty answer"
            except ProviderError:
                if started:
                    raise
            except Exception as exc:  # noqa: BLE001
                last = f"{model}: {type(exc).__name__}: {exc}"
                note_error("openrouter", model, last)
                if started:
                    raise ProviderError(f"openrouter stream: {last}") from exc
        raise ProviderError(f"openrouter stream: {last}")


class ChainProvider:
    """Primary provider first, then OpenRouter. Never splices two providers' streamed answers together."""

    def __init__(self, primary, secondary) -> None:
        self.primary, self.secondary = primary, secondary
        self.name = primary.name if primary else secondary.name

    def complete(self, system: str, user: str, **kw) -> Completion:
        if self.primary:
            try:
                return self.primary.complete(system, user, **kw)
            except ProviderError as exc:
                if not self.secondary:
                    raise
                logger.warning("primary provider failed (%s); trying openrouter", str(exc)[:120])
        return self.secondary.complete(system, user, **kw)

    def stream(self, system: str, user: str, **kw) -> Iterator[str]:
        if self.primary:
            started = False
            try:
                for piece in self.primary.stream(system, user, **kw):
                    started = True
                    yield piece
                return
            except ProviderError:
                if started or not self.secondary:
                    raise
        yield from self.secondary.stream(system, user, **kw)


_PROVIDER = None


class ParsingGemini(GeminiProvider):
    """Gemini on the resume-reading key. Quota belongs to a key, so a model used up on one key stays usable on the other."""

    _exhausted_until: dict[str, float] = {}


_PARSING_PROVIDER = None


def for_task(provider, task: str):
    """The provider to use for this task: the resume-reading key for reading resumes, when two keys are set."""
    global _PARSING_PROVIDER
    if (task not in PARSING_TASKS or not settings.llm_api_key_guidance or settings.llm_provider != "gemini"
            or not isinstance(provider, GeminiProvider)):
        return provider
    if _PARSING_PROVIDER is None:
        _PARSING_PROVIDER = ParsingGemini(settings.llm_api_key)
    return _PARSING_PROVIDER


def get_provider():
    """The configured provider, or None (mock / no key): the gateway then uses deterministic fallbacks."""
    global _PROVIDER
    if not settings.llm_enabled and not settings.openrouter_enabled:
        return None
    if _PROVIDER is None:
        primary = None
        if settings.llm_enabled:
            primary = {"gemini": lambda: GeminiProvider(settings.llm_api_key_guidance or None), "anthropic": AnthropicProvider,
                       "openrouter": lambda: OpenRouterProvider(primary=True)}[settings.llm_provider]()
        secondary = OpenRouterProvider() if settings.openrouter_enabled else None
        _PROVIDER = primary if (primary and not secondary) else ChainProvider(primary, secondary)
    return _PROVIDER


def reset_provider() -> None:
    global _PROVIDER, _PARSING_PROVIDER
    _PROVIDER = None
    _PARSING_PROVIDER = None
