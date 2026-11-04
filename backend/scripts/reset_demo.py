"""Restore the demo accounts to a known state before going on stage.

    python -m scripts.reset_demo            # rich state: finished flows with progress, applications and drafts
    python -m scripts.reset_demo --clean    # clean state: the accounts exist with no resume, score or history

Rich state (after scripts.seed, scripts.seed_demo_cohort and, for the market panel, scripts.market_refresh):
  * student.as@demo.careersetu.in (অসমীয়া): written Assamese profile -> Data Analyst score -> Assamese roadmap with
    goals ticked across three days -> one counsellor answer -> two jobs in the tracker (saved, drafted).
  * student.en@demo.careersetu.in (English): EN-1 resume upload -> Software Developer score -> roadmap with progress ->
    applications at saved / applied / interview -> a cover letter and a cold email.
  * both students: three earlier assessment snapshots (labelled demo data) so the progress charts have a trend.
  * officer@demo.careersetu.in: unchanged (the cohort comes from scripts.seed_demo_cohort).
Everything goes through the normal API, so AI answers come from the live model, the demo cache, or labelled fallbacks.
"""
from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select, update  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Application, AssessmentSnapshot, ChatSession, OutreachDraft, Resume, Roadmap, RoadmapProgress,
    StudentProfile, User,
)

AS_EMAIL, EN_EMAIL = "student.as@demo.careersetu.in", "student.en@demo.careersetu.in"
AS_PROFILE = "মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ। মই পাইথন আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।"
AS_QUESTION = "APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?"
FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "en1_cse_resume.pdf"


def wipe(db, email: str) -> None:
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if not user:
        raise SystemExit(f"{email} not found: run python -m scripts.seed first")
    for model in (AssessmentSnapshot, Roadmap, ChatSession, OutreachDraft, Application, Resume):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(update(StudentProfile).where(StudentProfile.user_id == user.id).values(target_role_ids=[]))
    db.commit()


