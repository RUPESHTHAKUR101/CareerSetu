"""Deterministic, safe fallbacks: one per gateway task.

Used when LLM_PROVIDER=mock (tests, no-key demos), when the provider errors, or when its JSON fails validation
twice (spec 12.2: "failure falls back to a safe message, never a broken screen"). They only rearrange facts
they are given, in the requested language; they never invent facts.
Assamese strings are listed in docs/ASSAMESE_REVIEW.md.
"""
from __future__ import annotations

import re
import unicodedata

from ..scoring import rubric_fallback as rf
from ..translit.rules import transliterate_word

_LINE_NO = re.compile(r"^(\d+):\s?(.*)$")


def _strip_numbers(lines: list[str]) -> list[str]:
    out = []
    for ln in lines:
        m = _LINE_NO.match(ln)
        out.append(m.group(2) if m else ln)
    return out


# ── extraction ──────────────────────────────────────────────────────────────
DEGREES = [
    (r"\bb\.?\s?tech\b|বি\.?\s?টেক", "B.Tech"), (r"\bm\.?\s?tech\b", "M.Tech"), (r"\bbca\b|বি\s?চি\s?এ", "BCA"),
    (r"\bmca\b", "MCA"), (r"\bb\.?\s?sc\b|বি\.?\s?এছচি|বিজ্ঞান\s*স্নাতক", "B.Sc"), (r"\bm\.?\s?sc\b", "M.Sc"),
    (r"\bb\.?\s?com\b|বি\.?\s?কম", "B.Com"), (r"\bmba\b", "MBA"), (r"\bb\.?\s?a\b(?!\w)|কলা\s*স্নাতক", "BA"),
    (r"\bb\.?\s?e\b(?!\w)", "B.E"),
]
BRANCHES = [
    (r"computer\s*science|\bcse\b|কম্পিউটাৰ\s*বিজ্ঞান|kompiutar|computer", "Computer Science"),
    (r"information\s*technology|\bit\b(?=\s)|তথ্য\s*প্ৰযুক্তি", "Information Technology"),
    (r"electronics|\bece\b|ইলেক্ট্ৰনিক্স", "Electronics"), (r"mechanical|মেকানিকেল", "Mechanical Engineering"),
    (r"civil|চিভিল", "Civil Engineering"), (r"petroleum|পেট্ৰ'লিয়াম|পেট্ৰোলিয়াম", "Petroleum Engineering"),
    (r"commerce|বাণিজ্য", "Commerce"), (r"economics|অৰ্থনীতি", "Economics"), (r"english|ইংৰাজী", "English"),
    (r"chemistry|ৰসায়ন", "Chemistry"), (r"physics|পদাৰ্থ", "Physics"), (r"mathematics|\bmaths?\b|গণিত", "Mathematics"),
    (r"tea\s*husbandry|চাহ", "Tea Husbandry"), (r"agricultur|কৃষি", "Agriculture"),
]
INSTITUTIONS = [
    (r"dibrugarh\s*university|ডিব্ৰুগড়\s*বিশ্ববিদ্যালয়|dibrugarh\s*bishwabidyalay|dibrugarh\s*biswabidyalay", "Dibrugarh University"),
    (r"duiet|dibrugarh\s*university\s*institute\s*of\s*engineering", "DUIET, Dibrugarh University"),
    (r"gauhati\s*university|গুৱাহাটী\s*বিশ্ববিদ্যালয়", "Gauhati University"),
    (r"tezpur\s*university|তেজপুৰ\s*বিশ্ববিদ্যালয়", "Tezpur University"),
    (r"cotton\s*university|কটন\s*বিশ্ববিদ্যালয়", "Cotton University"),
    (r"iit\s*guwahati", "IIT Guwahati"), (r"assam\s*agricultural\s*university|অসম\s*কৃষি", "Assam Agricultural University"),
]


def _n(s: str) -> str:
    # Inputs are NFC (য়, ড় stay decomposed: composition exclusions); normalise our literals the same way.
    return unicodedata.normalize("NFC", s or "")


def _first(pats, text: str) -> str | None:
    text = _n(text)
    for p, name in pats:
        if re.search(_n(p), text, re.IGNORECASE):
            return name
    return None


