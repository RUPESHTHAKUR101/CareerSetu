"""Bilingual text for score fixes and the code-written score summary.

Skill names, tools and job titles stay in English inside Assamese text (spec 3). Numbers are inserted by code.
Every Assamese string here is listed in docs/ASSAMESE_REVIEW.md for a native-speaker check.
"""
from __future__ import annotations

FIX_TEXT = {
    "learn_skill": (
        "Learn {skill} and show it in a project",
        "{skill} শিকক আৰু এটা প্ৰকল্পত দেখুৱাওক",
    ),
    "add_evidence": (
        "Add proof for {skill}: a project, internship or result with numbers",
        "{skill}ৰ প্ৰমাণ যোগ কৰক: প্ৰকল্প, ইণ্টাৰ্নশ্বিপ বা সংখ্যাৰে দেখুওৱা ফলাফল",
    ),
    "add_signal": ("Add {label_en}", "{label_as} যোগ কৰক"),
    "improve_clarity": (
        "Start each bullet with an action verb and show the result",
        "প্ৰতিটো বুলেট এটা কাৰ্য বুজোৱা ক্ৰিয়াৰে আৰম্ভ কৰক আৰু ফলাফল দেখুৱাওক",
    ),
    "add_depth": (
        "Describe your most recent project in more depth: tools, your role and the outcome",
        "আপোনাৰ শেহতীয়া প্ৰকল্পটোৰ বিষয়ে বিতংকৈ লিখক: সঁজুলি, আপোনাৰ ভূমিকা আৰু ফলাফল",
    ),
    "parse_text_layer": (
        "Save the resume as a text PDF, not a scanned image",
        "ৰিজিউমখন স্কেন কৰা ছবি নহয়, টেক্সট PDF হিচাপে ছেভ কৰক",
    ),
    "parse_no_hidden_text": (
        "Remove hidden or white text from the file",
        "ফাইলৰ পৰা লুকুৱাই ৰখা বা বগা ৰঙৰ লেখা আঁতৰাওক",
    ),
    "parse_sections": (
        "Use clear headings: Education, Skills, Projects, Experience",
        "স্পষ্ট শিৰোনাম ব্যৱহাৰ কৰক: Education, Skills, Projects, Experience",
    ),
    "parse_length": (
        "Add more detail: aim for 250 to 900 words",
        "অধিক বিৱৰণ দিয়ক: 250ৰ পৰা 900 শব্দৰ ভিতৰত ৰাখক",
    ),
    "parse_pages": ("Keep the resume to one or two pages", "ৰিজিউমখন এক বা দুই পৃষ্ঠাৰ ভিতৰত ৰাখক"),
    "parse_simple_layout": (
        "Use a simple one-column layout without tables and images",
        "টেবুল আৰু ছবি নোহোৱাকৈ সৰল এক-স্তম্ভৰ লে'আউট ব্যৱহাৰ কৰক",
    ),
    "complete_contact": (
        "Add your email and phone number at the top",
        "ওপৰত আপোনাৰ ইমেইল আৰু ফোন নম্বৰ যোগ কৰক",
    ),
    "complete_education": ("Add your education details", "আপোনাৰ শিক্ষাগত অৰ্হতাৰ বিৱৰণ যোগ কৰক"),
    "complete_skills": ("Add a Skills section", "এটা Skills (দক্ষতা) শিতান যোগ কৰক"),
    "complete_projects": ("Add a Projects or Experience section", "এটা Projects বা Experience শিতান যোগ কৰক"),
    "complete_links": ("Add a LinkedIn or GitHub link", "LinkedIn বা GitHub লিংক যোগ কৰক"),
    "complete_summary": ("Add a two-line summary at the top", "ওপৰত দুই শাৰীৰ এটা সাৰাংশ যোগ কৰক"),
}

COMPONENT_NAMES = {
    "skill_coverage": ("Skill coverage", "দক্ষতাৰ পৰিসৰ"),
    "evidence_strength": ("Evidence strength", "প্ৰমাণৰ শক্তি"),
    "recency_depth": ("Recency and depth", "শেহতীয়া অভিজ্ঞতা আৰু গভীৰতা"),
    "role_signals": ("Role-specific signals", "পদ-বিশেষ সংকেত"),
    "parseability": ("Parseability and format", "পঢ়িব পৰা আৰু ফৰ্মেট"),
    "language_clarity": ("Language and clarity", "ভাষা আৰু স্পষ্টতা"),
    "completeness": ("Completeness", "সম্পূৰ্ণতা"),
}


def fix_text(fix: dict) -> dict:
    en, as_ = FIX_TEXT.get(fix["code"], (fix["code"], fix["code"]))
    params = {"skill": fix.get("skill", ""), "label_en": fix.get("label_en", ""), "label_as": fix.get("label_as", "")}
    return {"title_en": en.format(**params), "title_as": as_.format(**params)}


def summary_lines(lang: str, total: float, role, components: dict, fixes: list[dict]) -> list[str]:
    """A deterministic, code-written summary (used as the explanation fallback)."""
    best = max(components, key=lambda k: components[k]["score"])
    worst = min(components, key=lambda k: components[k]["score"])
    i = 1 if lang == "as" else 0
    if lang == "as":
        lines = [
            f"{role.title_as} পদৰ বাবে আপোনাৰ মাৰ্কেট-ফিট স্ক'ৰ 100 ৰ ভিতৰত {round(total, 1):g}।",
            f"আটাইতকৈ শক্তিশালী দিশ: {COMPONENT_NAMES[best][i]} ({round(components[best]['score'], 1):g}/100)।",
            f"আটাইতকৈ দুৰ্বল দিশ: {COMPONENT_NAMES[worst][i]} ({round(components[worst]['score'], 1):g}/100)।",
        ]
        for n, f in enumerate(fixes, 1):
            lines.append(f"{n}. {f['title_as']} (+{round(f['gain'], 1):g})")
    else:
        lines = [
            f"Your market-fit score for {role.title_en} is {round(total, 1):g} out of 100.",
            f"Strongest area: {COMPONENT_NAMES[best][i]} ({round(components[best]['score'], 1):g}/100).",
            f"Weakest area: {COMPONENT_NAMES[worst][i]} ({round(components[worst]['score'], 1):g}/100).",
        ]
        for n, f in enumerate(fixes, 1):
            lines.append(f"{n}. {f['title_en']} (+{round(f['gain'], 1):g})")
    return lines
