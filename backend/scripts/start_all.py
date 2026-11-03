"""Start the database, the API and the frontend for local development or the demo.

    .venv/Scripts/python -m scripts.start_all            (from backend/)  dev server on http://127.0.0.1:5173
    .venv/Scripts/python -m scripts.start_all --demo     production build served on http://127.0.0.1:4173
                                                         (faster first load; use this on stage)

On Windows each service opens in its own console window, so closing or pressing Ctrl+C in one never stops the
others (a Ctrl+C in a shared console reaches every process attached to it, including PostgreSQL).
Stop a service by closing its window. Postgres: .venv/Scripts/python -m scripts.local_pg stop
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"
WIN = os.name == "nt"
PY = str(BACKEND / ".venv" / ("Scripts/python.exe" if WIN else "bin/python"))


def listening(port: int) -> bool:
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def spawn(title: str, args: list[str], cwd: Path) -> None:
    if WIN:
        subprocess.Popen(["cmd", "/k", f"title {title} && " + subprocess.list2cmdline(args)], cwd=cwd,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        log = open(BACKEND / "var" / f"{title.replace(' ', '_').lower()}.log", "a")
        subprocess.Popen(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def wait(port: int, what: str, seconds: int = 120) -> bool:
    for _ in range(seconds):
        if listening(port):
            print(f"  {what} is up on 127.0.0.1:{port}")
            return True
        time.sleep(1)
    print(f"  {what} did not start on {port} within {seconds}s: check its window/log")
    return False


def wait_ready(seconds: int = 300) -> None:
    """The API answers at once but loads the embedding model in the background; wait until it is ready."""
    import json
    import urllib.request
    for _ in range(seconds):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=5) as r:
                if json.load(r).get("embeddings_ready"):
                    print("  embedding model loaded")
                    return
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    print("  embedding model still loading; the first job search may be slow")


def main() -> int:
    demo = "--demo" in sys.argv
    (BACKEND / "var").mkdir(exist_ok=True)
    npm = shutil.which("npm") or "npm"
    print("1/3 database")
    if listening(5433):
        print("  PostgreSQL already running on 5433")
    elif (BACKEND.parent / ".local" / "pgdata").exists():
        subprocess.run([PY, "-m", "scripts.local_pg", "start"], cwd=BACKEND, check=False,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait(5433, "PostgreSQL", 30)
    elif shutil.which("docker"):
        subprocess.run(["docker", "compose", "up", "-d", "db"], cwd=BACKEND.parent, check=False)
        wait(5433, "PostgreSQL", 60)
    else:
        print("  No database found. Run once: .venv/Scripts/python -m scripts.local_pg setup")
        return 1
    print("2/3 API")
    if listening(8000):
        print("  API already running on 8000")
    else:
        spawn("Career Setu API", [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"], BACKEND)
        if wait(8000, "API", 120):
            wait_ready()
    print("3/3 frontend")
    port = 4173 if demo else 5173
    if listening(port):
        print(f"  frontend already running on {port}")
    elif demo:
        subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True, shell=WIN)
        spawn("Career Setu web", [npm, "run", "preview"], FRONTEND)
        wait(port, "frontend (production build)", 60)
    else:
        spawn("Career Setu web", [npm, "run", "dev"], FRONTEND)
        wait(port, "frontend (dev server)", 90)
    print(f"\nOpen http://127.0.0.1:{port}   (API docs: http://127.0.0.1:8000/docs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