class Api:
    def __init__(self, client, email: str, password: str):
        self.c = client
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        self.h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def __call__(self, method: str, path: str, **kw):
        r = self.c.request(method, "/api/v1" + path, headers=self.h, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{method} {path}: {r.status_code} {r.text[:200]}")
        return r.json()

    def role(self, title: str) -> str:
        return next(r["id"] for r in self("GET", "/roles") if r["title_en"] == title)

    def confirm_all(self):
        cur = self("GET", "/resumes/current")
        self("PATCH", f"/resumes/{cur['id']}/skills",
             json={"skills": [{"skill_id": s["skill_id"], "confirmed": True} for s in cur["skills"]], "remove": []})


def tick(api: Api, roadmap: dict, goals: int) -> None:
    n = 0
    for w in roadmap["plan"]:
        for i, _ in enumerate(w.get("goals") or []):
            if n >= goals:
                return
            api("PUT", f"/roadmaps/{roadmap['id']}/progress", json={"week": int(w["week"]), "goal_index": i, "done": True})
            n += 1


def spread_ticks(email: str) -> None:
    """Make the weekly streak real-looking: move ticks onto the last three days (today, yesterday, the day before)."""
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one()
        rows = db.execute(select(RoadmapProgress).where(RoadmapProgress.user_id == user.id)
                          .order_by(RoadmapProgress.week, RoadmapProgress.goal_index)).scalars().all()
        now = datetime.now(UTC)
        for i, r in enumerate(rows):
            r.done_at = now - timedelta(days=2 - min(2, i * 3 // max(1, len(rows))), hours=1)
        db.commit()


# Demo history (labelled is_demo): three earlier assessments, 21, 14 and 7 days ago, below today's real score, so
# the Progress page and dashboard trend have a line to draw. These are demo data, not the student's real history.
HISTORY = ((21, 14.0, 12.0), (14, 9.0, 8.0), (7, 4.0, 3.5))


def seed_history(email: str) -> None:
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one()
        latest = db.execute(select(AssessmentSnapshot).where(AssessmentSnapshot.user_id == user.id, AssessmentSnapshot.is_demo.is_(False))
                            .order_by(AssessmentSnapshot.created_at.desc()).limit(1)).scalar_one_or_none()
        if not latest:
            return
        now = datetime.now(UTC)
        for days, d_total, d_ready in HISTORY:
            comps = {k: max(0.0, round(float(v) - d_total, 2)) for k, v in (latest.components or {}).items()}
            db.add(AssessmentSnapshot(user_id=user.id, role_id=latest.role_id, score_id=None,
                                      total=max(0.0, round(float(latest.total) - d_total, 2)),
                                      readiness=max(0.0, round(float(latest.readiness or 0) - d_ready, 2)),
                                      components=comps, market_snapshot_id=latest.market_snapshot_id, is_demo=True,
                                      created_at=now - timedelta(days=days)))
        db.commit()


def rich(client, password: str) -> None:
    # Assamese student
    a = Api(client, AS_EMAIL, password)
    a("POST", "/profile/from-text", json={"text": AS_PROFILE, "lang": "as"})
    a.confirm_all()
    rid = a.role("Data Analyst")
    a("PATCH", "/me", json={"target_role_ids": [rid], "location_pref": "Guwahati"})
    s = a("POST", "/scores", json={"role_id": rid, "lang": "as"})
    rm = a("POST", "/roadmaps", json={"role_id": rid, "score_id": s["id"], "lang": "as"})
    tick(a, rm, 5)
    spread_ticks(AS_EMAIL)
    seed_history(AS_EMAIL)
    chat = a("POST", "/chat/sessions", json={"lang": "as"})
    a("POST", f"/chat/sessions/{chat['id']}/messages?stream=false", json={"content": AS_QUESTION, "lang": "as"})
    jobs = a("GET", "/jobs/recommended?lang=as")["jobs"]
    for j, stage in zip(jobs[:2], ("saved", "drafted")):
        a("POST", "/applications", json={"job_id": j["id"], "stage": stage})

    # English student
    e = Api(client, EN_EMAIL, password)
    e("POST", "/resumes", files={"file": ("en1_cse_resume.pdf", FIXTURE.read_bytes(), "application/pdf")})
    e.confirm_all()
    rid = e.role("Software Developer")
    e("PATCH", "/me", json={"target_role_ids": [rid], "location_pref": "Guwahati", "grad_year": 2027})
    s = e("POST", "/scores", json={"role_id": rid, "lang": "en"})
    rm = e("POST", "/roadmaps", json={"role_id": rid, "score_id": s["id"], "lang": "en"})
    tick(e, rm, 8)
    spread_ticks(EN_EMAIL)
    seed_history(EN_EMAIL)
    jobs = e("GET", "/jobs/recommended?lang=en")["jobs"]
    oil = next((j for j in jobs if "Oil India" in (j.get("company") or "")), jobs[0] if jobs else None)
    if oil:   # jobs exist only after a FreeHire fetch (no demo jobs are seeded)
        e("POST", "/drafts", json={"job_id": oil["id"], "draft_type": "cover_letter", "lang": "en"})
    others = [j for j in jobs if not oil or j["id"] != oil["id"]]
    for j, stage in zip(others[:3], ("saved", "applied", "interview")):
        e("POST", "/applications", json={"job_id": j["id"], "stage": stage})
    if others:
        e("POST", "/drafts", json={"job_id": others[0]["id"], "draft_type": "cold_email", "tone": "warm", "lang": "en"})


def main(record_client=None, clean: bool = False) -> None:
    password = settings.seed_demo_password
    if not password:
        raise SystemExit("Set SEED_DEMO_PASSWORD in .env (the demo accounts' password) and run scripts.seed.")
    with SessionLocal() as db:
        wipe(db, AS_EMAIL)
        wipe(db, EN_EMAIL)
    if clean:
        print("demo accounts reset to a clean state")
        return
    settings.ai_rate_limit_per_minute = 10_000
    if record_client is not None:
        rich(record_client, password)
    else:
        from fastapi.testclient import TestClient

        from app.main import app
        with TestClient(app) as client:
            rich(client, password)
    print("demo accounts reset to a rich state: student.as@ (Assamese), student.en@ (English)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", action="store_true")
    main(clean=ap.parse_args().clean)
