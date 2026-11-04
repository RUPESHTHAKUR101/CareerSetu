"""Seed Career Setu: institutions, scoring configs, ~150 skills (+ aliases + embeddings), 8 roles, 50 demo jobs
(+ embeddings), 100+ transliteration overrides and the demo accounts. Idempotent: safe to run again.

    python -m scripts.seed            (from backend/)
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    Consent, Institution, Role, RoleSkill, ScoringConfig, SkillAlias,
    SkillTaxonomy, StudentProfile, TranslitOverride, User,
)
from app.services.embeddings import embed  # noqa: E402

SEEDS = REPO_ROOT / "db" / "seeds"
POLICY_VERSION = "2026-11-01"

ROLE_DUTIES = {
    "Data Analyst": "clean and analyse business data, build dashboards and present findings to managers",
    "Software Developer": "design, build and test software features with a small engineering team",
    "Web Developer": "build responsive web pages and connect them to APIs",
    "UI/UX Designer": "research user needs, design wireframes and prototypes and test them with users",
    "Oil India Graduate Trainee": "train across field operations, safety and engineering functions",
    "Bank PO": "handle customers, credit and branch operations after a probation period",
    "Tea Estate Assistant Manager": "supervise field and factory work, labour welfare and daily estate operations",
}


def load(name: str):
    return json.loads((SEEDS / name).read_text(encoding="utf-8"))


def clean_as(s: str | None) -> str | None:
    return s.replace("REVIEW_AS", "").strip() if s else s


def seed_institutions(db, data) -> dict:
    out = {}
    for inst in data["institutions"]:
        row = db.execute(select(Institution).where(Institution.name_en == inst["name_en"])).scalar_one_or_none()
        if not row:
            row = Institution(name_en=inst["name_en"])
            db.add(row)
        row.name_as, row.district = clean_as(inst["name_as"]), inst["district"]
        db.flush()
        out[inst["key"]] = row
    return out


def seed_configs(db, data) -> None:
    for c in data["scoring_configs"]:
        row = db.execute(select(ScoringConfig).where(ScoringConfig.role_family == c["role_family"],
                                                     ScoringConfig.version == c["version"])).scalar_one_or_none()
        if not row:
            db.add(ScoringConfig(role_family=c["role_family"], version=c["version"], weights=c["weights"]))
        else:
            row.weights = c["weights"]


def seed_skills(db) -> dict[str, SkillTaxonomy]:
    skills = load("skills.json")
    texts = [" / ".join([s["en"], s["as"], *s.get("alt", [])]) for s in skills]
    vecs = embed(texts, "passage")
    by_name: dict[str, SkillTaxonomy] = {}
    for s, vec in zip(skills, vecs):
        row = db.execute(select(SkillTaxonomy).where(SkillTaxonomy.name_en == s["en"])).scalar_one_or_none()
        if not row:
            row = SkillTaxonomy(name_en=s["en"], source="own")
            db.add(row)
        row.name_as, row.category, row.embedding = clean_as(s["as"]), s["cat"], vec
        row.resources = [{"title": t, "url": u} for t, u in s.get("res", [])]
        db.flush()
        existing = {a for a in db.execute(select(SkillAlias.alias).where(SkillAlias.skill_id == row.id)).scalars()}
        wanted = [(s["en"], "latin"), *[(a, "latin") for a in s.get("alt", [])],
                  (clean_as(s["as"]), "assamese"), *[(a, "assamese") for a in s.get("as_alt", [])],
                  *[(a, "romanized_as") for a in s.get("rom", [])]]
        for alias, script in wanted:
            if alias and alias not in existing:
                db.add(SkillAlias(skill_id=row.id, alias=alias, script=script))
                existing.add(alias)
        by_name[s["en"]] = row
    db.flush()
    return by_name


def seed_roles(db, data, skills) -> dict[str, Role]:
    out = {}
    for r in data["roles"]:
        row = db.execute(select(Role).where(Role.title_en == r["title_en"])).scalar_one_or_none()
        if not row:
            row = Role(title_en=r["title_en"], title_as=clean_as(r["title_as"]), role_family=r["role_family"])
            db.add(row)
        row.title_as, row.role_family, row.region, row.config = clean_as(r["title_as"]), r["role_family"], r["region"], r["config"]
        db.flush()
        current = {rs.skill_id: rs for rs in db.execute(select(RoleSkill).where(RoleSkill.role_id == row.id)).scalars()}
        for name, weight, must in r["skills"]:
            sk = skills[name]
            rs = current.get(sk.id)
            if not rs:
                db.add(RoleSkill(role_id=row.id, skill_id=sk.id, weight=weight, must_have=must))
            else:
                rs.weight, rs.must_have = weight, must
        out[r["title_en"]] = row
    db.flush()
    return out


def seed_translit(db) -> int:
    pairs = load("translit_overrides.json")
    existing = {(r.roman, r.assamese) for r in db.execute(select(TranslitOverride)).scalars()}
    n = 0
    for roman, assamese in pairs:
        if (roman, assamese) not in existing:
            db.add(TranslitOverride(roman=roman, assamese=assamese, source="curated"))
            existing.add((roman, assamese))
            n += 1
    return len(pairs)


def seed_users(db, data, institutions) -> str | None:
    password = os.environ.get("SEED_DEMO_PASSWORD") or settings.seed_demo_password
    generated = None
    if not password:
        password = generated = secrets.token_urlsafe(9)
    for u in data["users"]:
        row = db.execute(select(User).where(User.email == u["email"])).scalar_one_or_none()
        if row:
            if not generated:
                row.password_hash = hash_password(password)
            continue
        row = User(email=u["email"], password_hash=hash_password(password), full_name=u["full_name"], role=u["role"],
                   preferred_lang=u["preferred_lang"], institution_id=institutions[u["institution"]].id,
                   email_verified_at=datetime.now(UTC))   # seeded demo accounts are pre-verified
        db.add(row)
        db.flush()
        if u.get("profile"):
            p = u["profile"]
            db.add(StudentProfile(user_id=row.id, degree=p["degree"], branch=p["branch"], grad_year=p["grad_year"],
                                  bio_text=p["bio_text"], bio_lang=p["bio_lang"]))
        if u["role"] == "student":
            for purpose in ("ai_processing", "share_with_placement_cell"):
                db.add(Consent(user_id=row.id, purpose=purpose, granted=True, policy_version=POLICY_VERSION))
    return generated


def seed_market(db) -> int:
    """Calibrate role weights once from the labelled SAMPLE corpus (only when no snapshot exists yet), so the score
    page can show its market panel. Real refreshes: python -m scripts.market_refresh."""
    from app.models import RoleMarketSnapshot
    from app.services import market
    from app.services.skills import invalidate_cache
    if db.execute(select(RoleMarketSnapshot.id).limit(1)).first():
        return 0
    invalidate_cache()
    from app.models import MarketRun
    adapter = market.FileAdapter(SEEDS / "market_corpus.json", sample=True)
    postings = sum(1 for _ in adapter.postings())
    snaps = market.refresh(db, [adapter])
    # Record it as a run so the placement-cell Market card shows where the current weights came from.
    db.add(MarketRun(source="sample", status="done", is_sample=True, postings=postings, snapshots=len(snaps),
                     finished_at=datetime.now(UTC)))
    db.commit()
    return len(snaps)


def main() -> None:
    iu = load("institutions_users.json")
    role_data = load("roles.json")
    with SessionLocal() as db:
        inst = seed_institutions(db, iu)
        seed_configs(db, role_data)
        skills = seed_skills(db)
        roles = seed_roles(db, role_data, skills)
        tl = seed_translit(db)
        generated = seed_users(db, iu, inst)
        db.commit()
        snaps = seed_market(db) if "--no-market" not in sys.argv else 0
    # Skill ids change when the taxonomy is re-seeded: drop the in-process alias and FreeHire slug caches.
    from app.services import freehire, skills as skill_svc
    skill_svc.invalidate_cache()
    freehire._slug_cache.clear()
    print(f"seeded: {len(inst)} institutions, {len(skills)} skills, {len(roles)} roles (no demo jobs: jobs come from FreeHire), {tl} translit overrides, "
          f"{snaps} sample market snapshots")
    if generated:
        print(f"demo accounts created with generated password: {generated}  (set SEED_DEMO_PASSWORD to choose one)")


if __name__ == "__main__":
    main()
