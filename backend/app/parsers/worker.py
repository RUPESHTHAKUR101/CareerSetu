"""Reads one resume file from stdin and prints what the parser found as JSON. See resume_parser.safe_parse."""
from __future__ import annotations

import json
import sys
from dataclasses import asdict

from .resume_parser import ParseError, ResumeParser

MEMORY_LIMIT = 1536 * 1024 * 1024


def main() -> None:
    try:
        import resource   # not on Windows, where only the time limit applies
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    except (ImportError, ValueError, OSError):
        pass
    data = sys.stdin.buffer.read()
    try:
        out = {"parsed": asdict(ResumeParser().parse(data, sys.argv[1]))}
    except ParseError as exc:
        out = {"error": exc.code, "detail": str(exc)}
    sys.stdout.buffer.write(json.dumps(out).encode("utf-8"))


if __name__ == "__main__":
    main()