def _year(text: str) -> int | None:
    m = re.findall(r"\b(20[1-3]\d)\b", text)
    return int(max(m)) if m else None


def resume_extract(inputs: dict, lang: str) -> dict:
    text = "\n".join(_strip_numbers(inputs.get("lines", [])))
    edu = []
    deg, br, inst = _first(DEGREES, text), _first(BRANCHES, text), _first(INSTITUTIONS, text)
    if deg or br or inst:
        edu.append({"degree": deg, "branch": br, "institution": inst, "year": _year(text)})
    return {"skills": [], "education": edu, "interests": [], "target_roles": []}


ROLE_KEYWORDS = {
    "Data Analyst": ["data analyst", "ডাটা এনালিষ্ট", "ডেটা এনালিষ্ট", "data analytics", "এনালিষ্ট"],
    "Software Developer": ["software developer", "software engineer", "ছফ্টৱেৰ", "programmer", "developer"],
    "Web Developer": ["web developer", "ৱেব ডেভেলপাৰ", "frontend", "website"],
    "APSC CCE": ["apsc", "cce", "এ পি এছ চি", "civil service", "অসম লোকসেৱা"],
    "Oil India Graduate Trainee": ["oil india", "অইল ইণ্ডিয়া", "graduate trainee", "psu"],
    "Bank PO": ["bank po", "probationary officer", "বেংক", "ibps", "sbi po"],
    "Tea Estate Assistant Manager": ["tea estate", "চাহ বাগিচা", "tea garden", "assistant manager"],
    "UI/UX Designer": ["ui/ux", "ux designer", "ui designer", "figma", "ডিজাইনাৰ"],
}


def match_role(text: str, roles: list[dict]) -> str | None:
    low = _n(text).lower()
    for r in roles:
        for kw in [r.get("title_en", ""), r.get("title_as", ""), *ROLE_KEYWORDS.get(r.get("title_en", ""), [])]:
            if kw and _n(kw).lower() in low:
                return r["id"]
    return None


def profile_from_text(inputs: dict, lang: str) -> dict:
    text = inputs.get("text", "")
    if inputs.get("input_kind") == "romanized_as":
        text = text + "\n" + " ".join((transliterate_word(w, 1) or [w])[0] for w in text.split())
    deg, br, inst = _first(DEGREES, text), _first(BRANCHES, text), _first(INSTITUTIONS, text)
    if not deg and br in ("Computer Science", "Physics", "Chemistry", "Mathematics") and re.search(r"বিজ্ঞান|science", text, re.I):
        deg = "B.Sc"
    role_id = match_role(text, inputs.get("roles", []))
    role_title = next((r["title_en"] for r in inputs.get("roles", []) if r["id"] == role_id), None)
    parts = [p for p in (deg, br) if p]
    summary = "Student" + (f" of {' '.join(parts)}" if parts else "") + (f" at {inst}" if inst else "")
    if role_title:
        summary += f" who wants to become a {role_title}"
    return {"degree": deg, "branch": br, "institution": inst, "grad_year": _year(text), "skills": [],
            "interests": [], "target_role_id": role_id, "summary_en": summary + "."}


def score_rubric(inputs: dict, lang: str) -> dict:
    lines = _strip_numbers(inputs.get("lines", []))
    evidence = {s["skill_id"]: rf.evidence_score(s.get("evidence_line")) for s in inputs.get("skills", [])}
    return {"evidence": evidence, "recency_depth": rf.recency_depth_score(lines), "clarity": rf.clarity_score(lines)}


def score_explain(inputs: dict, lang: str) -> str:
    return "\n".join(inputs.get("summary_lines", {}).get(lang, []))


