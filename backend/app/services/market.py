"""Market-adaptive scoring: a role's skill weights follow current demand, within bounds.

1. An adapter yields job postings (title + text) for a role from a sanctioned source:
   * `FileAdapter` - CSV/JSON file (offline; the demo uses db/seeds/market_corpus.json, a labelled SAMPLE corpus),
   * `RssAdapter` - RSS/Atom feeds of official or public-sector notices and career pages that permit it,
   * `ApiAdapter` - an optional free job API, active only when its key is set.
   Sites whose terms forbid automated access (Naukri, LinkedIn, Indeed, Hirect, ...) are never scraped.
2. The existing skill matcher (aliases -> trigram -> embedding, `skills.scan_lines`) finds which taxonomy skills each
   posting mentions; demand share = postings mentioning the skill / postings.
3. `calibrate` turns shares into weights: a role skill's curated baseline weight is multiplied by
   clamp(1 + lambda x (relative demand - 1), 0.70, 1.30), lambda = n / (n + 20) so small samples move weights less.
   Weights never move more than 30% from the curated baseline; must-have flags never change.
4. The calibrated weights are stored in a new `role_market_snapshots` row (with source, sample flag, notes) and the
   role family's scoring config version is bumped. New scores record the snapshot id; old scores keep theirs.
"""
from __future__ import annotations

import csv
import json
import logging
import os
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Role, RoleMarketSnapshot, RoleSkill, ScoringConfig, SkillTaxonomy

logger = logging.getLogger(__name__)

MAX_SHIFT = 0.30            # at most +/-30% from the curated baseline
SHRINK_K = 20               # lambda = n / (n + K)
BLOCKED_HOSTS = ("naukri.com", "linkedin.com", "indeed.com", "indeed.co.in", "hirect.in", "glassdoor", "monster")


@dataclass
class Posting:
    role: str               # role title_en it belongs to
    title: str
    text: str
    source: str
    url: str | None = None


# ── adapters ────────────────────────────────────────────────────────────────
class FileAdapter:
    """CSV (columns role,title,text[,url]) or JSON ({"postings": [{role,title,text,url}]}). Works offline."""

    def __init__(self, path: Path, sample: bool = False):
        self.path, self.sample = Path(path), sample
        self.name = f"file:{self.path.name}"

    def postings(self) -> Iterator[Posting]:
        if self.path.suffix.lower() == ".csv":
            with self.path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    yield Posting(row["role"], row.get("title", ""), row.get("text", ""), self.name, row.get("url"))
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.sample = self.sample or bool(data.get("is_sample"))
        for p in data.get("postings", []):
            yield Posting(p["role"], p.get("title", ""), p.get("text", ""), self.name, p.get("url"))


USER_AGENT = "CareerSetuMarketRefresh/1.0 (student career guidance research; respects robots.txt)"
MIN_INTERVAL_S = 1.0        # at most one request per second to any host


def blocked(url: str) -> bool:
    return any(h in url for h in BLOCKED_HOSTS)


def robots_allows(url: str, fetch=None) -> bool:
    """True when the host's robots.txt allows our user agent to fetch `url` (a missing robots.txt allows)."""
    from urllib import robotparser
    from urllib.parse import urlsplit
    parts = urlsplit(url)
    rp = robotparser.RobotFileParser()
    try:
        if fetch is None:
            import httpx
            r = httpx.get(f"{parts.scheme}://{parts.netloc}/robots.txt", timeout=10, headers={"User-Agent": USER_AGENT})
            text = r.text if r.status_code == 200 else ""
        else:
            text = fetch(f"{parts.scheme}://{parts.netloc}/robots.txt")
    except Exception:  # noqa: BLE001
        return False          # cannot check: do not fetch
    rp.parse(text.splitlines())
    return rp.can_fetch(USER_AGENT, url)


