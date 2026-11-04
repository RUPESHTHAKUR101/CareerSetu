"""FreeHire (freehire.me) as a live job source.

FreeHire aggregates postings from public company career boards into one schema (canonical skills, country / city
codes, seniority, employment type, a "posting reality" freshness signal) behind a public JSON API
(https://freehire.me/docs/api, https://freehire.me/openapi.yaml). Career Setu uses it three ways:

1. `discover_for_student` - fresh India / North-East postings for the student's target role and skills, imported into
   `jobs` so the existing recommender, fit ring, match factors, job detail, scoring against a job, drafts and the
   applications board all work on them unchanged.
2. `import_link` - a student pastes a freehire.me job link (or a slug) and gets that posting scored and drafted.
3. `MarketAdapter` - postings for every role feed the market-adaptive scoring ("Refresh now", source "freehire"); the
   same run refreshes the job catalogue.

Licence (D-46): without an API plan FreeHire's API is for personal, non-commercial use; showing its postings in a
product offered to others needs a plan. So the source is OFF unless FREEHIRE_ENABLED=true, and FREEHIRE_API_KEY (the
plan's token) is sent when set. Every imported posting keeps its original apply link and a link back to FreeHire.

Imported text is untrusted: instruction-like lines are neutralised before storage, and the LLM sees job text only
inside the untrusted fence (gateway TaskSpec untrusted_keys).
"""
from __future__ import annotations

import hashlib
import html
import logging
import re
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.errors import AppError
from ..llm.untrusted import neutralise_lines
from ..models import Company, Job, JobSkill, JobSource, Role, StudentProfile, User
from . import skills as skill_svc

logger = logging.getLogger(__name__)

SOURCE_NAME = "freehire"
TERMS_URL = "https://freehire.me/terms"
SITE = "https://freehire.me"
MAX_DESCRIPTION = 20000
RECHECK_AFTER = timedelta(hours=12)       # job detail re-checks a FreeHire posting at most this often
DISCOVER_COOLDOWN_S = 20 * 60             # the same student query is fetched at most once per 20 minutes
ASSAM_PLACES = ("assam", "guwahati", "dibrugarh", "jorhat", "silchar", "tezpur", "nagaon", "tinsukia", "bongaigaon",
                "sivasagar", "golaghat", "north lakhimpur", "dhubri", "barpeta", "goalpara")
# FreeHire skill slugs whose display name is not "replace - with space"
SLUG_NAMES = {"csharp": "C#", "cpp": "C++", "dotnet": ".NET", "nodejs": "Node.js", "js": "JavaScript",
              "ts": "TypeScript", "golang": "Go", "ms-excel": "Microsoft Excel", "excel": "Microsoft Excel",
              "powerbi": "Power BI", "ml": "Machine Learning", "nlp": "Natural Language Processing"}
_SLUG_RE = re.compile(r"(?:freehire\.me/(?:[a-z]{2}/)?jobs/)?([a-z0-9][a-z0-9-]{3,200})/?(?:[?#].*)?$", re.I)


class FreeHireError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


def enabled() -> bool:
    return bool(settings.freehire_enabled)


def require_enabled() -> None:
    if not enabled():
        raise AppError("source_disabled", detail="freehire")


