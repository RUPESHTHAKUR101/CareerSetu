"""Build db/seeds/market_corpus.json: a SAMPLE corpus of job-posting texts for the market-adaptive scoring demo.

    python -m scripts.build_market_corpus        (from backend/)

These are written for the demo from each role's skill list with a fixed random seed; they are NOT real postings and
the file says so ("is_sample": true). The UI labels any snapshot built from it "Sample corpus for the demo".
`HOT` lists, per role, skills the sample emphasises, so the demo shows how weights move (within +/-30%).
"""
from __future__ import annotations

import json
import random
from pathlib import Path

SEEDS = Path(__file__).resolve().parents[2] / "db" / "seeds"
CITIES = ["Guwahati", "Dibrugarh", "Jorhat", "Tezpur", "Silchar", "Kolkata", "Bengaluru", "Remote"]
HOT = {
    "Data Analyst": ["Power BI", "SQL", "Python"],
    "Software Developer": ["Git", "REST APIs", "Docker"],
    "Web Developer": ["React", "JavaScript", "Responsive Design"],
    "UI/UX Designer": ["Figma", "Prototyping", "User Research"],
    "ML Engineer": ["PyTorch", "MLOps", "Python"],
    "DevOps / Cloud Engineer": ["Kubernetes", "Terraform", "AWS"],
    "QA / Test Engineer": ["Selenium", "API Testing", "SQL"],
    "Cybersecurity Analyst": ["SIEM", "Incident Response", "Linux"],
    "Digital Marketing Executive": ["Social Media Marketing", "Google Ads", "Google Analytics"],
    "Content Writer": ["SEO", "Editing and Proofreading", "Assamese Language"],
    "Civil Engineer": ["AutoCAD", "Estimation and Costing", "STAAD.Pro"],
    "Electrical Engineer": ["PLC and SCADA", "Power Systems", "Electrical Safety"],
    "Mechanical Engineer": ["AutoCAD", "SolidWorks", "Quality Control"],
    "Customer Support Executive (BPO)": ["Communication", "CRM Software", "Hindi"],
}
# Exam-based roles (APSC CCE, Oil India GT, Bank PO/Clerk, SSC CGL, Railway NTPC, Teacher, Tea Estate) are not
# calibrated from postings: their syllabus is set by the notifying body, not by market demand.
SKIP = {"APSC CCE", "Oil India Graduate Trainee", "Bank PO", "Bank Clerk (IBPS)", "SSC CGL", "Railway NTPC",
        "School Teacher (TET / B.Ed)", "Tea Estate Assistant Manager"}
TEMPLATES = [
    "{title} ({level}) - {city}.\nWe are looking for a {title} to join a growing team.\nRequired: {must}.\nGood to have: {nice}.",
    "Hiring: {level} {title}, {city}.\nYou will work with {must}. Experience with {nice} is a plus.",
    "{title} - {city} ({level}).\nMust know {must}.\nNice to have: {nice}.\nFreshers with projects may apply.",
]


def main() -> None:
    roles = json.loads((SEEDS / "roles.json").read_text(encoding="utf-8"))["roles"]
    rnd = random.Random(2026)
    postings = []
    for r in roles:
        if r["title_en"] in SKIP:
            continue
        hot = set(HOT.get(r["title_en"], []))
        names = [n for n, _, _ in r["skills"]]
        for i in range(12):
            picked = [n for n in names if rnd.random() < (0.9 if n in hot else 0.35)]
            must = [n for n in picked if n in hot or rnd.random() < 0.5] or names[:2]
            nice = [n for n in picked if n not in must] or names[-2:]
            postings.append({"role": r["title_en"], "title": r["title_en"], "url": None,
                             "text": rnd.choice(TEMPLATES).format(title=r["title_en"], city=rnd.choice(CITIES),
                                                                  level=rnd.choice(["Fresher", "Trainee", "Junior"]),
                                                                  must=", ".join(must), nice=", ".join(nice))})
    out = {"is_sample": True,
           "note": "Sample corpus for the Career Setu demo. Written from each role's skill list with a fixed seed; "
                   "not real job postings and not live market data.",
           "postings": postings}
    (SEEDS / "market_corpus.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                              newline="\n")
    print(f"market_corpus.json: {len(postings)} sample postings for {len({p['role'] for p in postings})} roles")


if __name__ == "__main__":
    main()
