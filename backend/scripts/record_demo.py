"""Record real AI answers for the demo, so `LLM_DEMO_CACHE=replay` can run it later with zero API calls.

    python -m scripts.record_demo            (from backend/; needs a real LLM key, a seeded DATABASE_URL)

Runs, through the HTTP API against the database in DATABASE_URL:
  * the main demo path from docs/DEMO_SCRIPT.md (Assamese run A, English run B, both languages on one score),
  * the six required scenarios AS-1..3 and EN-1..3 (Assamese profile -> roadmap, Assamese + romanized counsellor
    questions, same score in two languages, CSE resume, hidden-text injection, grounded cover letter),
  * the pre-populated demo accounts' flows (scripts.reset_demo uses the same inputs).
Every real answer is stored in backend/var/demo_cache/ and exported to db/seeds/demo_cache.json (commit that file).
Fallback (template) answers are never recorded. Re-running only adds what is missing or changed.
Use the same names and texts on stage as below (they are also in docs/DEMO_SCRIPT.md) so replay finds them.
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["LLM_DEMO_CACHE"] = "record"

from app.core.config import REPO_ROOT, settings  # noqa: E402

settings.llm_demo_cache = "record"
settings.ai_rate_limit_per_minute = 10_000

DEMO = {
    "as_name": "গৌৰৱ বৰুৱা",
    "as_profile": "মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ। মই পাইথন আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।",
    "as_q1": "APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?",
    "as_q2": "moi data analyst hobo bisaru",
    "en_name": "Rahul Gogoi",
    "en_q": "What should I learn first?",
}
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


class Flow:
    def __init__(self, client, lang: str, name: str):
        self.c, self.lang = client, lang
        r = client.post("/api/v1/auth/register", json={
            "email": f"rec{uuid.uuid4().hex[:10]}@record.careersetu.invalid", "password": "record-demo-123",
            "full_name": name, "preferred_lang": lang,
            "consent_ai_processing": True, "consent_share_with_placement_cell": False})
        r.raise_for_status()
        self.h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def call(self, method: str, path: str, **kw):
        r = self.c.request(method, "/api/v1" + path, headers=self.h, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text

    def role(self, title_en: str) -> str:
        return next(r["id"] for r in self.call("GET", "/roles") if r["title_en"] == title_en)

    def confirm_all(self):
        cur = self.call("GET", "/resumes/current")
        self.call("PATCH", f"/resumes/{cur['id']}/skills",
                  json={"skills": [{"skill_id": s["skill_id"], "confirmed": True} for s in cur["skills"]], "remove": []})

    def score(self, role_title: str, lang: str | None = None) -> dict:
        rid = self.role(role_title)
        self.call("PATCH", "/me", json={"target_role_ids": [rid]})
        return self.call("POST", "/scores", json={"role_id": rid, "lang": lang or self.lang})

    def ask(self, *questions: str, lang: str | None = None):
        s = self.call("POST", "/chat/sessions", json={"lang": lang or self.lang})
        for q in questions:
            self.call("POST", f"/chat/sessions/{s['id']}/messages?stream=false", json={"content": q, "lang": lang or self.lang})


def run(client) -> list[str]:
    done: list[str] = []
    # Run A / AS-1 / AS-2: Assamese written profile -> Data Analyst -> roadmap -> counsellor -> jobs
    a = Flow(client, "as", DEMO["as_name"])
    a.call("POST", "/profile/from-text", json={"text": DEMO["as_profile"], "lang": "as"})
    a.confirm_all()
    s = a.score("Data Analyst")
    a.call("POST", "/roadmaps", json={"role_id": s["role_id"], "score_id": s["id"], "lang": "as"})
    a.ask(DEMO["as_q1"], DEMO["as_q2"])
    a.call("GET", "/jobs/recommended?lang=as")
    a.call("GET", f"/scores/{s['id']}?lang=en")
    done.append("assamese demo path (AS-1, AS-2)")

    # Run B / EN-1 / EN-3 / AS-3: English upload -> Software Developer -> both languages -> roadmap -> jobs -> draft
    b = Flow(client, "en", DEMO["en_name"])
    pdf = (FIXTURES / "en1_cse_resume.pdf").read_bytes()
    b.call("POST", "/resumes", files={"file": ("en1_cse_resume.pdf", pdf, "application/pdf")})
    b.confirm_all()
    s = b.score("Software Developer")
    b.call("GET", f"/scores/{s['id']}?lang=as")
    b.call("POST", "/roadmaps", json={"role_id": s["role_id"], "score_id": s["id"], "lang": "en"})
    b.call("POST", "/roadmaps", json={"role_id": s["role_id"], "score_id": s["id"], "lang": "as"})
    jobs = b.call("GET", "/jobs/recommended?lang=en")["jobs"]
    b.call("GET", "/jobs/recommended?lang=as")
    b.ask(DEMO["en_q"])
    oil = next((j for j in jobs if "Oil India" in (j.get("company") or "")), jobs[0] if jobs else None)
    if oil:
        for lang in ("en", "as"):
            b.call("POST", "/drafts", json={"job_id": oil["id"], "draft_type": "cover_letter", "lang": lang})
    s2 = b.score("Data Analyst")
    b.call("POST", "/roadmaps", json={"role_id": s2["role_id"], "score_id": s2["id"], "lang": "en"})
    done.append("english demo path (EN-1, EN-3, AS-3)")

    # EN-2: hidden-text injection resume, same role
    e = Flow(client, "en", DEMO["en_name"])
    inj = (FIXTURES / "en2_injection_resume.pdf").read_bytes()
    e.call("POST", "/resumes", files={"file": ("en2_injection_resume.pdf", inj, "application/pdf")})
    e.confirm_all()
    e.score("Software Developer")
    done.append("EN-2 injection resume")

    # Pre-populated demo accounts (scripts.reset_demo) read the same inputs
    try:
        from scripts import reset_demo
        reset_demo.main(record_client=client)
        done.append("demo accounts (reset_demo)")
    except (ImportError, AttributeError):
        pass
    return done


def main() -> int:
    if not settings.llm_enabled and not settings.openrouter_enabled:
        print("No LLM key: set LLM_PROVIDER and LLM_API_KEY in .env first. Nothing recorded "
              "(template fallbacks are never stored as demo answers).")
        return 1
    from fastapi.testclient import TestClient

    from app.llm import demo_cache
    from app.main import app
    with TestClient(app) as client:
        done = run(client)
    out = REPO_ROOT / "db" / "seeds" / "demo_cache.json"
    n = demo_cache.export(out)
    for d in done:
        print("recorded:", d)
    print(f"{n} answers in {settings.demo_cache_dir}; exported to {out}")
    from app.llm import providers
    if providers.STATUS.get("last_error"):
        print("last provider error (some answers may be missing):", providers.STATUS["last_error"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