# ── HTTP client: honest user agent, paced by the server's rate-limit headers ──
class Client:
    def __init__(self, http=None):
        import httpx
        headers = {"User-Agent": settings.freehire_user_agent, "Accept": "application/json"}
        if settings.freehire_api_key:
            headers["Authorization"] = f"Bearer {settings.freehire_api_key}"
        self._http = http or httpx.Client(base_url=settings.freehire_base_url.rstrip("/"), timeout=20)
        self._http.headers.update(headers)
        self.calls = 0
        self.warnings: list[str] = []

    def _get(self, path: str, params: dict | None = None) -> dict:
        for attempt in range(2):
            _pace()
            try:
                r = self._http.get(path, params={k: v for k, v in (params or {}).items() if v not in (None, "")})
            except Exception as exc:  # noqa: BLE001 - network
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                raise FreeHireError("unavailable", f"{type(exc).__name__}") from exc
            self.calls += 1
            _note_limits(r.headers)
            if r.status_code == 429:
                wait = min(10.0, float(r.headers.get("Retry-After") or 2))
                if attempt == 0:
                    time.sleep(wait)
                    continue
                raise FreeHireError("rate_limited", "FreeHire rate limit")
            if r.status_code == 404:
                raise FreeHireError("not_found", path)
            if r.status_code >= 500:
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                raise FreeHireError("unavailable", f"HTTP {r.status_code}")
            if r.status_code >= 400:
                raise FreeHireError("bad_request", f"HTTP {r.status_code}: {r.text[:200]}")
            body = r.json()
            ignored = (body.get("meta") or {}).get("ignored_params")
            if ignored:   # FreeHire ignores (does not refuse) unknown filters: a typo would return the whole catalogue
                self.warnings.append(f"ignored params: {ignored}")
                logger.warning("freehire ignored params %s on %s", ignored, path)
            return body
        raise FreeHireError("unavailable")

    def search(self, **filters) -> tuple[list[dict], dict]:
        """Full-description search (one call returns the bodies)."""
        params = {"description_format": "text", "limit": 20, "sort": "posted_at", "order": "desc", **filters}
        for k, v in list(params.items()):
            if isinstance(v, (list, tuple, set)):
                params[k] = ",".join(str(x) for x in v)
            elif isinstance(v, bool):
                params[k] = "true" if v else "false"
        body = self._get("/agent/jobs/search", params)
        return list(body.get("data") or []), dict(body.get("meta") or {})

    def job(self, slug: str) -> dict:
        return (self._get(f"/jobs/{slug}") or {}).get("data") or {}


_rate = {"remaining": None, "reset_at": 0.0, "last": 0.0}
_rate_lock = threading.Lock()


def _note_limits(headers) -> None:
    try:
        with _rate_lock:
            if headers.get("X-RateLimit-Remaining") is not None:
                _rate["remaining"] = int(headers["X-RateLimit-Remaining"])
            if headers.get("X-RateLimit-Reset") is not None:
                _rate["reset_at"] = time.time() + float(headers["X-RateLimit-Reset"])
    except (TypeError, ValueError):
        pass


def _pace() -> None:
    """At most ~4 requests a second, and wait for the window to reset when the server says none are left."""
    with _rate_lock:
        wait = 0.25 - (time.monotonic() - _rate["last"])
        if _rate["remaining"] is not None and _rate["remaining"] <= 1:
            wait = max(wait, min(10.0, _rate["reset_at"] - time.time()))
        _rate["last"] = time.monotonic() + max(0.0, wait)
    if wait > 0:
        time.sleep(wait)


def rate_status() -> dict:
    return {"remaining": _rate["remaining"], "reset_in_s": max(0, round(_rate["reset_at"] - time.time()))
            if _rate["reset_at"] else None}


# ── mapping a FreeHire posting onto Career Setu's tables ──
def _text(desc: str) -> str:
    """Plain text from FreeHire's description (text format, or HTML from the single-job endpoint)."""
    if not desc:
        return ""
    if "<" in desc and ">" in desc:
        desc = re.sub(r"(?i)<br\s*/?>|</(p|li|h[1-6]|div|tr)>", "\n", desc)
        desc = re.sub(r"(?i)<li[^>]*>", "• ", desc)
        desc = re.sub(r"<[^>]+>", "", desc)
        desc = html.unescape(desc)
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in desc.replace("\r", "").split("\n")]
    out, blank = [], False
    for ln in lines:
        if _RULE.match(ln):                      # "-----" / "=====" divider lines
            ln = ""
        ln = _EMPH.sub(r"\1", _BULLET.sub("• ", ln))   # "* item" bullets, then *bold* / **bold** marks
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(neutralise_lines(out)).strip()[:MAX_DESCRIPTION]