# ── roadmap ─────────────────────────────────────────────────────────────────
def roadmap(inputs: dict, lang: str) -> dict:
    weeks = int(inputs.get("weeks", 8))
    gaps = inputs.get("gaps", {})
    queue = [(g, True) for g in gaps.get("must_have", [])] + [(g, False) for g in gaps.get("nice_to_have", [])]
    role = inputs.get("role", "")
    plan = []
    project_week = weeks  # last week is always the portfolio week
    for w in range(1, weeks + 1):
        if w == project_week or not queue:
            focus = "Portfolio project"
            if lang == "as":
                goals = [f"{role} পদৰ বাবে শিকা দক্ষতাবোৰ ব্যৱহাৰ কৰি এটা সৰু প্ৰকল্প সম্পূৰ্ণ কৰক",
                         "প্ৰকল্পটো GitHub ত ৰাখক আৰু ৰিজিউমত যোগ কৰক"]
                outcome = "ৰিজিউমত দেখুৱাব পৰা এটা সম্পূৰ্ণ প্ৰকল্প"
            else:
                goals = [f"Finish a small project for the {role} role using the skills you learned",
                         "Put it on GitHub and add it to your resume"]
                outcome = "One finished project you can show on your resume"
            plan.append({"week": w, "focus": focus, "goals": goals, "resources": [], "outcome": outcome})
            continue
        g, must = queue.pop(0)
        skill = g["skill"]
        if lang == "as":
            goals = [f"{skill} ৰ মূল ধাৰণাবোৰ শিকক", f"{skill} ব্যৱহাৰ কৰি অনুশীলনী সমাধান কৰক",
                     "শিকা কথাখিনি চুটিকৈ টোকা কৰি ৰাখক"]
            outcome = f"{skill} ৰে কৰা এটা সৰু কাম, যিটো দেখুৱাব পাৰি"
        else:
            goals = [f"Learn the core ideas of {skill}", f"Solve practice exercises using {skill}",
                     "Write short notes on what you learned"]
            outcome = f"A small piece of work done with {skill} that you can show"
        plan.append({"week": w, "focus": skill, "goals": goals, "resources": g.get("resources", [])[:3],
                     "outcome": outcome})
    if lang == "as":
        summary = (f"{role} পদৰ বাবে আপোনাৰ {len(gaps.get('must_have', []))} টা অত্যাৱশ্যকীয় আৰু "
                   f"{len(gaps.get('nice_to_have', []))} টা সহায়ক দক্ষতাৰ অভাৱ আছে। এই {weeks} সপ্তাহৰ পৰিকল্পনাই "
                   "প্ৰথমে অত্যাৱশ্যকীয় দক্ষতাবোৰ সামৰে।")
    else:
        summary = (f"For the {role} role you are missing {len(gaps.get('must_have', []))} must-have and "
                   f"{len(gaps.get('nice_to_have', []))} nice-to-have skills. This {weeks}-week plan covers the "
                   "must-have skills first.")
    return {"summary": summary, "plan": plan}


# ── counsellor ──────────────────────────────────────────────────────────────
def counsellor(inputs: dict, lang: str) -> str:
    role = (inputs.get("role") or {}).get("title") or ""
    missing = [m["name_en"] for m in (inputs.get("role") or {}).get("missing", [])][:3]
    fixes = [(f.get("title_as") if lang == "as" else f.get("title_en")) for f in ((inputs.get("score") or {}).get("top_fixes") or [])][:3]
    q = (inputs.get("question") or "").lower()
    exam = any(k in q for k in ("apsc", "exam", "পৰীক্ষা", "porikha", "porikkha", "cce"))
    if lang == "as":
        lines = []
        if exam:
            lines += ["APSC CCE ৰ বাবে প্ৰস্তুতিৰ কেইটামান পদক্ষেপ:",
                      "1. apsc.nic.in ৰ পৰা শেহতীয়া জাননী আৰু পাঠ্যক্ৰম ডাউনলোড কৰি পঢ়ক।",
                      "2. প্ৰতিদিনে বাতৰি কাকত পঢ়ক আৰু অসমৰ ইতিহাস, ভূগোল আৰু অৰ্থনীতিৰ টোকা বনাওক।",
                      "3. যোৱা বছৰবোৰৰ প্ৰশ্নকাকত সমাধান কৰক আৰু সপ্তাহত এটা মক টেষ্ট দিয়ক।",
                      "পৰীক্ষাৰ তাৰিখ বা আসন সংখ্যাৰ তথ্য মোৰ ওচৰত নাই; চৰকাৰী ৱেবছাইটত চাওক।"]
        else:
            if role:
                lines.append(f"{role} পদৰ বাবে আপোনাৰ পৰৱৰ্তী পদক্ষেপ:")
            for i, f in enumerate(fixes, 1):
                lines.append(f"{i}. {f}")
            if missing:
                lines.append("শিকিবলগীয়া দক্ষতা: " + ", ".join(missing) + "।")
            if not lines:
                lines.append("আপোনাৰ প্ৰ'ফাইল আৰু লক্ষ্য পদ বাছি লওক, তেতিয়া মই সঠিক পৰামৰ্শ দিব পাৰিম।")
        lines.append("ব্যৱহৃত তথ্য: profile, score.top_fixes, role")
    else:
        lines = []
        if exam:
            lines += ["A few steps to prepare for APSC CCE:",
                      "1. Download the latest notification and syllabus from apsc.nic.in and read it fully.",
                      "2. Read a newspaper daily and keep notes on Assam history, geography and economy.",
                      "3. Solve previous years' papers and take one mock test every week.",
                      "I do not have exam dates or vacancy numbers; please check the official website."]
        else:
            if role:
                lines.append(f"Your next steps for the {role} role:")
            for i, f in enumerate(fixes, 1):
                lines.append(f"{i}. {f}")
            if missing:
                lines.append("Skills to learn: " + ", ".join(missing) + ".")
            if not lines:
                lines.append("Pick a target role and add your profile, and I can give you specific advice.")
        lines.append("Used: profile, score.top_fixes, role")
    return "\n".join(lines)


