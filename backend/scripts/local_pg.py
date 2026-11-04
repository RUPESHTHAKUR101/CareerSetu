"""Local PostgreSQL 16 + pgvector WITHOUT Docker (Windows), for machines where Docker cannot run.

    python -m scripts.local_pg setup     # assemble binaries in ../.local/pgsrv, initdb, create DBs, start
    python -m scripts.local_pg start     # start on port 5433 (same port docker-compose uses)
    python -m scripts.local_pg stop
    python -m scripts.local_pg status

How the server is assembled (all from official / public packages, matched on PostgreSQL 16.2):
* server + pgvector 0.6.2: the `pgserver` wheel on PyPI (PostgreSQL 16.2 built for Windows, with vector.dll);
* contrib pg_trgm, pgcrypto, citext (+ pgcrypto's OpenSSL and zlib DLLs): the EnterpriseDB PostgreSQL 16.2
  Windows binaries zip. They must be 16.2: pg_trgm from later 16.x minors needs symbols 16.2 does not export,
  and EDB's own server lacks the `pg_strtof` export pgserver's vector.dll needs, so neither half works alone.
Everything lives under career-setu/.local (git-ignored); delete that folder to remove it.
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOCAL = REPO / ".local"
DL = LOCAL / "dl"
PGHOME = LOCAL / "pgsrv"
DATA = LOCAL / "pgdata"
LOG = LOCAL / "postgres.log"
PORT = os.environ.get("LOCAL_PG_PORT", "5433")
EDB_ZIP = DL / "pg162.zip"
EDB_URL = "https://get.enterprisedb.com/postgresql/postgresql-16.2-1-windows-x64-binaries.zip"
CONTRIB = ("pg_trgm", "pgcrypto", "citext")
CONTRIB_DEPS = ("libcrypto-3-x64.dll", "libssl-3-x64.dll", "zlib1.dll")
USER, DBS = "career_setu", ("career_setu", "career_setu_test")


def bin_(name: str) -> str:
    return str(PGHOME / "bin" / (name + (".exe" if os.name == "nt" else "")))


def run(*args, check=True, **kw):
    print("+", " ".join(str(a) for a in args))
    return subprocess.run([str(a) for a in args], check=check, **kw)


def _server_from_pgserver() -> None:
    if (PGHOME / "bin" / "postgres.exe").exists():
        return
    DL.mkdir(parents=True, exist_ok=True)
    wheels = glob.glob(str(DL / "pgserver-*.whl"))
    if not wheels:
        run(sys.executable, "-m", "pip", "download", "--no-deps", "-d", DL, "pgserver==0.1.4")
        wheels = glob.glob(str(DL / "pgserver-*.whl"))
    prefix = "pgserver/pginstall/"
    with zipfile.ZipFile(wheels[0]) as z:
        for m in z.namelist():
            if m.startswith(prefix) and not m.endswith("/"):
                out = PGHOME / m[len(prefix):]
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(m))


def _contrib_from_edb() -> None:
    if all((PGHOME / "lib" / "postgresql" / f"{m}.dll").exists() for m in CONTRIB):
        return
    if not EDB_ZIP.exists():
        print("downloading", EDB_URL)
        urllib.request.urlretrieve(EDB_URL, EDB_ZIP)
    ext_dir = PGHOME / "share" / "postgresql" / "extension"
    lib_dir = PGHOME / "lib" / "postgresql"
    with zipfile.ZipFile(EDB_ZIP) as z:
        for m in z.namelist():
            name = m.rsplit("/", 1)[-1]
            if m.startswith("pgsql/lib/") and name in {f"{c}.dll" for c in CONTRIB}:
                (lib_dir / name).write_bytes(z.read(m))
            elif m.startswith("pgsql/share/extension/") and name.split("--")[0].split(".")[0] in CONTRIB:
                (ext_dir / name).write_bytes(z.read(m))
            elif m.startswith("pgsql/bin/") and name in CONTRIB_DEPS:
                (PGHOME / "bin" / name).write_bytes(z.read(m))


def setup() -> None:
    _server_from_pgserver()
    _contrib_from_edb()
    if not (DATA / "PG_VERSION").exists():
        pw = LOCAL / "pwfile"
        pw.write_text(os.environ.get("POSTGRES_PASSWORD", "career_setu_dev"))
        # UTF-8, C collation (stable byte-order sort) and a Unicode-aware ctype: the Windows stand-in for the spec's
        # C.UTF-8. With LC_CTYPE=C, pg_trgm treats every Assamese letter as a non-letter and builds no trigrams.
        ctype = "en-US" if os.name == "nt" else "C.UTF-8"
        run(bin_("initdb"), "-D", DATA, "-U", USER, "--pwfile", pw, "-E", "UTF8", "--locale=C", f"--lc-ctype={ctype}",
            "-A", "scram-sha-256")
        pw.unlink()
    start()
    env = {**os.environ, "PGPASSWORD": os.environ.get("POSTGRES_PASSWORD", "career_setu_dev")}
    for db in DBS:
        exists = run(bin_("psql"), "-h", "localhost", "-p", PORT, "-U", USER, "-d", "postgres", "-tAc",
                     f"SELECT 1 FROM pg_database WHERE datname='{db}'", capture_output=True, text=True, env=env).stdout.strip()
        if exists != "1":
            run(bin_("createdb"), "-h", "localhost", "-p", PORT, "-U", USER, "-E", "UTF8", "-T", "template0", db, env=env)
    print("local PostgreSQL ready on port", PORT)


def start() -> None:
    if status(quiet=True):
        return
    # Detach postgres from our stdout/stderr: otherwise it inherits the handles and a caller piping this
    # script's output (e.g. `| tail`) waits forever.
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    run(bin_("pg_ctl"), "-D", DATA, "-l", LOG, "-o", f"-p {PORT}", "-w", "start",
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)


def stop() -> None:
    run(bin_("pg_ctl"), "-D", DATA, "-m", "fast", "stop", check=False)


def status(quiet: bool = False) -> bool:
    if not (DATA / "PG_VERSION").exists() or not Path(bin_("pg_ctl")).exists():
        if not quiet:
            print("not set up")
        return False
    r = subprocess.run([bin_("pg_ctl"), "-D", str(DATA), "status"], capture_output=True, text=True)
    if not quiet:
        print(r.stdout.strip() or r.stderr.strip())
    return r.returncode == 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"setup": setup, "start": start, "stop": stop, "status": status}[cmd]()