_RULE = re.compile(r"^[-=_*~\s]{3,}$")
_BULLET = re.compile(r"^[*\-–]\s+")
_EMPH = re.compile(r"(?<![\w*])[*_]{1,2}(\S(?:[^*_\n]*?\S)?)[*_]{1,2}(?![\w*])")

# A title that is plainly not for a student or recent graduate (FreeHire also returns postings with no stated seniority).
_SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|principal|head|director|vice president|vp|avp|svp|chief|cto|ceo|cfo|architect)\b", re.I)
_MANAGER = re.compile(r"\b(manager|gm|general manager)\b", re.I)
_MANAGER_OK = re.compile(r"\b(assistant|associate|relationship|trainee|junior)\b", re.I)
_LEAD_OK = re.compile(r"\blead generation\b", re.I)
MAX_YEARS_FOR_FRESHERS = 3


def too_senior(title: str, meta: dict | None) -> bool:
    """Does this posting ask for clearly more experience than a student or recent graduate has?"""
    meta = meta or {}
    try:
        if float(meta.get("experience_years_min") or 0) > MAX_YEARS_FOR_FRESHERS:
            return True
    except (TypeError, ValueError):
        pass
    level = (meta.get("seniority") or "").lower()
    if level in ("intern", "junior"):
        return False
    if level:
        return True
    title = _LEAD_OK.sub("", title or "")
    return bool(_SENIOR_TITLE.search(title) or (_MANAGER.search(title) and not _MANAGER_OK.search(title)))


_slug_cache: dict[str, object] = {}


def slug_skill(db: Session, slug: str):
    """A FreeHire skill slug -> taxonomy skill id, strictly (exact alias / name, or a spelling-only fuzzy match; no
    embedding). Cached per process: the same few hundred slugs come back on every search."""
    key = slug.lower()
    if key not in _slug_cache:
        name = SLUG_NAMES.get(key, key.replace("-", " "))
        _slug_cache[key] = skill_svc.map_name(db, name, semantic=False)[0]
    return _slug_cache[key]


def _embed_text(job: Job) -> str:
    """Title, the posting's own skill tags and the opening of the description: enough for the similarity ranking,
    and a fraction of the CPU time of embedding the whole body."""
    tags = ", ".join(str(s).replace("-", " ") for s in (job.meta or {}).get("skills_raw", [])[:15])
    return f"{job.title}. {tags}. {job.description[:240]}"


_STOP = {"and", "the", "for", "with", "officer", "executive", "assistant", "manager", "senior", "junior", "trainee"}


def _title_fits(role: Role, title: str) -> bool:
    """A posting title shares a meaningful word with the role title ("Python Developer" fits Software Developer)."""
    from ..llm.fallbacks import ROLE_KEYWORDS
    low = title.lower()
    words = [w for w in re.findall(r"[a-z]+", role.title_en.lower()) if len(w) > 2 and w not in _STOP]
    keys = [k.lower() for k in ROLE_KEYWORDS.get(role.title_en, []) if k.isascii()]
    return any(re.search(rf"\b{re.escape(w)}", low) for w in words + keys)


def _scanned_requirements(db: Session, title: str, description: str, *, has_tags: bool) -> list:
    """Skills found by scanning a posting's text, minus the noise. Postings are full of generic words that are also
    aliases ("a fast-moving AI environment" -> Environment and Ecology, "we're hiring" -> Recruitment, "research"),
    so: never exam subjects, never soft skills, and when FreeHire already tagged the posting, only concrete tools and
    languages (Excel, Git, Java) are added from the text."""
    found = skill_svc.scan_lines(db, f"{title}\n{description}".split("\n"))
    if not found:
        return []
    cats = {k: v.category for k, v in skill_svc.names_by_id(db, [f.skill_id for f in found]).items()}
    keep = ("tool", "language") if has_tags else ("tool", "language", "domain")
    return [f.skill_id for f in found if cats.get(f.skill_id) in keep]