def job_reasons(inputs: dict, lang: str) -> dict:
    out = []
    for j in inputs.get("jobs", []):
        matched = ", ".join(j.get("matched_skills", [])[:3])
        missing = j.get("missing_skills", [])
        if lang == "as":
            l1 = f"আপোনাৰ {matched} দক্ষতা এই কামৰ লগত মিলে।" if matched else "এই কামটো আপোনাৰ লক্ষ্য পদৰ লগত সম্পৰ্কিত।"
            l2 = f"আবেদন কৰাৰ আগতে {missing[0]} শিকক।" if missing else "এতিয়াই আবেদন কৰক।"
        else:
            l1 = f"Your {matched} skills match this job." if matched else "This job is related to your target role."
            l2 = f"Learn {missing[0]} before you apply." if missing else "Apply now."
        out.append({"id": j["id"], "reason": l1 + "\n" + l2})
    return {"reasons": out}


def draft(inputs: dict, lang: str) -> dict:
    lines = inputs.get("resume_lines", [])
    job = inputs.get("job", {})
    name = inputs.get("student_name", "")
    picked: list[tuple[int, str]] = []
    for ln in lines:
        m = _LINE_NO.match(ln)
        if not m:
            continue
        no, text = int(m.group(1)), m.group(2).strip()
        if len(text) > 25 and rf.evidence_score(text) >= 3:
            picked.append((no, text.lstrip("•-* ")))
        if len(picked) == 3:
            break
    if lang == "as":
        opening = (f"মাননীয় নিযুক্তি বিষয়া,\n\n{job.get('company', '')} ৰ {job.get('title', '')} পদৰ বাবে মই আবেদন কৰিছোঁ।")
        body_lines = [f"মোৰ ৰিজিউমত উল্লেখ থকা অনুসৰি: {t}" for _, t in picked]
        closing = f"এই সুযোগৰ বাবে আপোনাক ধন্যবাদ জনালোঁ।\n\nইতি,\n{name}"
        claims = [{"claim": t, "line": no} for no, t in picked]
    else:
        opening = (f"Dear Hiring Manager,\n\nI am applying for the {job.get('title', '')} position at "
                   f"{job.get('company', '')}.")
        body_lines = [f"From my resume: {t}" for _, t in picked]
        closing = f"Thank you for considering my application.\n\nSincerely,\n{name}"
        claims = [{"claim": t, "line": no} for no, t in picked]
    body = opening + "\n\n" + "\n".join(body_lines) + "\n\n" + closing
    return {"body": body, "claims": claims}


def translit(inputs: dict, lang: str) -> dict:
    words = (inputs.get("text") or "").split()
    if len(words) <= 1:
        return {"candidates": transliterate_word(inputs.get("text", ""), int(inputs.get("topk", 4)))}
    return {"candidates": [" ".join((transliterate_word(w, 1) or [w])[0] for w in words)]}


