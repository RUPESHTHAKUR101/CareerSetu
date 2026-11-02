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


def model_for(tier: str) -> str:
    configured = settings.llm_model_fast if tier == "fast" else settings.llm_model_smart
    return configured or DEFAULT_MODELS.get(settings.llm_provider, {}).get(tier, "")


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
        """A per-DAY quota error (free tier: 20 requests/day/model) will not clear on retry: skip the model until
        Gemini's retryDelay passes, so users get the fallback at once instead of after several slow retries."""
        import re
        import time
        s = str(exc)
        if "PerDay" not in s:
            return False
        m = re.search(r"'retryDelay': '(\d+)s'", s)
        cls._exhausted_until[model] = time.time() + (int(m.group(1)) if m else 3600)
        logger.warning("gemini %s daily quota exhausted; skipping it for %s s", model, m.group(1) if m else 3600)
        return True

    @classmethod
    def _usable(cls, model: str) -> bool:
        import time
        return cls._exhausted_until.get(model, 0) <= time.time()

    @staticmethod
    def _models(tier: str) -> list[str]:
        """This tier's model, then the other tier's: Gemini models return 503 "high demand" spikes, and a second
        model usually answers. The gateway's deterministic fallback is the last resort."""
        first = model_for(tier)
        other = model_for("smart" if tier == "fast" else "fast")
        return [first] + ([other] if other and other != first else [])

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
                    return Completion(
                        text=resp.text or "", model=model,
                        input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
                        output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
                    )
                except Exception as exc:  # noqa: BLE001
                    last = exc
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
                return
            except Exception as exc:  # noqa: BLE001
                last = exc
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

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        model = model_for(tier)
        if want_json:
            system = system + "\n\nReturn only one JSON object. No prose, no markdown fences."
        try:
            resp = self._client.messages.create(
                model=model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}], **self._extra(model, tier),
            )
        except self._anthropic.APIStatusError as exc:
            raise ProviderError(f"anthropic {exc.status_code}: {exc.message}") from exc
        except self._anthropic.APIConnectionError as exc:
            raise ProviderError(f"anthropic connection: {exc}") from exc
        if resp.stop_reason == "refusal":
            raise ProviderError("anthropic refusal")
        text = "".join(b.text for b in resp.content if b.type == "text")
        return Completion(text=text, model=model, input_tokens=resp.usage.input_tokens,
                          output_tokens=resp.usage.output_tokens)

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        model = model_for(tier)
        try:
            with self._client.messages.stream(
                model=model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}], **self._extra(model, tier),
            ) as stream:
                for text in stream.text_stream:
                    yield text
                final = stream.get_final_message()
                if final.stop_reason == "refusal":
                    raise ProviderError("anthropic refusal")
        except self._anthropic.APIStatusError as exc:
            raise ProviderError(f"anthropic {exc.status_code}: {exc.message}") from exc
        except self._anthropic.APIConnectionError as exc:
            raise ProviderError(f"anthropic connection: {exc}") from exc


_PROVIDER = None


def get_provider():
    """The configured provider, or None (mock / no key): the gateway then uses deterministic fallbacks."""
    global _PROVIDER
    if not settings.llm_enabled:
        return None
    if _PROVIDER is None:
        _PROVIDER = GeminiProvider() if settings.llm_provider == "gemini" else AnthropicProvider()
    return _PROVIDER