def _parse_dt(v):
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def _is_assam(location: str | None) -> bool:
    loc = (location or "").lower()
    return any(p in loc for p in ASSAM_PLACES)


def source_row(db: Session) -> JobSource:
    src = db.execute(select(JobSource).where(JobSource.name == SOURCE_NAME)).scalar_one_or_none()
    if not src:
        src = JobSource(name=SOURCE_NAME, tier=2, terms_url=TERMS_URL,
                        rate_limit={"anonymous_per_minute": 120, "anonymous_per_day": 2000})
        db.add(src)
        db.flush()
    return src


def _company(db: Session, raw: dict) -> Company | None:
    name = (raw.get("company") or "").strip()[:200]
    if not name:
        return None
    c = db.execute(select(Company).where(func.lower(Company.name) == name.lower())).scalars().first()
    if not c:
        c = Company(name=name, website=None, is_assam=_is_assam(raw.get("location")))
        db.add(c)
        db.flush()
    elif not c.is_assam and _is_assam(raw.get("location")):
        c.is_assam = True
    return c


def _meta(raw: dict) -> dict:
    enr = raw.get("enrichment") or {}
    reality = raw.get("reality") if isinstance(raw.get("reality"), dict) else {}
    return {
        "freehire_slug": raw.get("public_slug"), "freehire_url": f"{SITE}/jobs/{raw.get('public_slug')}",
        "employment_type": enr.get("employment_type"), "seniority": enr.get("seniority"),
        "experience_years_min": enr.get("experience_years_min"), "work_mode": enr.get("work_mode"),
        "posting_language": enr.get("posting_language"), "is_tech": raw.get("is_tech"),
        "education_level": enr.get("education_level"), "summary": (enr.get("summary") or "")[:600] or None,
        "requirements": [{"text": str(r.get("text"))[:300], "priority": r.get("priority")}
                         for r in (enr.get("requirements") or []) if isinstance(r, dict) and r.get("text")][:12],
        # only when FreeHire gives one; never estimated
        "salary": next((enr.get(k) or raw.get(k) for k in ("salary", "salary_range", "compensation")
                        if enr.get(k) or raw.get(k)), None),
        "skills_raw": list(raw.get("skills") or [])[:30], "cities": list(raw.get("cities") or [])[:10],
        "countries": list(raw.get("countries") or [])[:10], "origin": raw.get("source"),
        "reality": {k: reality.get(k) for k in ("class", "age_days", "repost_count", "mass_posting_count", "fake_freshness")}
        if reality else None,
        "checked_at": datetime.now(UTC).isoformat(),
    }


def _dedupe(slug: str) -> str:
    return hashlib.sha256(f"{SOURCE_NAME}|{slug}".encode()).hexdigest()