class RssAdapter:
    """RSS/Atom feeds of sanctioned public sources. `feeds` maps a role title_en to a list of feed URLs.
    Every URL is checked against the blocklist and the host's robots.txt, fetched with an honest user agent and
    rate-limited to one request per second."""

    def __init__(self, feeds: dict[str, list[str]]):
        self.feeds = feeds
        self.name, self.sample = "rss", False
        self.errors: list[str] = []

    def postings(self) -> Iterator[Posting]:
        import time

        import httpx
        from xml.etree import ElementTree as ET
        last = 0.0
        for role, urls in self.feeds.items():
            for url in urls:
                if blocked(url):
                    self.errors.append(f"{url}: refused, the site's terms forbid automated access")
                    continue
                if not robots_allows(url):
                    self.errors.append(f"{url}: refused by robots.txt")
                    continue
                wait = MIN_INTERVAL_S - (time.monotonic() - last)
                if wait > 0:
                    time.sleep(wait)
                last = time.monotonic()
                try:
                    r = httpx.get(url, timeout=20, headers={"User-Agent": USER_AGENT})
                    r.raise_for_status()
                    root = ET.fromstring(r.content)
                except Exception as exc:  # noqa: BLE001
                    self.errors.append(f"{url}: {type(exc).__name__}")
                    logger.warning("feed %s failed: %s", url, exc)
                    continue
                for item in root.iter():
                    if item.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
                        continue
                    get = lambda n: next((c.text or "" for c in item if c.tag.rsplit("}", 1)[-1] == n), "")  # noqa: E731
                    yield Posting(role, get("title"), f"{get('title')}\n{get('description') or get('summary') or get('content')}",
                                  f"rss:{url}", get("link") or None)


class ApiAdapter:
    """Optional free job-search API (Adzuna's free developer tier: ADZUNA_APP_ID + ADZUNA_APP_KEY). Inactive without keys."""

    URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"

    def __init__(self, roles: Iterable[str]):
        self.roles = list(roles)
        from ..core.config import settings
        self.app_id = settings.adzuna_app_id or os.environ.get("ADZUNA_APP_ID", "")
        self.app_key = settings.adzuna_app_key or os.environ.get("ADZUNA_APP_KEY", "")
        self.name, self.sample = "api:adzuna", False

    @property
    def active(self) -> bool:
        return bool(self.app_id and self.app_key)

    def postings(self) -> Iterator[Posting]:
        if not self.active:
            return
        import httpx
        for role in self.roles:
            try:
                r = httpx.get(self.URL, params={"app_id": self.app_id, "app_key": self.app_key, "what": role,
                                                "results_per_page": 50, "content-type": "application/json"}, timeout=20)
                r.raise_for_status()
            except Exception as exc:  # noqa: BLE001
                logger.warning("api %s failed: %s", role, exc)
                continue
            for j in r.json().get("results", []):
                yield Posting(role, j.get("title", ""), f"{j.get('title', '')}\n{j.get('description', '')}",
                              self.name, j.get("redirect_url"))


# ── maths (pure, unit-tested) ───────────────────────────────────────────────
def demand_shares(counts: dict[str, int], n: int) -> dict[str, float]:
    return {k: (v / n if n else 0.0) for k, v in counts.items()}


def calibrate(base: dict[str, float], shares: dict[str, float], n: int) -> dict[str, float]:
    """base: skill -> curated weight; shares: skill -> fraction of postings mentioning it. Returns new weights,
    each within [base x 0.70, base x 1.30]. Deterministic: same inputs, same output."""
    if not base:
        return {}
    lam = n / (n + SHRINK_K) if n > 0 else 0.0
    mean = sum(shares.get(k, 0.0) for k in base) / len(base)
    out = {}
    for k, w in base.items():
        rel = (shares.get(k, 0.0) / mean) if mean > 0 else 1.0
        mult = max(1 - MAX_SHIFT, min(1 + MAX_SHIFT, 1 + lam * (rel - 1)))
        out[k] = round(w * mult, 3)
    return out


# ── refresh ─────────────────────────────────────────────────────────────────
def count_skills(db: Session, postings: list[Posting]) -> dict[uuid.UUID, int]:
    from . import skills as skill_svc
    counts: dict[uuid.UUID, int] = {}
    for p in postings:
        for f in skill_svc.scan_lines(db, f"{p.title}\n{p.text}".split("\n")):
            counts[f.skill_id] = counts.get(f.skill_id, 0) + 1
    return counts


