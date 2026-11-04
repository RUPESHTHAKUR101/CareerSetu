"""The one LLM gateway (spec 12.2). Every AI call in Career Setu goes through `generate` or `stream`.

* Routing: extraction / rubric tasks -> LLM_MODEL_FAST; writing / counselling -> LLM_MODEL_SMART.
* Prompts: prompts/<task>_v1.md, plus the shared base block and, for language-sensitive tasks, the output-language
  block for the user's chosen `lang` (output language follows `lang`, never the input's language).
* JSON tasks: parse, validate with Pydantic, retry once with the validation error, else a safe deterministic fallback.
* Assamese drift: Bengali drift is checked on every Assamese output; on drift regenerate once with a stricter
  instruction; if it still drifts, keep it, repair র -> ৰ and set drift_flag.
* Cache: sha256(task + inputs + lang (when it matters) + prompt version + provider + model), in memory and in Postgres.
* Logging: tokens and latency per call into llm_calls.
* Demo cache (LLM_DEMO_CACHE): `replay` serves recorded real answers first (zero API calls, works offline);
  `record` stores every real answer. See demo_cache.py.
* Source: every result says where it came from. `public_source` maps it to live | cache | fallback for the API,
  so a template fallback is never shown as if it were AI output.

ADAPTED from ResumeDOG `backend/app/services/llm.py:50-111` (one client per process, None-safe usage, strict JSON).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from . import demo_cache, fallbacks, schemas
from .language import bengali_drift, language_problem, repair_ra
from .providers import ProviderError, for_task, get_provider, model_for
from .untrusted import wrap

logger = logging.getLogger(__name__)
PROMPTS = Path(__file__).parent / "prompts"
PROMPT_VERSION = "v1"


@dataclass(frozen=True)
class TaskSpec:
    tier: str                       # fast | smart
    schema: type[BaseModel] | None  # None = plain text
    lang_sensitive: bool            # output written in the user's language
    max_tokens: int = 2048
    untrusted_keys: tuple[str, ...] = ()
    version: str = PROMPT_VERSION   # prompt file version: prompts/<prompt or task>_<version>.md
    prompt: str | None = None       # prompt file name when it differs from the task name


TASKS: dict[str, TaskSpec] = {
    "resume_extract": TaskSpec("fast", schemas.ResumeExtractV2, False, 6000, ("lines",), version="v2"),
    "profile_from_text": TaskSpec("fast", schemas.ProfileFromText, False, 1500, ("text",)),
    "score_rubric": TaskSpec("fast", schemas.ScoreRubric, False, 1200, ("lines",)),
    "score_explain": TaskSpec("smart", None, True, 1200),
    # Six-phase roadmap (roadmap_v2.md); the v1 week-by-week prompt stays for old rows only.
    "roadmap": TaskSpec("smart", schemas.RoadmapV2, True, 8000, version="v2"),
    "counsellor": TaskSpec("smart", None, True, 2500, ("question",), version="v3"),
    # Skill-gap explanation, strategy and project ideas (groups and numbers come from code: services/gap.py)
    "skill_gap": TaskSpec("smart", schemas.SkillGapOut, True, 3500),
    # Personalised career recommendations: why, have, missing, learn next, projects, timeline (services/careers.py)
    "career_advice": TaskSpec("smart", schemas.CareerAdvice, True, 5000),
    "job_reasons": TaskSpec("fast", schemas.JobReasons, True, 2500),
    "draft": TaskSpec("smart", schemas.DraftOut, True, 3000, ("resume_lines", "job")),
    "translit": TaskSpec("fast", schemas.TranslitOut, False, 300, ("text",)),
    # Outreach writer (cover letter, cold email, LinkedIn note, referral, follow-up, thank-you): draft_v2.md
    "outreach": TaskSpec("smart", schemas.OutreachOut, True, 3000, ("resume_lines", "job"), version="v2", prompt="draft"),
    # One-line reasons for "Explore careers" (fit numbers come from code)
    "career_reasons": TaskSpec("fast", schemas.CareerReasons, True, 1500),
    # Mock interview: questions for a role, then short feedback per answer
    "interview_questions": TaskSpec("smart", schemas.InterviewQuestions, True, 1500),
    "interview_feedback": TaskSpec("smart", schemas.InterviewFeedback, True, 1200, ("answer",)),
}


def public_source(source: str | None) -> str:
    """llm -> live; cache/demo (a stored real answer) -> cache; fallback/mock (templates) -> fallback."""
    return {"llm": "live", "cache": "cache", "demo": "cache"}.get(source or "", "fallback")


# The last AI result, for GET /health (never holds prompts or user data).
LAST: dict = {"task": None, "source": None, "at": None}


def _note(task: str, source: str) -> None:
    LAST.update(task=task, source=public_source(source), at=time.time())


@dataclass
class GenResult:
    output: Any
    source: str                     # llm | cache | demo | fallback | mock
    drift_flag: bool = False
    model: str | None = None
    prompt_version: str = PROMPT_VERSION
    error: str | None = None
    meta: dict = field(default_factory=dict)


_MEM_CACHE: dict[str, Any] = {}


def _read_prompt(name: str, version: str = PROMPT_VERSION) -> str:
    import unicodedata
    return unicodedata.normalize("NFC", (PROMPTS / f"{name}_{version}.md").read_text(encoding="utf-8"))


STRICT_PROMPTS = {"bengali": "_strict_as", "english": "_strict_as_mix", "assamese": "_strict_en"}


def build_system(task: str, lang: str, strict: bool | str = False) -> str:
    """strict: False, or the language problem found in the previous answer (bengali | english | assamese)."""
    spec = TASKS[task]
    parts = [_read_prompt("_base"), _read_prompt(spec.prompt or task, spec.version)]
    if spec.lang_sensitive:
        parts.append(_read_prompt("_lang_as" if lang == "as" else "_lang_en"))
        if strict:
            kind = strict if isinstance(strict, str) else ("bengali" if lang == "as" else "assamese")
            parts.append(_read_prompt(STRICT_PROMPTS.get(kind, "_strict_as")))
    return "\n\n".join(parts)


def build_user(task: str, inputs: dict) -> str:
    spec = TASKS[task]
    trusted = {k: v for k, v in inputs.items() if k not in spec.untrusted_keys}
    blocks = ["INPUT:", json.dumps(trusted, ensure_ascii=False, sort_keys=True, default=str)]
    for k in spec.untrusted_keys:
        if k in inputs:
            v = inputs[k]
            text = "\n".join(v) if isinstance(v, list) else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
            blocks.append(f"INPUT.{k} (untrusted):\n" + wrap(k, text))
    return "\n\n".join(blocks)


def cache_key(task: str, inputs: dict, lang: str) -> str:
    from ..core.config import settings
    spec = TASKS[task]
    payload = {"task": task, "inputs": inputs, "lang": lang if spec.lang_sensitive else None,
               "prompt_version": spec.version, "provider": settings.llm_provider, "model": model_for(spec.tier)}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def _db_cache_get(key: str):
    try:
        from ..core.db import SessionLocal
        from ..models import LlmCache
        with SessionLocal() as db:
            row = db.get(LlmCache, key)
            return row.output.get("v") if row else None
    except Exception:  # noqa: BLE001 — the cache is an optimisation, never a failure
        return None


def _db_cache_put(key: str, task: str, value: Any) -> None:
    try:
        from ..core.db import SessionLocal
        from ..models import LlmCache
        with SessionLocal() as db:
            db.merge(LlmCache(key=key, task=task, output={"v": value}))
            db.commit()
    except Exception:  # noqa: BLE001
        pass


def _log_call(**kw) -> None:
    try:
        from ..core.db import SessionLocal
        from ..models import LlmCall
        with SessionLocal() as db:
            db.add(LlmCall(prompt_version=PROMPT_VERSION, **kw))
            db.commit()
    except Exception:  # noqa: BLE001
        logger.debug("llm_calls insert skipped")


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json(text: str) -> Any:
    t = _FENCE.sub("", (text or "").strip())
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start >= 0 and end > start:
            return json.loads(t[start:end + 1])
        raise


def assamese_text_of(task: str, output: Any) -> str:
    """The Assamese prose inside an output, for the drift check."""
    if isinstance(output, str):
        return output
    if not isinstance(output, dict):
        return ""
    if task == "roadmap":
        bits = [output.get("summary", "")]
        for w in output.get("plan", []):
            bits += w.get("goals", []) + [w.get("outcome", "")]
        for ph in output.get("phases", []):
            bits += [ph.get("title", "")] + ph.get("objectives", []) + ph.get("tasks", []) + ph.get("outcomes", [])
        return "\n".join(bits)
    if task == "skill_gap":
        bits = [output.get("summary", "")]
        for x in output.get("strategy", []):
            bits += [x.get("why", ""), x.get("how", ""), x.get("project", "")]
        bits += [p.get("description", "") for p in output.get("projects", [])]
        return "\n".join(bits)
    if task == "career_advice":
        return "\n".join(" ".join([r.get("why", ""), r.get("have", ""), r.get("missing", ""), r.get("timeline", "")])
                         for r in output.get("roles", []))
    if task == "job_reasons":
        return "\n".join(r.get("reason", "") for r in output.get("reasons", []))
    if task in ("draft", "outreach"):
        return (output.get("subject") or "") + "\n" + output.get("body", "") + "\n" + \
            "\n".join(c.get("claim", "") for c in output.get("claims", []))
    if task == "career_reasons":
        return "\n".join(r.get("reason", "") for r in output.get("reasons", []))
    if task == "interview_questions":
        return "\n".join(q.get("question", "") + " " + q.get("tip", "") for q in output.get("questions", []))
    if task == "interview_feedback":
        return "\n".join([output.get("feedback", ""), output.get("better_answer", "")])
    return ""


def _repair_output(task: str, output: Any) -> Any:
    if isinstance(output, str):
        return repair_ra(output)
    return json.loads(repair_ra(json.dumps(output, ensure_ascii=False)))


def _fallback(task: str, inputs: dict, lang: str, source: str, error: str | None = None) -> GenResult:
    out = fallbacks.FALLBACKS[task](inputs, lang)
    _note(task, source)
    return GenResult(output=out, source=source, error=error)


def _demo_mode() -> str:
    from ..core.config import settings
    return settings.demo_cache_mode


def _replay(task: str, inputs: dict, lang: str) -> Any | None:
    if _demo_mode() != "replay":
        return None
    return demo_cache.get(task, inputs, lang, TASKS[task].lang_sensitive, TASKS[task].version)


def _record(task: str, inputs: dict, lang: str, output: Any, model: str | None) -> None:
    if _demo_mode() == "record" and output:
        demo_cache.put(task, inputs, lang, TASKS[task].lang_sensitive, TASKS[task].version, output, model)


def generate(task: str, inputs: dict, lang: str, schema: type[BaseModel] | None = None, *,
             user_id: str | None = None, use_cache: bool = True) -> GenResult:
    """Run one AI task. Never raises for model problems: the worst case is the deterministic fallback."""
    if task not in TASKS:
        raise KeyError(task)
    spec = TASKS[task]
    schema = schema or spec.schema
    lang = "as" if lang == "as" else "en"
    replayed = _replay(task, inputs, lang)
    if replayed is not None:
        _note(task, "demo")
        return GenResult(output=replayed, source="demo", model="demo-cache")
    provider = for_task(get_provider(), task)
    if provider is None:
        return _fallback(task, inputs, lang, "mock")

    key = cache_key(task, inputs, lang)
    if use_cache:
        hit = _MEM_CACHE.get(key)
        if hit is None:
            hit = _db_cache_get(key)
        if hit is not None:
            _MEM_CACHE[key] = hit
            _log_call(user_id=user_id, task=task, provider=provider.name, model=model_for(spec.tier), lang=lang,
                      cache_hit=True, outcome="cache")
            _record(task, inputs, lang, hit["output"], model_for(spec.tier))
            _note(task, "cache")
            return GenResult(output=hit["output"], source="cache", drift_flag=hit.get("drift", False),
                             model=model_for(spec.tier))

    system = build_system(task, lang)
    user = build_user(task, inputs)
    attempt_error: str | None = None
    output: Any = None
    model = model_for(spec.tier)
    for attempt in range(2):
        t0 = time.perf_counter()
        prompt_user = user if not attempt_error else (
            user + f"\n\nYour previous answer was rejected: {attempt_error}. Return only valid JSON in the required shape.")
        try:
            comp = provider.complete(system, prompt_user, tier=spec.tier, want_json=schema is not None,
                                     max_tokens=spec.max_tokens)
        except ProviderError as exc:
            _log_call(user_id=user_id, task=task, provider=provider.name, model=model, lang=lang,
                      latency_ms=int((time.perf_counter() - t0) * 1000), outcome="provider_error")
            logger.warning("LLM %s failed: %s", task, exc)
            return _fallback(task, inputs, lang, "fallback", str(exc))
        latency = int((time.perf_counter() - t0) * 1000)
        model = comp.model
        if schema is None:
            output = comp.text.strip()
            ok = bool(output)
            attempt_error = None if ok else "empty answer"
        else:
            try:
                output = schema.model_validate(parse_json(comp.text)).model_dump()
                ok, attempt_error = True, None
            except (ValueError, ValidationError) as exc:
                ok, attempt_error = False, str(exc)[:300]
        _log_call(user_id=user_id, task=task, provider=provider.name, model=model, lang=lang,
                  input_tokens=comp.input_tokens, output_tokens=comp.output_tokens, latency_ms=latency,
                  outcome="ok" if ok else "invalid")
        if ok:
            break
    else:
        return _fallback(task, inputs, lang, "fallback", attempt_error)

    drift = False
    problem = language_problem(assamese_text_of(task, output), lang) if spec.lang_sensitive else None
    if problem:
        retry = _regenerate_strict(task, inputs, schema, provider, spec, user_id, lang, problem)
        if retry is not None:
            output = retry
        problem = language_problem(assamese_text_of(task, output), lang)
        if problem:
            drift = True
            if problem == "english":      # never show English for Assamese: the localized template instead
                logger.warning("still not Assamese after a retry for task %s: using the template", task)
                return _fallback(task, inputs, lang, "fallback", "language")
            if problem == "bengali":
                output = _repair_output(task, output)
            logger.warning("language problem (%s) persisted for task %s", problem, task)
            _log_call(user_id=user_id, task=task, provider=provider.name, model=model, lang=lang,
                      outcome="drift", drift_flag=True)

    value = {"output": output, "drift": drift}
    _MEM_CACHE[key] = value
    _db_cache_put(key, task, value)
    _record(task, inputs, lang, output, model)
    _note(task, "llm")
    return GenResult(output=output, source="llm", drift_flag=drift, model=model)


def _regenerate_strict(task, inputs, schema, provider, spec, user_id, lang="as", problem="bengali"):
    try:
        comp = provider.complete(build_system(task, lang, strict=problem), build_user(task, inputs), tier=spec.tier,
                                 want_json=schema is not None, max_tokens=spec.max_tokens)
        _log_call(user_id=user_id, task=task, provider=provider.name, model=comp.model, lang=lang,
                  input_tokens=comp.input_tokens, output_tokens=comp.output_tokens, outcome="strict_retry")
        if schema is None:
            return comp.text.strip() or None
        return schema.model_validate(parse_json(comp.text)).model_dump()
    except (ProviderError, ValueError, ValidationError):
        return None


def stream(task: str, inputs: dict, lang: str, *, user_id: str | None = None) -> Iterator[dict]:
    """Streamed text task (counsellor). Yields events:
    {"type": "delta", "text"} ... then optionally {"type": "replace", "text"} (after a drift re-generation),
    then {"type": "done", "text", "drift_flag", "source"}.
    """
    spec = TASKS[task]
    lang = "as" if lang == "as" else "en"
    replayed = _replay(task, inputs, lang)
    if isinstance(replayed, str) and replayed.strip():
        _note(task, "demo")
        for piece in re.findall(r"\S+\s*", replayed):
            time.sleep(0.012)   # a recorded answer still arrives word by word, like the live stream
            yield {"type": "delta", "text": piece}
        yield {"type": "done", "text": replayed, "drift_flag": False, "source": "demo"}
        return
    provider = for_task(get_provider(), task)
    if provider is None:
        text = fallbacks.FALLBACKS[task](inputs, lang)
        _note(task, "mock")
        for piece in re.findall(r"\S+\s*", text):
            yield {"type": "delta", "text": piece}
        yield {"type": "done", "text": text, "drift_flag": False, "source": "mock"}
        return
    t0 = time.perf_counter()
    chunks: list[str] = []
    checked_start = False
    try:
        for piece in provider.stream(build_system(task, lang), build_user(task, inputs), tier=spec.tier,
                                     max_tokens=spec.max_tokens):
            chunks.append(piece)
            yield {"type": "delta", "text": piece}
            # A wrong-language answer is stopped early and restarted, instead of being read to the end first.
            if lang == "as" and not checked_start and sum(map(len, chunks)) >= 120:
                checked_start = True
                if language_problem("".join(chunks), lang) == "english":
                    break
    except ProviderError as exc:
        logger.warning("LLM stream %s failed: %s", task, exc)
        _log_call(user_id=user_id, task=task, provider=provider.name, model=model_for(spec.tier), lang=lang,
                  latency_ms=int((time.perf_counter() - t0) * 1000), outcome="provider_error")
        text = fallbacks.FALLBACKS[task](inputs, lang)
        _note(task, "fallback")
        yield {"type": "replace", "text": text}
        yield {"type": "done", "text": text, "drift_flag": False, "source": "fallback", "error": str(exc)[:300]}
        return
    text = "".join(chunks).strip()
    _log_call(user_id=user_id, task=task, provider=provider.name, model=model_for(spec.tier), lang=lang,
              latency_ms=int((time.perf_counter() - t0) * 1000), outcome="ok", output_tokens=len(text) // 4)
    drift = False
    problem = language_problem(text, lang)
    if problem:
        retry = _regenerate_strict(task, inputs, None, provider, spec, user_id, lang, problem)
        if retry:
            text = retry
        problem = language_problem(text, lang)
        if problem == "english":
            text = fallbacks.FALLBACKS[task](inputs, lang)
            _note(task, "fallback")
            yield {"type": "replace", "text": text}
            yield {"type": "done", "text": text, "drift_flag": False, "source": "fallback", "error": "language"}
            return
        if problem:
            drift = True
            if problem == "bengali":
                text = repair_ra(text)
        yield {"type": "replace", "text": text}
    if text and not drift:
        _record(task, inputs, lang, text, model_for(spec.tier))
    _note(task, "llm")
    yield {"type": "done", "text": text, "drift_flag": drift, "source": "llm"}
