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
    "gemini": {"fast": "gemini-2.5-flash", "smart": "gemini-2.5-pro"},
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

    def _config(self, system: str, want_json: bool, tier: str):
        types = self._genai.types
        kw = {"system_instruction": system, "temperature": 0.2 if tier == "smart" else 0.0}
        if want_json:
            kw["response_mime_type"] = "application/json"
        return types.GenerateContentConfig(**kw)

    def complete(self, system: str, user: str, *, tier: str, want_json: bool, max_tokens: int) -> Completion:
        model = model_for(tier)
        cfg = self._config(system, want_json, tier)
        cfg.max_output_tokens = max_tokens
        try:
            resp = self._client.models.generate_content(model=model, contents=user, config=cfg)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"gemini: {type(exc).__name__}: {exc}") from exc
        usage = getattr(resp, "usage_metadata", None)
        return Completion(
            text=resp.text or "", model=model,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
        )

    def stream(self, system: str, user: str, *, tier: str, max_tokens: int) -> Iterator[str]:
        model = model_for(tier)
        cfg = self._config(system, False, tier)
        cfg.max_output_tokens = max_tokens
        try:
            for chunk in self._client.models.generate_content_stream(model=model, contents=user, config=cfg):
                if chunk.text:
                    yield chunk.text
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"gemini stream: {type(exc).__name__}: {exc}") from exc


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