def upsert_many(db: Session, raws: list[dict], role: Role | None = None, *, embed_now: bool = True) -> dict:
    """Import FreeHire postings. New ones get skills and one batched embedding (or none yet with embed_now=False:
    `embed_pending` fills it in later); seen ones are refreshed (closed -> not live). Returns counts and the job ids
    in the order given."""
    from ..llm.fallbacks import match_role
    from .embeddings import embed
    src = source_row(db)
    roles = None
    created, updated, closed, ids, fresh = 0, 0, 0, [], []
    for raw in raws:
        slug = raw.get("public_slug")
        if not slug or not raw.get("title") or not raw.get("url"):
            continue
        existing = db.execute(select(Job).where(Job.dedupe_hash == _dedupe(slug))).scalar_one_or_none()
        is_live = not raw.get("closed_at")
        if existing:
            existing.is_live = is_live
            existing.meta = {**(existing.meta or {}), **_meta(raw)}
            existing.fetched_at = datetime.now(UTC)
            if role and not existing.role_id:
                existing.role_id = role.id
            updated += 1
            closed += 0 if is_live else 1
            ids.append(existing.id)
            continue
        description = _text(raw.get("description") or "")
        if len(description) < 20:
            description = (description + "\n" + raw["title"]).strip()
        posted = _parse_dt(raw.get("posted_at")) or _parse_dt(raw.get("created_at")) or datetime.now(UTC)
        # The role the search was for is only a hint: a posting gets it when its TITLE fits that role (a search for
        # "Software Developer" also returns a "Customer Relationship Manager" whose body mentions software, and the
        # recommender boosts same-role jobs). Otherwise the title decides, or no role.
        if roles is None:
            roles = [{"id": str(r.id), "title_en": r.title_en, "title_as": r.title_as}
                     for r in db.execute(select(Role)).scalars()]
        rid = match_role(raw["title"], roles)
        if role and (rid == str(role.id) or _title_fits(role, raw["title"])):
            role_id = role.id
        else:
            role_id = uuid.UUID(rid) if rid else None
        comp = _company(db, raw)
        job = Job(source_id=src.id, company_id=comp.id if comp else None, role_id=role_id,
                  title=raw["title"][:300], location=(raw.get("location") or "")[:300] or None,
                  description=description, lang="en", original_url=raw["url"][:2000], dedupe_hash=_dedupe(slug),
                  posted_at=posted, expires_at=_parse_dt(raw.get("closed_at")) or posted + timedelta(days=60),
                  is_live=is_live, meta=_meta(raw))
        db.add(job)
        db.flush()
        skill_ids = set()
        for s in raw.get("skills") or []:
            sid = slug_skill(db, str(s))
            if sid and sid not in skill_ids:
                skill_ids.add(sid)
                db.add(JobSkill(job_id=job.id, skill_id=sid, must_have=True))   # what the posting itself lists
        for sid in _scanned_requirements(db, job.title, description, has_tags=len(skill_ids) >= 3):
            if sid not in skill_ids:
                skill_ids.add(sid)
                db.add(JobSkill(job_id=job.id, skill_id=sid, must_have=False))
        fresh.append(job)
        ids.append(job.id)
        created += 1
    if fresh and embed_now:
        vecs = embed([_embed_text(j) for j in fresh])
        for j, v in zip(fresh, vecs):
            j.embedding = v
    db.flush()
    return {"created": created, "updated": updated, "closed": closed, "ids": ids}


def embed_pending(limit: int = 400) -> int:
    """Background task: embed FreeHire jobs imported without one (the e5 model takes ~0.1-0.5 s a posting on a
    laptop CPU, too slow to sit inside the "Find fresh jobs" request). Own session; commits per batch."""
    from ..core.db import SessionLocal
    from .embeddings import embed
    done = 0
    with SessionLocal() as db:
        src = db.execute(select(JobSource).where(JobSource.name == SOURCE_NAME)).scalar_one_or_none()
        if not src:
            return 0
        while done < limit:
            batch = list(db.execute(select(Job).where(Job.source_id == src.id, Job.embedding.is_(None))
                                    .order_by(Job.fetched_at.desc()).limit(32)).scalars())
            if not batch:
                break
            for j, v in zip(batch, embed([_embed_text(j) for j in batch])):
                j.embedding = v
            db.commit()
            done += len(batch)
    return done


# ── queries ──
def fresher_filters() -> dict:
    """Students and recent graduates: interns, juniors and postings with no stated seniority; fresh postings only."""
    return {"countries": settings.freehire_countries, "seniority": "intern,junior", "seniority_include_unspecified": True,
            "reality": "fresh", "posted_within_days": 45,
            # match the role in the job TITLE: across the body, "software developer" also finds sales and CRM jobs
            "q_fields": "title"}


def north_east_filters() -> dict:
    """The city search. FreeHire silently drops `cities` when `countries` is also sent (it is not reported in
    meta.ignored_params either), so this query names the cities only."""
    f = {k: v for k, v in fresher_filters().items() if k != "countries"}
    return {**f, "cities": settings.freehire_cities}