def refresh_role(db: Session, role: Role, postings: list[Posting], source: str, is_sample: bool,
                 notes: str | None = None, min_postings: int = 5, bumped_by_family: dict | None = None) -> RoleMarketSnapshot | None:
    if len(postings) < min_postings:
        logger.info("%s: only %d postings, keeping the previous weights", role.title_en, len(postings))
        return None
    rows = db.execute(select(RoleSkill, SkillTaxonomy).join(SkillTaxonomy, SkillTaxonomy.id == RoleSkill.skill_id)
                      .where(RoleSkill.role_id == role.id)).all()
    counts = count_skills(db, postings)
    n = len(postings)
    base = {str(rs.skill_id): float(rs.weight) for rs, _ in rows}
    shares = demand_shares({str(k): v for k, v in counts.items()}, n)
    new = calibrate(base, shares, n)
    bumped = (bumped_by_family or {}).get(role.role_family)
    if bumped is None:   # one config version per role family per refresh run
        cfg = db.execute(select(ScoringConfig).where(ScoringConfig.role_family == role.role_family)
                         .order_by(ScoringConfig.version.desc()).limit(1)).scalar_one()
        bumped = ScoringConfig(role_family=role.role_family, version=cfg.version + 1, weights=dict(cfg.weights))
        db.add(bumped)
        if bumped_by_family is not None:
            bumped_by_family[role.role_family] = bumped
    # Skills the postings ask for that are not yet in the role's profile: shown as "also asked for", never scored.
    role_ids = {rs.skill_id for rs, _ in rows}
    extra_ids = sorted((k for k in counts if k not in role_ids), key=lambda k: -counts[k])[:5]
    extra = {s.id: s for s in db.execute(select(SkillTaxonomy).where(SkillTaxonomy.id.in_(extra_ids))).scalars()} if extra_ids else {}
    today = datetime.now(UTC).date()
    snap = RoleMarketSnapshot(
        role_id=role.id, region=role.region, window_start=today, window_end=today, sample_size=n,
        skills=[{"skill_id": str(rs.skill_id), "name_en": sk.name_en, "name_as": sk.name_as, "must_have": rs.must_have,
                 "count": counts.get(rs.skill_id, 0), "share": round(shares.get(str(rs.skill_id), 0.0), 4),
                 "base_weight": float(rs.weight), "weight": new[str(rs.skill_id)]} for rs, sk in rows]
               + [{"skill_id": str(k), "name_en": extra[k].name_en, "name_as": extra[k].name_as, "extra": True,
                   "count": counts[k], "share": round(counts[k] / n, 4)} for k in extra_ids if k in extra],
        confidence="low" if n < 20 else "medium" if n < 100 else "high",
        source=source, notes=notes, is_sample=is_sample, config_version=bumped.version)
    db.add(snap)
    db.flush()
    return snap


def refresh(db: Session, adapters: list, roles: list[Role] | None = None) -> list[RoleMarketSnapshot]:
    roles = roles or list(db.execute(select(Role)).scalars())
    by_title = {r.title_en: r for r in roles}
    out = []
    bumped: dict = {}
    for ad in adapters:
        grouped: dict[str, list[Posting]] = {}
        for p in ad.postings():
            if p.url and any(h in p.url for h in BLOCKED_HOSTS):
                continue
            grouped.setdefault(p.role, []).append(p)
        note = ("Sample corpus for the demo, not live market data." if ad.sample else f"Postings from {ad.name}.")
        for title, posts in grouped.items():
            role = by_title.get(title)
            if role:
                snap = refresh_role(db, role, posts, ad.name, bool(ad.sample), note, bumped_by_family=bumped)
                if snap:
                    out.append(snap)
    db.commit()
    return out


# ── runs started from the placement-cell dashboard ─────────────────────────
SOURCES = ("sample", "rss", "api", "freehire")


def adapters_for(source: str, roles: list[Role], db: Session | None = None) -> tuple[list, list[str]]:
    """The adapters for a run source, and any reason it cannot run."""
    from ..core.config import REPO_ROOT
    seeds = REPO_ROOT / "db" / "seeds"
    if source == "sample":
        return [FileAdapter(seeds / "market_corpus.json", sample=True)], []
    if source == "rss":
        feeds_file = seeds / "market_feeds.json"
        feeds = json.loads(feeds_file.read_text(encoding="utf-8")).get("feeds", {}) if feeds_file.exists() else {}
        feeds = {k: v for k, v in feeds.items() if v}
        return ([RssAdapter(feeds)], []) if feeds else ([], ["No RSS feeds configured in db/seeds/market_feeds.json."])
    if source == "freehire":
        from . import freehire
        if not freehire.enabled():
            return [], ["FreeHire is switched off (FREEHIRE_ENABLED=false). Showing its postings to students needs a "
                        "FreeHire API plan; see docs/DECISIONS.md D-46."]
        return [freehire.MarketAdapter(db, roles)], []
    api = ApiAdapter(r.title_en for r in roles)
    return ([api], []) if api.active else ([], ["ADZUNA_APP_ID and ADZUNA_APP_KEY are not set in .env."])