OUTREACH_TEXT = {
    # draft_type: (en subject, as subject, en opening, as opening, en close, as close)
    "cold_email": ("Interest in roles at {company}", "{company} ত কামৰ সুযোগৰ বিষয়ে",
                   "Hello,\n\nI am a student interested in the {title} role at {company}.",
                   "নমস্কাৰ,\n\nমই {company} ৰ {title} পদৰ প্ৰতি আগ্ৰহী এজন ছাত্ৰ/ছাত্ৰী।",
                   "I would be glad to share more details. Thank you for your time.",
                   "অধিক তথ্য দিবলৈ মই সাজু। আপোনাৰ সময়ৰ বাবে ধন্যবাদ।"),
    "referral_request": ("Referral request: {title} at {company}", "প্ৰেৰণৰ অনুৰোধ: {company} ৰ {title}",
                         "Hello,\n\nI am applying for the {title} role at {company} and would be grateful for a referral.",
                         "নমস্কাৰ,\n\nমই {company} ৰ {title} পদৰ বাবে আবেদন কৰিছোঁ আৰু আপোনাৰ পৰা এটা প্ৰেৰণ (referral) পালে উপকৃত হ'ম।",
                         "Thank you for considering this.", "এই অনুৰোধ বিবেচনা কৰাৰ বাবে ধন্যবাদ।"),
    "follow_up": ("Following up on my application: {title}", "মোৰ আবেদনৰ বিষয়ে: {title}",
                  "Hello,\n\nI recently applied for the {title} role at {company} and wanted to follow up.",
                  "নমস্কাৰ,\n\nমই শেহতীয়াকৈ {company} ৰ {title} পদৰ বাবে আবেদন কৰিছিলোঁ, সেই বিষয়ে খবৰ ল'বলৈ লিখিছোঁ।",
                  "I remain very interested in the role. Thank you.", "এই পদৰ প্ৰতি মোৰ আগ্ৰহ এতিয়াও আছে। ধন্যবাদ।"),
    "thank_you": ("Thank you: {title} interview", "ধন্যবাদ: {title} সাক্ষাৎকাৰ",
                  "Hello,\n\nThank you for the opportunity to interview for the {title} role at {company}.",
                  "নমস্কাৰ,\n\n{company} ৰ {title} পদৰ সাক্ষাৎকাৰৰ সুযোগ দিয়াৰ বাবে ধন্যবাদ।",
                  "I look forward to hearing from you.", "আপোনাৰ উত্তৰৰ অপেক্ষাত থাকিম।"),
}


def outreach(inputs: dict, lang: str) -> dict:
    kind = inputs.get("draft_type", "cover_letter")
    if kind == "cover_letter":
        return {"subject": None, **draft(inputs, lang)}
    job = inputs.get("job", {}) or {}
    fmt = {"company": job.get("company") or ("the company" if lang != "as" else "প্ৰতিষ্ঠানটো"),
           "title": job.get("title") or ("this role" if lang != "as" else "এই পদ")}
    base = draft(inputs, lang)
    claims = base["claims"][:2]
    name = inputs.get("student_name", "")
    if kind == "linkedin_note":
        skills = "; ".join(c["claim"][:60] for c in claims[:1])
        body = (f"নমস্কাৰ, মই {name}। {fmt['company']} ৰ কামৰ প্ৰতি মোৰ আগ্ৰহ আছে। {skills}"
                if lang == "as" else f"Hello, I am {name}. I am interested in work at {fmt['company']}. {skills}")
        return {"subject": None, "body": body[:300], "claims": claims[:1]}
    t = OUTREACH_TEXT.get(kind, OUTREACH_TEXT["cold_email"])
    i = 1 if lang == "as" else 0
    lines = [(f"মোৰ ৰিজিউমত আছে: {c['claim']}" if lang == "as" else f"From my resume: {c['claim']}") for c in claims]
    body = t[2 + i].format(**fmt) + "\n\n" + "\n".join(lines) + "\n\n" + t[4 + i] + f"\n\n{name}"
    return {"subject": t[i].format(**fmt), "body": body, "claims": claims}