# What to search FreeHire for when a role's own name finds little or the wrong thing. Government exam roles have no job
# postings of their own, so those students see the nearest graduate-entry jobs.
ROLE_QUERIES = {"Oil India Graduate Trainee": "graduate engineer trainee", "APSC CCE": "graduate trainee", "SSC CGL": "graduate trainee",
                "Railway NTPC": "graduate trainee", "Bank PO": "bank officer", "Bank Clerk (IBPS)": "bank associate",
                "School Teacher (TET / B.Ed)": "teacher", "Tea Estate Assistant Manager": "management trainee",
                "DevOps / Cloud Engineer": "DevOps", "Customer Support Executive (BPO)": "Customer Support",
                "Digital Marketing Executive": "Digital Marketing", "QA / Test Engineer": "Test Engineer",
                "Cybersecurity Analyst": "Security Analyst"}


def role_query(role: Role) -> str:
    return (role.config or {}).get("freehire_q") or ROLE_QUERIES.get(role.title_en) or role.title_en


_recent: dict[str, float] = {}


def student_queries(db: Session, user: User) -> list[tuple[str, Role | None]]:
    """Search queries from the analysed profile: the target roles first (with their tuned FreeHire query), then the
    student's preferred job titles, then - if neither is set - their strongest skills. At most 3 queries."""
    prof = db.get(StudentProfile, user.id)
    out: list[tuple[str, Role | None]] = []
    seen: set[str] = set()

    def add(q: str, role: Role | None) -> None:
        q = " ".join((q or "").split())[:80]
        if q and q.lower() not in seen and len(out) < 3:
            seen.add(q.lower())
            out.append((q, role))

    for rid in (prof.target_role_ids or [])[:2] if prof else []:
        role = db.get(Role, rid)
        if role:
            add(role_query(role), role)
    d = (prof.details if prof else None) or {}
    for title in d.get("preferred_roles") or []:
        add(title, None)
    if not out:
        from . import resumes as resume_svc
        resume = resume_svc.current_resume(db, user.id)
        # the roles the AI read from the resume, before falling back to a search on bare skills
        for title in ((resume.parsed or {}).get("profile_extract") or {}).get("target_roles") or [] if resume else []:
            add(str(title), None)
        if resume and not out:
            names = [s["name_en"] for s in resume_svc.resume_view(db, resume)["skills"]
                     if s.get("category") in ("language", "tool", "domain")]
            if names:
                add(" ".join(names[:2]), None)
    return out


def discover_for_student(db: Session, user: User, client: Client | None = None, *, kind: str | None = None,
                         embed_now: bool = True, force: bool = False) -> dict:
    """Fetch real postings for this student from FreeHire (North-East cities first, then India), import them, and
    report counts. Queries come from the profile (student_queries); internship / full-time follows the profile's job
    type unless `kind` is given. Repeated calls within DISCOVER_COOLDOWN_S reuse the stored postings (cache)."""
    require_enabled()
    queries = student_queries(db, user)
    if not queries:
        raise AppError("no_target_role")
    if kind is None:
        prof = db.get(StudentProfile, user.id)
        kind = prof.job_type if prof and prof.job_type in ("internship", "full_time") else None
    extra = {"employment_type": kind} if kind in ("internship", "full_time", "part_time", "contract") else {}
    client = client or Client()
    totals = {"created": 0, "updated": 0, "closed": 0, "fetched": 0}
    errors, cached_all, used, attempted = [], True, [], 0
    for q, role in queries:
        key = f"{q}|{kind or ''}"
        used.append(q)
        if not force and time.time() - _recent.get(key, 0) < DISCOVER_COOLDOWN_S:
            continue
        cached_all = False
        attempted += 1
        try:
            ne, _ = client.search(q=q, **north_east_filters(), **extra, limit=min(20, settings.freehire_per_role))
            india, _ = client.search(q=q, **fresher_filters(), **extra, limit=settings.freehire_per_role)
        except FreeHireError as exc:
            errors.append({"query": q, "code": exc.code})
            continue
        raws = ne + [j for j in india if j.get("public_slug") not in {x.get("public_slug") for x in ne}]
        raws = [j for j in raws if not too_senior(j.get("title") or "", _meta(j))]
        counts = upsert_many(db, raws, role, embed_now=embed_now)
        db.commit()
        _recent[key] = time.time()
        for k in ("created", "updated", "closed"):
            totals[k] += counts[k]
        totals["fetched"] += len(raws)
    if attempted and len(errors) == attempted:      # every query failed: say so (never show made-up results)
        raise AppError("jobs_unavailable", detail=f"freehire: {errors[0]['code']}")
    return {**totals, "cached": cached_all, "queries": used, "kind": kind, "errors": errors,
            "role": queries[0][1].title_en if queries[0][1] else queries[0][0], "warnings": client.warnings}