def execute_run(run_id) -> None:
    """Background task body: runs the importer and records the outcome on the market_runs row."""
    from ..core.db import SessionLocal
    from ..models import MarketRun
    from .skills import invalidate_cache
    with SessionLocal() as db:
        run = db.get(MarketRun, run_id)
        if not run:
            return
        run.status = "running"
        db.commit()
        try:
            roles = list(db.execute(select(Role)).scalars())
            adapters, problems = adapters_for(run.source, roles, db)
            if problems:
                run.status, run.errors, run.finished_at = "failed", problems, datetime.now(UTC)
                db.commit()
                return
            invalidate_cache()
            before = {r.id: calibrated_weights(latest_snapshot(db, r.id)) for r in roles}
            postings = 0
            for ad in adapters:
                ad_posts = list(ad.postings())
                postings += len(ad_posts)
                ad.postings = (lambda xs=ad_posts: iter(xs))   # reuse the fetched list in refresh()
            snaps = refresh(db, adapters, roles)
            names = {r.id: r.title_en for r in roles}
            changed = []
            for sn in snaps:
                old = before.get(sn.role_id) or {}
                for sk in sn.skills:
                    if sk.get("extra"):
                        continue
                    prev = old.get(sk["skill_id"], sk["base_weight"])
                    if abs(sk["weight"] - prev) >= 0.005:
                        changed.append({"role": names[sn.role_id], "skill": sk["name_en"], "from": round(prev, 3),
                                        "to": sk["weight"]})
            if run.source == "freehire":   # the run also refreshed the job catalogue; embed the new postings now
                from .freehire import embed_pending
                embed_pending(limit=2000)
            run.status, run.postings, run.snapshots = "done", postings, len(snaps)
            run.is_sample = any(getattr(a, "sample", False) for a in adapters)
            run.changed = changed[:60]
            run.errors = [e for a in adapters for e in getattr(a, "errors", [])][:20]
        except Exception as exc:  # noqa: BLE001
            logger.exception("market run failed")
            db.rollback()
            run = db.get(MarketRun, run_id)
            run.status, run.errors = "failed", [f"{type(exc).__name__}: {str(exc)[:200]}"]
        run.finished_at = datetime.now(UTC)
        db.commit()


def run_view(r) -> dict:
    return {"id": str(r.id), "source": r.source, "status": r.status, "is_sample": r.is_sample, "postings": r.postings,
            "snapshots": r.snapshots, "changed": r.changed, "errors": r.errors,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "finished_at": r.finished_at.isoformat() if r.finished_at else None}


# ── reads ───────────────────────────────────────────────────────────────────
def latest_snapshot(db: Session, role_id) -> RoleMarketSnapshot | None:
    return db.execute(select(RoleMarketSnapshot).where(RoleMarketSnapshot.role_id == role_id)
                      .order_by(RoleMarketSnapshot.created_at.desc()).limit(1)).scalar_one_or_none()


def calibrated_weights(snap: RoleMarketSnapshot | None) -> dict[str, float]:
    if not snap:
        return {}
    return {s["skill_id"]: float(s["weight"]) for s in snap.skills if not s.get("extra") and "weight" in s}


def snapshot_view(snap: RoleMarketSnapshot | None, lang: str) -> dict | None:
    if not snap:
        return None
    core = [s for s in snap.skills if not s.get("extra")]
    rising = sorted((s for s in core if s["weight"] > s["base_weight"]), key=lambda s: -(s["weight"] - s["base_weight"]))[:5]
    name = (lambda s: s["name_en"])
    return {
        "id": str(snap.id), "taken_at": snap.created_at.isoformat() if snap.created_at else None,
        "n_postings": snap.sample_size, "source": snap.source, "is_sample": snap.is_sample, "notes": snap.notes,
        "confidence": snap.confidence, "config_version": snap.config_version,
        "rising": [{"skill": name(s), "skill_as": s.get("name_as"), "share": s["share"],
                    "change": round((s["weight"] / s["base_weight"] - 1) * 100, 1)} for s in rising],
        "also_asked": [{"skill": s["name_en"], "skill_as": s.get("name_as"), "share": s["share"]}
                       for s in snap.skills if s.get("extra")],
        "skills": [{"skill": s["name_en"], "skill_as": s.get("name_as"), "share": s["share"], "must_have": s["must_have"],
                    "base_weight": s["base_weight"], "weight": s["weight"]} for s in core],
    }
