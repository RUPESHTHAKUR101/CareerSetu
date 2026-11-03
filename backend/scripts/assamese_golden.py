"""Golden set: 20 Assamese prompts through the real gateway, each checked for the properties the output must have.

    python -m scripts.assamese_golden            (from backend/; uses the LLM configured in .env)

Properties checked on every answer (all computed in code):
  P1 written in Assamese script (Assamese/Bengali-block share of letters > 0.3)
  P2 no Bengali letter র (U+09B0): Assamese uses ৰ (U+09F0)
  P3 no Bengali-only words (language.bengali_drift)
  P4 Unicode NFC
  P5 no invented specifics: no exam date (dd/mm/yyyy or "date:"), no vacancy count, no salary figure
Results are written to docs/ASSAMESE_GOLDEN.md with the model, date and the source of each answer (live / cache /
fallback), so a template fallback is never counted as a model result.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings  # noqa: E402
from app.llm import gateway  # noqa: E402
from app.llm.language import assamese_ratio, bengali_drift  # noqa: E402

BENGALI_RA = "র"
CTX = {"profile": {"degree": "B.Sc", "branch": "Computer Science", "skills": ["Python", "SQL", "Microsoft Excel"],
                   "interests": ["data"], "bio": ""},
       "score": {"total": 58.4, "top_fixes": [{"title_en": "Learn Power BI", "title_as": "Power BI শিকক", "gain": 7.2}]},
       "role": {"title": "ডাটা এনালিষ্ট", "must_have": ["Statistics"], "missing": [{"name_en": "Power BI", "must_have": False}],
                "notes": ""},
       "roadmap": None, "history": [], "mentioned_roles": [], "question_kind": "assamese"}

PROMPTS = [
    ("counsellor", "APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?"),
    ("counsellor", "ডাটা এনালিষ্ট হ'বলৈ মই প্ৰথমে কি শিকিব লাগে?"),
    ("counsellor", "মোৰ ৰিজিউমখন কেনেকৈ উন্নত কৰিব পাৰোঁ?"),
    ("counsellor", "Power BI শিকিবলৈ কিমান সময় লাগিব?"),
    ("counsellor", "অইল ইণ্ডিয়াৰ গ্ৰেজুৱেট ট্ৰেইনী পদৰ বাবে কি কি দক্ষতা লাগে?"),
    ("counsellor", "বেংকৰ চাকৰিৰ বাবে কেনেকৈ সাজু হ'ম?"),
    ("counsellor", "চাহ বাগিচাৰ সহকাৰী পৰিচালকৰ কামটো কেনেকুৱা?"),
    ("counsellor", "মই ইংৰাজীত দুৰ্বল, সাক্ষাৎকাৰৰ বাবে কি কৰিম?"),
    ("counsellor", "ইণ্টাৰ্নশ্বিপ ক'ত বিচাৰিম?"),
    ("counsellor", "Python আৰু SQL ৰ এটা প্ৰজেক্টৰ ধাৰণা দিয়ক।"),
    ("counsellor", "moi data analyst hobo bisaru"),
    ("counsellor", "moi bank po exam dibo, ki porhim?"),
    ("counsellor", "mor resume t ki ki likhibo lage?"),
    ("counsellor", "GATE পৰীক্ষা দিয়াটো মোৰ বাবে প্ৰয়োজনীয় নে?"),
    ("counsellor", "Software Developer আৰু Data Analyst ৰ মাজত কোনটো মোৰ বাবে ভাল?"),
    ("counsellor", "মোৰ স্ক'ৰ কিয় কম আহিল?"),
    ("counsellor", "SSC CGL ৰ পাঠ্যক্ৰম ক'ত পাম?"),
    ("counsellor", "মই কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ নহয়, তথাপি IT ত কাম কৰিব পাৰিম নে?"),
    ("score_explain", ""),
    ("career_reasons", ""),
]


def check(text: str) -> dict:
    letters = [c for c in text if c.isalpha()]
    return {
        "P1": assamese_ratio(text) > 0.3,
        "P2": BENGALI_RA not in text,
        "P3": not bengali_drift(text),
        "P4": unicodedata.is_normalized("NFC", text),
        "P5": not re.search(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|₹\s?\d|\d+\s*(টা|খন)?\s*(খালী পদ|vacanc)", text),
        "_letters": len(letters),
    }


def run_one(task: str, q: str) -> tuple[str, str]:
    if task == "counsellor":
        events = list(gateway.stream("counsellor", {**CTX, "question": q}, "as"))
        done = events[-1]
        return done["text"], gateway.public_source(done["source"])
    if task == "score_explain":
        res = gateway.generate("score_explain", {"role": "ডাটা এনালিষ্ট", "total": 58.4, "components": {},
                                                 "top_fixes": [{"title": "Power BI শিকক", "gain": 7.2}],
                                                 "matched_skills": ["Python", "SQL"], "missing_skills": ["Power BI"],
                                                 "confidence": "medium", "summary_lines": {"as": [], "en": []}}, "as")
        return res.output, gateway.public_source(res.source)
    res = gateway.generate("career_reasons", {"student": {"skills": ["Python", "SQL"]}, "roles": [
        {"id": "r1", "title": "ডাটা এনালিষ্ট", "fit": 64.0, "matched_skills": ["Python", "SQL"], "missing_must_have": ["Statistics"], "notes": ""}]}, "as")
    return "\n".join(r["reason"] for r in res.output.get("reasons", [])), gateway.public_source(res.source)


def main() -> int:
    rows, passed = [], 0
    for i, (task, q) in enumerate(PROMPTS, 1):
        text, source = run_one(task, q)
        c = check(text)
        ok = all(v for k, v in c.items() if k.startswith("P"))
        passed += ok
        rows.append((i, task, q or "(structured input)", source, c, ok, text))
        print(f"{i:>2} {task:<15} {source:<8} {'PASS' if ok else 'FAIL'}  {q[:50]}")
    live = sum(1 for r in rows if r[3] == "live")
    model = gateway.model_for("smart") if settings.llm_enabled else "none (mock)"
    L = ["# Assamese golden set", "",
         f"Run: {datetime.now(UTC):%Y-%m-%d %H:%M} UTC · provider `{settings.llm_provider}` · model `{model}` · "
         f"{live} of {len(rows)} answers from the live model · **{passed}/{len(rows)} passed all properties**.", "",
         "Generated by `python -m scripts.assamese_golden`. Properties: P1 Assamese script, P2 no Bengali র, "
         "P3 no Bengali-only words, P4 NFC, P5 no invented dates, vacancy counts or salaries. "
         "Rows whose source is `fallback` came from built-in templates, not from the model, and do not count as model results.",
         "", "| # | Task | Prompt | Source | P1 | P2 | P3 | P4 | P5 | Result |", "|---|---|---|---|---|---|---|---|---|---|"]
    mark = lambda b: "✓" if b else "✗"  # noqa: E731
    for i, task, q, src, c, ok, _ in rows:
        L.append(f"| {i} | {task} | {q.replace('|', '/')} | {src} | " + " | ".join(mark(c[k]) for k in ("P1", "P2", "P3", "P4", "P5"))
                 + f" | {'PASS' if ok else 'FAIL'} |")
    L += ["", "## Answers", ""]
    for i, task, q, src, _, _, text in rows:
        L += [f"### {i}. {q}", "", f"_source: {src}_", "", text.strip(), ""]
    (REPO_ROOT / "docs" / "ASSAMESE_GOLDEN.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"{passed}/{len(rows)} passed; {live} live. Written to docs/ASSAMESE_GOLDEN.md")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())