def career_reasons(inputs: dict, lang: str) -> dict:
    out = []
    for r in inputs.get("roles", []):
        have = ", ".join(r.get("matched_skills", [])[:2])
        miss = (r.get("missing_must_have") or [None])[0]
        if lang == "as":
            a = f"আপোনাৰ {have} দক্ষতা এই পথৰ লগত মিলে।" if have else "এই পথৰ বাবে নতুনকৈ আৰম্ভ কৰিব লাগিব।"
            b = f" পৰৱৰ্তী শিকিবলগীয়া: {miss}।" if miss else ""
        else:
            a = f"Your {have} skills fit this path." if have else "This path needs a fresh start."
            b = f" Learn next: {miss}." if miss else ""
        out.append({"id": r["id"], "reason": a + b})
    return {"reasons": out}


INTERVIEW_Q = {
    "en": [("Tell me about yourself and why you want to work as a {role}.", "Course, one project, and why this role."),
           ("Which of your skills is strongest for this role? Give one example of using {skill}.", "A specific task, what you did, the result."),
           ("Describe a project you are proud of. What was your part?", "Your own contribution, tools used, what you learned."),
           ("A deadline is close and a task is not working. What do you do?", "Stay calm, break it down, ask for help early."),
           ("How are you learning {missing}?", "A concrete plan: resource, practice, timeline.")],
    "as": [("নিজৰ বিষয়ে কওক আৰু আপুনি কিয় {role} হিচাপে কাম কৰিব বিচাৰে?", "পাঠ্যক্ৰম, এটা প্ৰজেক্ট আৰু এই পদ কিয়।"),
           ("এই পদৰ বাবে আপোনাৰ আটাইতকৈ শক্তিশালী দক্ষতা কোনটো? {skill} ব্যৱহাৰৰ এটা উদাহৰণ দিয়ক।", "নিৰ্দিষ্ট কাম, আপুনি কি কৰিলে, ফলাফল কি হ'ল।"),
           ("আপুনি গৌৰৱ কৰা এটা প্ৰজেক্টৰ কথা কওক। তাত আপোনাৰ ভূমিকা কি আছিল?", "নিজৰ অৱদান, ব্যৱহৃত সঁজুলি, কি শিকিলে।"),
           ("সময়সীমা ওচৰ চাপিছে আৰু এটা কাম হোৱা নাই। আপুনি কি কৰিব?", "শান্ত থাকক, কামটো ভাগ কৰক, সোনকালে সহায় বিচাৰক।"),
           ("আপুনি {missing} কেনেকৈ শিকি আছে?", "এটা নিৰ্দিষ্ট পৰিকল্পনা: সমল, অনুশীলন, সময়।")],
}


def interview_questions(inputs: dict, lang: str) -> dict:
    fmt = {"role": inputs.get("role", ""), "skill": (inputs.get("skills") or ["Excel"])[0],
           "missing": (inputs.get("missing") or ["a new skill"])[0]}
    qs = [{"question": q.format(**fmt), "tip": tip} for q, tip in INTERVIEW_Q["as" if lang == "as" else "en"]]
    return {"questions": qs[: int(inputs.get("n", 5))]}


def interview_feedback(inputs: dict, lang: str) -> dict:
    words = len((inputs.get("answer") or "").split())
    rating = 1 if words < 3 else 2 if words < 15 else 3 if words < 40 else 4
    if lang == "as":
        fb = ("উত্তৰটো চুটি আছিল। এটা নিৰ্দিষ্ট উদাহৰণ আৰু ফলাফল যোগ কৰক।" if rating <= 2
              else "আপুনি প্ৰশ্নটোৰ উত্তৰ দিছে। পৰিস্থিতি, আপোনাৰ কাম আৰু ফলাফল এই ক্ৰমত কওক।")
    else:
        fb = ("The answer was short. Add one specific example and its result." if rating <= 2
              else "You answered the question. Tell it in order: situation, what you did, and the result.")
    return {"rating": rating, "feedback": fb, "better_answer": ""}


FALLBACKS = {
    "outreach": outreach,
    "career_reasons": career_reasons,
    "interview_questions": interview_questions,
    "interview_feedback": interview_feedback,
    "resume_extract": resume_extract,
    "profile_from_text": profile_from_text,
    "score_rubric": score_rubric,
    "score_explain": score_explain,
    "roadmap": roadmap,
    "counsellor": counsellor,
    "job_reasons": job_reasons,
    "draft": draft,
    "translit": translit,
}
