"""Check that this machine is ready to run Career Setu, and say how to fix anything that is not.

    .venv/Scripts/python -m scripts.doctor            (from backend/; macOS/Linux: .venv/bin/python)
    .venv/Scripts/python -m scripts.doctor --fix      also downloads the embedding model if it is missing

Checks: Python and Node versions, .env completeness, Postgres reachable with the four extensions and a
Unicode-aware ctype, migrations at head, seed data present, embedding model, LLM key and which models respond,
demo-cache mode and recordings, ports 8000/5173/4173, and bundled fonts. Exit code 0 when nothing failed.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import BACKEND_DIR, REPO_ROOT, settings  # noqa: E402

OK, WARN, FAIL = "PASS", "WARN", "FAIL"
results: list[tuple[str, str, str, str]] = []
PY = ".venv/Scripts/python" if os.name == "nt" else ".venv/bin/python"


def report(status: str, name: str, detail: str = "", fix: str = "") -> None:
    results.append((status, name, detail, fix))
    mark = {OK: "\033[32mPASS\033[0m", WARN: "\033[33mWARN\033[0m", FAIL: "\033[31mFAIL\033[0m"}[status]
    print(f"[{mark}] {name}{': ' + detail if detail else ''}")
    if fix and status != OK:
        print(f"       fix: {fix}")


def check_versions() -> None:
    v = sys.version_info
    report(OK if v >= (3, 11) else FAIL, "Python", f"{v.major}.{v.minor}.{v.micro}", "Install Python 3.11 or 3.12.")
    node = shutil.which("node")
    if not node:
        report(FAIL, "Node.js", "not found", "Install Node 20 or newer from nodejs.org.")
        return
    out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    major = int(out.lstrip("v").split(".")[0] or 0)
    report(OK if major >= 20 else FAIL, "Node.js", out, "Install Node 20 or newer.")
    fe = REPO_ROOT / "frontend" / "node_modules"
    report(OK if fe.exists() else FAIL, "Frontend packages", "installed" if fe.exists() else "missing",
           "cd frontend && npm install")


def check_env() -> None:
    env = REPO_ROOT / ".env"
    if not env.exists():
        report(FAIL, ".env", "missing", "cp .env.example .env, then fill in JWT_SECRET, SEED_DEMO_PASSWORD, LLM_API_KEY")
        return
    missing = [k for k, v in (("JWT_SECRET", settings.jwt_secret), ("SEED_DEMO_PASSWORD", settings.seed_demo_password),
                              ("DATABASE_URL", settings.database_url)) if not v]
    report(FAIL if missing else OK, ".env", f"missing {', '.join(missing)}" if missing else "required values set",
           "Fill these in .env.")
    if settings.jwt_secret == "change-me-to-a-long-random-string":
        report(FAIL, "JWT_SECRET", "still the example value", 'python -c "import secrets; print(secrets.token_urlsafe(48))"')


def check_db() -> bool:
    from sqlalchemy import create_engine, text
    try:
        eng = create_engine(settings.database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
        with eng.connect() as c:
            exts = {r[0] for r in c.execute(text("SELECT extname FROM pg_extension"))}
            ctype = c.execute(text("SELECT datctype FROM pg_database WHERE datname = current_database()")).scalar()
    except Exception as exc:  # noqa: BLE001
        report(FAIL, "PostgreSQL", f"not reachable ({type(exc).__name__})",
               f"Start it: cd backend && {PY} -m scripts.local_pg start   (or: docker compose up -d db)")
        return False
    report(OK, "PostgreSQL", "reachable")
    need = {"vector", "pg_trgm", "pgcrypto", "citext"}
    report(OK if need <= exts else FAIL, "Extensions", ", ".join(sorted(need & exts)) or "none",
           f"cd backend && {PY} -m alembic upgrade head (creates them)")
    unicode_ok = ctype and ctype.upper() not in ("C", "POSIX")
    report(OK if unicode_ok else FAIL, "Database ctype", str(ctype),
           "Create the database with a UTF-8 ctype (C.UTF-8 or en-US), see docs/DECISIONS.md D-19.")
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        head = ScriptDirectory.from_config(cfg).get_current_head()
        with eng.connect() as c:
            cur = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
        report(OK if cur == head else FAIL, "Migrations", f"at {cur}" + ("" if cur == head else f", head is {head}"),
               f"cd backend && {PY} -m alembic upgrade head")
        with eng.connect() as c:
            n = c.execute(text("SELECT (SELECT count(*) FROM roles), (SELECT count(*) FROM skill_taxonomy), "
                               "(SELECT count(*) FROM jobs), (SELECT count(*) FROM users WHERE email LIKE '%@demo.careersetu.in')")).one()
            snaps = c.execute(text("SELECT count(*) FROM role_market_snapshots")).scalar()
        seeded = n[0] >= 18 and n[1] >= 300 and n[2] >= 50 and n[3] >= 3
        report(OK if seeded else FAIL, "Seed data", f"{n[0]} roles, {n[1]} skills, {n[2]} jobs, {n[3]} demo accounts",
               f"cd backend && {PY} -m scripts.seed && {PY} -m scripts.seed_demo_cohort && {PY} -m scripts.reset_demo")
        report(OK if snaps else WARN, "Market snapshots", f"{snaps}", f"{PY} -m scripts.market_refresh")
    except Exception as exc:  # noqa: BLE001
        report(FAIL, "Migrations", f"cannot read ({type(exc).__name__}: {str(exc)[:80]})", f"cd backend && {PY} -m alembic upgrade head")
    return True


def check_embeddings(fix: bool) -> None:
    if settings.embeddings_backend != "e5":
        report(WARN, "Embeddings", f"backend {settings.embeddings_backend} (test mode)", "Set EMBEDDINGS_BACKEND=e5")
        return
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    name = "models--" + settings.embeddings_model.replace("/", "--")
    found = any(home.rglob(name)) if home.exists() else False
    if not found and fix:
        print("       downloading the embedding model (about 1.1 GB)...")
        from sentence_transformers import SentenceTransformer
        SentenceTransformer(settings.embeddings_model)
        found = True
    report(OK if found else FAIL, "Embedding model", f"{settings.embeddings_model} in {home}" if found else "not downloaded",
           f"cd backend && {PY} -m scripts.doctor --fix   (set HF_HOME in .env to keep it off a full C: drive)")


def check_llm() -> None:
    mode = settings.demo_cache_mode
    from app.llm import demo_cache
    entries = len(demo_cache.entries())
    if not settings.llm_enabled:
        if mode == "replay" and entries:
            report(WARN, "LLM", f"no key; replay serves {entries} recorded answers, everything else uses labelled templates",
                   "Add LLM_API_KEY to .env for live answers.")
        else:
            report(FAIL, "LLM", "no key: AI answers come from built-in templates (labelled 'Offline summary')",
                   "Set LLM_PROVIDER=gemini and LLM_API_KEY in .env (free key: aistudio.google.com).")
    else:
        from app.llm.providers import models_for
        chain = list(dict.fromkeys(models_for("fast") + models_for("smart")))
        ok_models = []
        if settings.llm_provider == "gemini":
            try:
                from google import genai
                client = genai.Client(api_key=settings.llm_api_key)
                for m in chain:
                    try:
                        client.models.generate_content(model=m, contents="Reply OK")
                        ok_models.append(m)
                    except Exception as exc:  # noqa: BLE001
                        print(f"       {m}: {str(exc)[:100]}")
            except Exception as exc:  # noqa: BLE001
                report(FAIL, "LLM key", f"rejected ({str(exc)[:80]})", "Check LLM_API_KEY.")
                return
        else:
            ok_models = chain
        report(OK if ok_models else FAIL, "LLM models", f"responding: {', '.join(ok_models) or 'none'} (of {', '.join(chain)})",
               "Run python -m scripts.check_models and set LLM_MODEL_FAST / LLM_MODEL_SMART to models that respond.")
    report(OK if mode != "replay" or entries else WARN, "Demo cache", f"mode {mode}, {entries} recorded answers",
           f"With a key: {PY} -m scripts.record_demo; to load the committed recording: {PY} -m scripts.load_demo_cache")


def check_ports() -> None:
    for port, what in ((8000, "API"), (5173, "Vite dev"), (4173, "Vite preview")):
        s = socket.socket()
        s.settimeout(0.5)
        busy = s.connect_ex(("127.0.0.1", port)) == 0
        s.close()
        report(OK if not busy else WARN, f"Port {port} ({what})", "in use (already running?)" if busy else "free",
               f"Something is listening on {port}; stop it or it is your running {what}.")


def check_fonts() -> None:
    nm = REPO_ROOT / "frontend" / "node_modules"
    need = ["@fontsource-variable/inter", "@fontsource-variable/fraunces", "@fontsource/noto-sans-bengali", "@fontsource/noto-serif-bengali"]
    missing = [f for f in need if not (nm / f).exists()]
    report(FAIL if missing else OK, "Bundled fonts", "missing " + ", ".join(missing) if missing else "Inter, Fraunces, Noto Sans/Serif Bengali",
           "cd frontend && npm install")


def main() -> int:
    fix = "--fix" in sys.argv
    print("Career Setu doctor\n")
    check_versions()
    check_env()
    check_db()
    check_embeddings(fix)
    check_llm()
    check_ports()
    check_fonts()
    fails = [r for r in results if r[0] == FAIL]
    warns = [r for r in results if r[0] == WARN]
    print(f"\n{len(results) - len(fails) - len(warns)} passed, {len(warns)} warnings, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    if os.name == "nt":
        os.system("")   # enable ANSI colours in the Windows console
    sys.exit(main())