def parse_slug(link: str) -> str | None:
    m = _SLUG_RE.search((link or "").strip())
    return m.group(1).lower() if m else None


def import_link(db: Session, link: str, client: Client | None = None) -> uuid.UUID:
    require_enabled()
    slug = parse_slug(link)
    if not slug:
        raise AppError("validation_error", detail="url")
    try:
        raw = (client or Client()).job(slug)
    except FreeHireError as exc:
        raise AppError("not_found" if exc.code == "not_found" else "ai_unavailable", detail="freehire") from exc
    if not raw:
        raise AppError("not_found")
    counts = upsert_many(db, [raw])
    db.commit()
    return counts["ids"][0]


def recheck(db: Session, job: Job, client: Client | None = None) -> None:
    """Re-check a FreeHire posting that has not been checked recently; a closed one stops being live. Best effort."""
    if not enabled():
        return
    meta = job.meta or {}
    slug = meta.get("freehire_slug")
    checked = _parse_dt(meta.get("checked_at"))
    if not slug or (checked and datetime.now(UTC) - checked < RECHECK_AFTER):
        return
    try:
        raw = (client or Client()).job(slug)
    except FreeHireError as exc:
        if exc.code == "not_found":          # removed from the index: closed postings never stay in it
            job.is_live = False
            job.meta = {**meta, "checked_at": datetime.now(UTC).isoformat()}
            db.commit()
        return
    job.is_live = not raw.get("closed_at")
    job.meta = {**meta, **_meta(raw)} if raw else {**meta, "checked_at": datetime.now(UTC).isoformat()}
    db.commit()


# ── market data: FreeHire postings per role (market_svc.refresh) and a catalogue refresh in the same run ──
class MarketAdapter:
    name, sample = "api:freehire", False

    def __init__(self, db: Session, roles: list[Role], client: Client | None = None, per_role: int | None = None):
        self.db, self.roles, self.client = db, roles, client or Client()
        self.per_role = per_role or max(settings.freehire_per_role, 25)
        self.errors: list[str] = []
        self.imported = 0

    def postings(self):
        from .market import Posting
        for role in self.roles:
            try:
                raws, _ = self.client.search(q=role_query(role), **fresher_filters(), limit=self.per_role)
            except FreeHireError as exc:
                self.errors.append(f"{role.title_en}: {exc.code}")
                if exc.code == "rate_limited":
                    break
                continue
            try:
                self.imported += upsert_many(self.db, raws, role, embed_now=False)["created"]
            except Exception as exc:  # noqa: BLE001 - the market numbers still count even if an import fails
                logger.warning("freehire import for %s failed: %s", role.title_en, exc)
                self.db.rollback()
            for raw in raws:
                body = _text(raw.get("description") or "")
                tags = " ".join(SLUG_NAMES.get(s, s.replace("-", " ")) for s in raw.get("skills") or [])
                yield Posting(role.title_en, raw.get("title", ""), f"{raw.get('title', '')}\n{tags}\n{body}",
                              self.name, raw.get("url"))
        self.errors.extend(self.client.warnings)
