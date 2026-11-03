"""Record-and-replay store for real AI answers (LLM_DEMO_CACHE=record|replay|off).

`record`: every successful real answer is written to backend/var/demo_cache/<key>.json.
`replay`: the gateway serves from this store first, so the recorded demo inputs work with zero API calls (and with
no network). A miss falls through to the normal path (live model, or the labelled fallback).

Keys are (task, prompt version, language when the task is language-sensitive, input hash). Database ids are random
per seed, so they are normalised out of the key and the stored answer: skill ids become skill names, role ids become
role titles, job ids become positions. A recording therefore still matches after `scripts.reset_demo` re-seeds.
The counsellor also gets a loose key (language + question), because its context carries chat history.

Export / import: db/seeds/demo_cache.json (scripts.record_demo writes it, scripts.load_demo_cache loads it).
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_INDEX: dict[str, dict] | None = None


def _dir() -> Path:
    from ..core.config import settings
    return settings.demo_cache_dir


# ── id normalisation ────────────────────────────────────────────────────────
def _norm_inputs(task: str, inputs: dict) -> dict:
    x = copy.deepcopy(inputs)
    if task == "score_rubric":
        for s in x.get("skills", []):
            s.pop("skill_id", None)
    elif task == "profile_from_text":
        x["roles"] = [r.get("title_en") for r in x.get("roles", [])]
    elif task == "job_reasons":
        for i, j in enumerate(x.get("jobs", [])):
            j["id"] = f"j{i}"
    return x


def _to_stored(task: str, inputs: dict, output: Any) -> Any:
    out = copy.deepcopy(output)
    if not isinstance(out, dict):
        return out
    if task == "score_rubric":
        names = {s.get("skill_id"): s.get("name") for s in inputs.get("skills", [])}
        out["evidence"] = {names.get(k, k): v for k, v in (out.get("evidence") or {}).items()}
    elif task == "profile_from_text":
        titles = {r.get("id"): r.get("title_en") for r in inputs.get("roles", [])}
        if out.get("target_role_id"):
            out["target_role_id"] = titles.get(out["target_role_id"], out["target_role_id"])
    elif task == "job_reasons":
        pos = {j.get("id"): f"j{i}" for i, j in enumerate(inputs.get("jobs", []))}
        for r in out.get("reasons", []):
            r["id"] = pos.get(r.get("id"), r.get("id"))
    return out


def _from_stored(task: str, inputs: dict, output: Any) -> Any:
    out = copy.deepcopy(output)
    if not isinstance(out, dict):
        return out
    if task == "score_rubric":
        ids = {s.get("name"): s.get("skill_id") for s in inputs.get("skills", [])}
        out["evidence"] = {ids[k]: v for k, v in (out.get("evidence") or {}).items() if k in ids}
    elif task == "profile_from_text":
        ids = {r.get("title_en"): r.get("id") for r in inputs.get("roles", [])}
        if out.get("target_role_id"):
            out["target_role_id"] = ids.get(out["target_role_id"])
    elif task == "job_reasons":
        ids = {f"j{i}": j.get("id") for i, j in enumerate(inputs.get("jobs", []))}
        out["reasons"] = [{**r, "id": ids[r["id"]]} for r in out.get("reasons", []) if r.get("id") in ids]
    return out


# ── keys ────────────────────────────────────────────────────────────────────
def _hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def keys(task: str, inputs: dict, lang: str, lang_sensitive: bool, prompt_version: str) -> list[str]:
    base = {"task": task, "prompt_version": prompt_version, "lang": lang if lang_sensitive else None}
    out = [_hash({**base, "inputs": _norm_inputs(task, inputs)})]
    if task == "counsellor" and inputs.get("question"):
        out.append(_hash({**base, "loose_question": str(inputs["question"]).strip()}))
    return out


# ── store ───────────────────────────────────────────────────────────────────
def _load_index() -> dict[str, dict]:
    global _INDEX
    with _lock:
        if _INDEX is None:
            idx: dict[str, dict] = {}
            d = _dir()
            if d.exists():
                for f in sorted(d.glob("*.json")):
                    try:
                        entry = json.loads(f.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    for k in entry.get("keys", []):
                        idx[k] = entry
            _INDEX = idx
        return _INDEX


def reload() -> int:
    global _INDEX
    with _lock:
        _INDEX = None
    return len(entries())


def get(task: str, inputs: dict, lang: str, lang_sensitive: bool, prompt_version: str) -> Any | None:
    idx = _load_index()
    for k in keys(task, inputs, lang, lang_sensitive, prompt_version):
        entry = idx.get(k)
        if entry and entry.get("task") == task:
            return _from_stored(task, inputs, entry["output"])
    return None


def put(task: str, inputs: dict, lang: str, lang_sensitive: bool, prompt_version: str, output: Any,
        model: str | None = None) -> None:
    ks = keys(task, inputs, lang, lang_sensitive, prompt_version)
    entry = {"keys": ks, "task": task, "lang": lang if lang_sensitive else None, "prompt_version": prompt_version,
             "model": model, "output": _to_stored(task, inputs, output)}
    try:
        d = _dir()
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{ks[0][:32]}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
        idx = _load_index()
        with _lock:
            for k in ks:
                idx[k] = entry
    except OSError as exc:  # recording is best effort; never fail the user's request
        logger.warning("demo cache write failed: %s", exc)


def entries() -> list[dict]:
    seen, out = set(), []
    for e in _load_index().values():
        if id(e) not in seen:
            seen.add(id(e))
            out.append(e)
    return out


def export(path: Path) -> int:
    rows = sorted(entries(), key=lambda e: (e["task"], e["keys"][0]))
    path.write_text(json.dumps({"note": "Recorded real model answers for offline demo replay (LLM_DEMO_CACHE=replay).",
                                "entries": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(rows)


def import_file(path: Path) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    d = _dir()
    d.mkdir(parents=True, exist_ok=True)
    n = 0
    for e in data.get("entries", []):
        if not e.get("keys") or "output" not in e:
            continue
        (d / f"{e['keys'][0][:32]}.json").write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
        n += 1
    reload()
    return n
