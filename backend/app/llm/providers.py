"""LLM providers behind the gateway: Google Gemini and Anthropic Claude. Keys come only from settings (env).

Swapping the model provider changes this module, not the app (spec 12).
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass

from ..core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_MODELS = {
    "gemini": {"fast": "gemini-2.5-flash", "smart": "gemini-3.6-flash"},
    "anthropic": {"fast": "claude-haiku-5-5", "smart": "claude-opus-5-5"},
}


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
    configured = settings.llm_model_fast if tier == "fast" else settings.llm_model_smart
    chain = [m.strip() for m in (configured or "").split(",") if m.strip()]
    if not chain:
        default = DEFAULT_MODELS.get(settings.llm_provider, {}).get(tier, "")
        chain = [default] if default else []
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


class GeminiProvider:
    name = "gemini"

    def __init__(self) -> None:
        from google import genai
        self._genai = genai
        self._client = genai.Client(api_key=settings.llm_api_key)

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
    """Claude via the official SDK. No temperature (rejected by current models); depth via output_config.effort."""

    name = "anthropic"

    def __init__(self) -> None:
        import anthropic
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=settings.llm_api_key, timeout=float(settings.llm_timeout_seconds))

    @staticmethod
    def _extra(model: str, tier: str) -> dict:
        body: dict = {"output_config": {"effort": "low" if tier == "fast" else "medium"}}
        headers: dict = {}
        if model.startswith("claude-opus-5") or model.startswith("claude-fable-5"):
            # Server-side refusal fallback (routes a declined request to another model inside the same call).
            body["fallbacks"] = "default"
            headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
        return {"extra_body": body, "extra_headers": headers}

    @staticmethod
    def _busy(exc: Exception) -> bool:
        code = getattr(exc, "status_code", None)
        return code in (429, 500, 503, 529) or exc.__class__.__name__ == "APIConnectionError"

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        if want_json:
            system = system + "\n\nReturn only one JSON object. No prose, no markdown fences."
        last: Exception | None = None
        for model in models_for(tier):
            try:
                resp = self._client.messages.create(
                    model=model, max_tokens=max_tokens, system=system,
                    messages=[{"role": "user", "content": user}], **self._extra(model, tier),
                )
            except (self._anthropic.APIStatusError, self._anthropic.APIConnectionError) as exc:
                last = exc
                note_error("anthropic", model, exc)
                if self._busy(exc):
                    continue
                break
            if resp.stop_reason == "refusal":
                raise ProviderError("anthropic refusal")
            note_success("anthropic", model)
            text = "".join(b.text for b in resp.content if b.type == "text")
            return Completion(text=text, model=model, input_tokens=resp.usage.input_tokens,
                              output_tokens=resp.usage.output_tokens)
        raise ProviderError(f"anthropic: {type(last).__name__ if last else 'no model'}: {str(last)[:200] if last else ''}")

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        last: Exception | None = None
        for model in models_for(tier):
            started = False
            try:
                with self._client.messages.stream(
                    model=model, max_tokens=max_tokens, system=system,
                    messages=[{"role": "user", "content": user}], **self._extra(model, tier),
                ) as stream:
                    for text in stream.text_stream:
                        started = True
                        yield text
                    final = stream.get_final_message()
                    if final.stop_reason == "refusal":
                        raise ProviderError("anthropic refusal")
                note_success("anthropic", model)
                return
            except (self._anthropic.APIStatusError, self._anthropic.APIConnectionError) as exc:
                last = exc
                note_error("anthropic", model, exc)
                if started or not self._busy(exc):
                    break
        raise ProviderError(f"anthropic stream: {type(last).__name__ if last else 'no model'}: {str(last)[:200] if last else ''}")


class OpenRouterProvider:
    """Last-resort fallback through OpenRouter's OpenAI-compatible API (free models), only when OPENROUTER_API_KEY
    is set. The gateway applies the same Pydantic validation and Bengali-drift check to its answers."""

    name = "openrouter"
    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self) -> None:
        import httpx
        self._http = httpx.Client(timeout=float(settings.llm_timeout_seconds), headers={
            "Authorization": f"Bearer {settings.openrouter_api_key}", "X-Title": "Career Setu"})

    @staticmethod
    def models() -> list[str]:
        return [m.strip() for m in (settings.openrouter_models or "").split(",") if m.strip()]

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        if want_json:
            system = system + "\n\nReturn only one JSON object. No prose, no markdown fences."
        last: str = "no OPENROUTER_MODELS configured"
        for model in self.models():
            body = {"model": model, "max_tokens": max_tokens, "temperature": 0.2 if tier == "smart" else 0.0,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            try:
                r = self._http.post(self.URL, json=body)
            except Exception as exc:  # noqa: BLE001
                last = f"{type(exc).__name__}: {exc}"
                note_error("openrouter", model, last)
                continue
            if r.status_code != 200:
                last = f"{r.status_code}: {r.text[:200]}"
                note_error("openrouter", model, last)
                continue
            data = r.json()
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            if not text.strip():
                last = "empty answer"
                continue
            usage = data.get("usage") or {}
            note_success("openrouter", model)
            return Completion(text=text, model=f"openrouter:{model}", input_tokens=int(usage.get("prompt_tokens") or 0),
                              output_tokens=int(usage.get("completion_tokens") or 0))
        raise ProviderError(f"openrouter: {last}")

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        # Last resort only: one complete answer, yielded as a single piece.
        yield self.complete(system, user, tier=tier, want_json=False, max_tokens=max_tokens).text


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


def get_provider():
    """The configured provider, or None (mock / no key): the gateway then uses deterministic fallbacks."""
    global _PROVIDER
    if not settings.llm_enabled and not settings.openrouter_enabled:
        return None
    if _PROVIDER is None:
        primary = None
        if settings.llm_enabled:
            primary = GeminiProvider() if settings.llm_provider == "gemini" else AnthropicProvider()
        secondary = OpenRouterProvider() if settings.openrouter_enabled else None
        _PROVIDER = primary if (primary and not secondary) else ChainProvider(primary, secondary)
    return _PROVIDER


def reset_provider() -> None:
    global _PROVIDER
    _PROVIDER = None
