"""Measure how well resumes are read: field-level precision and recall on synthetic resumes with known answers.

    python -m scripts.extraction_accuracy            parsing engine only (no AI calls)
    python -m scripts.extraction_accuracy --ai       parsing engine plus AI, as in the app (one AI call per resume)

Writes docs/EXTRACTION_ACCURACY.md. Every number comes from this run.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import SessionLocal  # noqa: E402
from app.llm import fallbacks, gateway  # noqa: E402
from app.llm.untrusted import numbered  # noqa: E402
from app.parsers.resume_parser import parse_plain_text  # noqa: E402
from app.services import skills as skill_svc  # noqa: E402
from app.services.resumes import combine_reads  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND / "tests" / "fixtures" / "assamese_resumes"
REPORT = BACKEND.parent / "docs" / "EXTRACTION_ACCURACY.md"
FIELDS = ("email", "phone", "degree", "branch", "institution", "year", "cgpa", "skills")


def read(db, text: str, use_ai: bool) -> dict:
    parsed = parse_plain_text(text)
    lines = parsed.lines
    rows = numbered(lines)
    engine = fallbacks.resume_extract({"lines": rows}, "en")
    ai = None
    if use_ai:
        res = gateway.generate("resume_extract", {"lines": rows}, "en")
        ai = res.output if res.source not in ("fallback", "mock") and isinstance(res.output, dict) else None
    details = combine_reads(engine, ai)
    found = skill_svc.merge_extracted(db, lines, (ai or {}).get("skills", []), skill_svc.scan_lines(db, lines))
    edu = (details.get("education") or [{}])[0]
    contact = parsed.contact or {}
    digits = "".join(c for c in (contact.get("phones") or [""])[0] if c.isdigit())[-10:]
    return {"email": (contact.get("emails") or [None])[0], "phone": digits or None, "degree": edu.get("degree"), "branch": edu.get("branch"),
            "institution": edu.get("institution"), "year": edu.get("year"), "cgpa": edu.get("cgpa"), "skills": sorted({f.name_en for f in found if f.name_en}),
            "ai_used": ai is not None}


def same(field: str, got, want) -> bool:
    if field == "cgpa":
        return abs(float(got) - float(want)) < 0.01
    if field in ("institution", "branch", "degree"):
        a, b = str(got).lower(), str(want).lower()
        return a == b or a in b or b in a
    return str(got).lower() == str(want).lower()


def score(cases: list[tuple[dict, dict]]) -> dict:
    tally = {f: {"tp": 0, "predicted": 0, "expected": 0} for f in FIELDS}
    for got, want in cases:
        for f in FIELDS:
            t = tally[f]
            if f == "skills":
                g, w = {s.lower() for s in got["skills"]}, {s.lower() for s in want["skills"]}
                t["tp"] += len(g & w)
                t["predicted"] += len(g)
                t["expected"] += len(w)
                continue
            if got.get(f) is not None:
                t["predicted"] += 1
            if want.get(f) is not None:
                t["expected"] += 1
                if got.get(f) is not None and same(f, got[f], want[f]):
                    t["tp"] += 1
    return tally


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "n/a"


def main() -> int:
    use_ai = "--ai" in sys.argv
    truth = json.loads((FIXTURES / "truth.json").read_text(encoding="utf-8"))
    groups: dict[str, list] = {}
    misses: list[str] = []
    ai_count = 0
    with SessionLocal() as db:
        for case in truth:
            got = read(db, (FIXTURES / case["file"]).read_text(encoding="utf-8"), use_ai)
            ai_count += 1 if got["ai_used"] else 0
            groups.setdefault(case["lang"], []).append((got, case))
            for f in FIELDS:
                if f == "skills":
                    missing = {s.lower() for s in case["skills"]} - {s.lower() for s in got["skills"]}
                    if missing:
                        misses.append(f"{case['file']}: skills not found: {', '.join(sorted(missing))}")
                elif case.get(f) is not None and (got.get(f) is None or not same(f, got[f], case[f])):
                    misses.append(f"{case['file']}: {f}: expected {case[f]}, got {got.get(f)}")
    out = ["# Resume extraction accuracy", "", f"Measured on {date.today().isoformat()} by `python -m scripts.extraction_accuracy{' --ai' if use_ai else ''}`.",
           f"Resumes: {len(truth)}, all synthetic, in `backend/tests/fixtures/assamese_resumes/`. Mode: {'parsing engine plus AI' if use_ai else 'parsing engine only, no AI'}."
           + (f" The AI answered on {ai_count} of {len(truth)} resumes." if use_ai else ""), "",
           "This is a small hand-written test set, so these figures show how the reader behaves on these samples. They are not a claim about all real resumes.", ""]
    for lang, cases in groups.items():
        out += [f"## {lang} ({len(cases)} resumes)", "", "| Field | Precision | Recall | Correct / predicted / expected |", "| --- | --- | --- | --- |"]
        for f, t in score(cases).items():
            out.append(f"| {f} | {pct(t['tp'], t['predicted'])} | {pct(t['tp'], t['expected'])} | {t['tp']} / {t['predicted']} / {t['expected']} |")
        out.append("")
    out += ["## What it missed", ""] + ([f"- {m}" for m in misses] or ["Nothing in this set."]) + [""]
    REPORT.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
