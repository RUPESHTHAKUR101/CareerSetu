"""Live smoke test of the full student journey against the running stack's database and the REAL external services
(FreeHire always; OpenRouter when OPENROUTER_API_KEY is set, else labelled offline AI). Creates one throw-away
student and prints what each step returned.

    python -m scripts.live_smoke [--lang as|en]
"""
from __future__ import annotations

import json
import sys
import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from tests.fixtures.make_fixtures import cse_resume_pdf


def main() -> None:
    lang = "as" if "--lang" in sys.argv and sys.argv[sys.argv.index("--lang") + 1] == "as" else "en"
    settings.email_dev_echo = True
    c = TestClient(app)
    email = f"smoke{uuid.uuid4().hex[:8]}@example.com"
    r = c.post("/api/v1/auth/register", json={"email": email, "password": "smoke1234", "confirm_password": "smoke1234",
                                              "full_name": "Smoke Test", "preferred_lang": lang,
                                              "consent_ai_processing": True})
    r.raise_for_status()
    t = r.json()
    h = {"Authorization": f"Bearer {t['access_token']}"}
    print("1 register: verified =", t["user"]["email_verified"], "| delivery =", t.get("verification", {}).get("delivery"))
    if not t["user"]["email_verified"]:
        v = c.post("/api/v1/auth/verify-email", headers=h, json={"code": t["verification"]["dev_code"]})
        print("2 verify:", v.status_code, v.json().get("email_verified"))
    up = c.post("/api/v1/resumes", headers=h, files={"file": ("resume.pdf", cse_resume_pdf(), "application/pdf")})
    print("3 upload:", up.status_code, "skills:", [s["name_en"] for s in up.json().get("skills", [])][:10],
          "| ai:", up.json().get("parsed", {}).get("input_kind"), )
    af = c.post("/api/v1/profile/autofill", headers=h, json={}).json()
    print("4 autofill:", [(f["key"], f["status"], f["uncertain"]) for f in af["fields"]][:12])
    roles = {x["title_en"]: x["id"] for x in c.get("/api/v1/roles").json()}
    c.put("/api/v1/profile", headers=h, json={"target_role_ids": [roles["Software Developer"]], "cgpa": 8.0,
                                              "cgpa_scale": 10, "job_type": "both", "work_locations": ["Guwahati"]})
    rec = c.get(f"/api/v1/recommendations/roles?lang={lang}", headers=h).json()
    print("5 recommendations:", [(x["title_en"], x["fit"]) for x in rec["roles"]], "| source:", rec["source"],
          "| error:", rec.get("ai_error"))
    print("   advice[0]:", json.dumps(rec["roles"][0].get("advice"), ensure_ascii=False)[:400])
    gap = c.get(f"/api/v1/skill-gap/{roles['Software Developer']}?lang={lang}", headers=h).json()
    print("6 gap:", gap["skill_compatibility"], {k: [x["name_en"] for x in v] for k, v in gap["groups"].items()},
          "| ai:", gap["ai"]["source"], gap["ai"]["summary"][:200])
    rm = c.post("/api/v1/roadmaps", headers=h, json={"role_id": roles["Software Developer"], "lang": lang}).json()
    print("7 roadmap:", rm["total_weeks"], "weeks |", [(p["key"], p["duration_weeks"], len(p["goals"])) for p in rm["plan"]],
          "| source:", rm["source"])
    d = c.post("/api/v1/jobs/discover", headers=h, json={})
    print("8 FreeHire discover:", d.status_code, {k: d.json().get(k) for k in ("fetched", "created", "queries", "errors")})
    jobs = c.get(f"/api/v1/jobs/recommended?lang={lang}&limit=5", headers=h).json()
    for j in jobs["jobs"]:
        print(f"   {j['fit']:5.1f}%  {j['title'][:50]} | {j['company']} | {j['location']} | missing {j['missing_skills'][:3]}")
    print("   total ranked:", jobs["total"], "| empty_reason:", jobs["empty_reason"])
    dash = c.get(f"/api/v1/dashboard?lang={lang}", headers=h).json()
    print("9 dashboard measures:", dash["measures"], "| coverage:", dash["readiness"]["coverage"])
    print("   market:", {k: dash["market"][k] for k in ("relevant_jobs", "average_fit_top10")} if dash["market"] else None,
          "| demanded:", [x["skill"] for x in (dash["market"] or {}).get("most_demanded", [])][:6])
    print("   insights:", [x["title"] for x in dash["insights"]][:4])
    sid = c.post("/api/v1/chat/sessions", headers=h, json={"lang": lang}).json()["id"]
    q = "আমি Data Science নে Web Development বাছিম?" if lang == "as" else "Should I pursue Data Science or Web Development?"
    if lang == "as":
        q = "মই Data Science নে Web Development বাছি ল'ম?"
    ans = c.post(f"/api/v1/chat/sessions/{sid}/messages?stream=false", headers=h, json={"content": q, "lang": lang}).json()
    print("10 counsellor:", ans["source"], "| used:", ans["used"], "\n", ans["text"][:600])


if __name__ == "__main__":
    main()
