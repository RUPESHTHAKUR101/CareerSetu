# Career Setu · কেৰিয়াৰ সেতু

A bilingual **Assamese + English** career and placement navigator for students of Assam colleges.
Upload a resume (or write about yourself in Assamese, English or romanized Assamese), get a market-fit score
with its working shown, skill gaps, a 4–12 week roadmap with free resources, a counsellor who answers in your
language, ranked jobs and grounded cover-letter drafts. Placement cells see cohort gaps from consented students only.

Stack: React 18 + Vite + Tailwind + react-i18next · FastAPI (Python 3.12) · SQLAlchemy 2 + Alembic ·
PostgreSQL 16 with pgvector, pg_trgm, pgcrypto, citext · multilingual-e5-base embeddings (local) ·
LLM gateway for Gemini or Claude · IndicXlit (MIT) for Roman → Assamese typing.

## Run it (≤ 10 commands)

Prerequisites: Python 3.12, Node 20+, and Docker **or** the no-Docker Postgres below.

```bash
cp .env.example .env                       # 1. then edit: JWT_SECRET, LLM_PROVIDER/LLM_API_KEY, SEED_DEMO_PASSWORD
docker compose up -d db redis              # 2. Postgres 16 + pgvector on :5433, Redis on :6380
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt   # 3. (macOS/Linux: .venv/bin/pip)
.venv/Scripts/alembic upgrade head         # 4. schema + extensions
.venv/Scripts/python -m scripts.seed       # 5. roles, ~150 skills, 50 demo jobs, translit words, demo accounts
.venv/Scripts/uvicorn app.main:app --port 8000      # 6. API on http://localhost:8000 (docs at /docs)
cd ../frontend && npm install && npm run dev        # 7. app on http://localhost:5173
```

For the placement-cell dashboard demo, also run `.venv/Scripts/python -m scripts.seed_demo_cohort` (ten fictional
DUIET students, eight of whom share with the placement cell).

Optional: `docker compose --profile xlit up -d xlit` starts the IndicXlit transliteration service (first build is
slow; it downloads the Assamese model). Without it, transliteration falls back to the curated dictionary, then
the LLM, then built-in rules, so typing in English letters always works.

### No Docker (Windows)

If Docker cannot run (for example WSL2 reports `HCS_E_HYPERV_NOT_INSTALLED`), replace step 2 with:

```bash
cd backend && .venv/Scripts/python -m scripts.local_pg setup     # once; later: ... local_pg start | stop | status
```

It assembles PostgreSQL 16.2 + pgvector 0.6.2 (from the `pgserver` PyPI wheel) with the official EnterpriseDB 16.2
contrib modules (pg_trgm, pgcrypto, citext) under `.local/` (git-ignored), on the same port 5433. See docs/DECISIONS.md D-06/D-18.

### Demo accounts

Created by the seeder with the password in `SEED_DEMO_PASSWORD`:
`student.as@demo.careersetu.in` (অসমীয়া), `student.en@demo.careersetu.in` (English), `officer@demo.careersetu.in` (placement cell, DUIET).

### LLM

Set `LLM_PROVIDER=gemini` (or `anthropic`) and `LLM_API_KEY`. Models: `LLM_MODEL_FAST` for extraction/rubrics,
`LLM_MODEL_SMART` for writing/counselling. With `LLM_PROVIDER=mock` or no key, every AI task uses deterministic,
grounded fallbacks (templates in both languages). That is fine for tests, but not what the demo should show.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q
```

Unit tests (language detection, Bengali-drift, transliteration, NFC, scoring math, parser hidden text, gateway
retry/drift) always run with a mocked LLM. The six scenario tests (AS-1..3, EN-1..3) in `tests/test_scenarios.py`
run when `TEST_DATABASE_URL` is set (the test database is wiped and re-seeded) and use the real LLM when a key is set.
`npm run check:i18n` in `frontend/` checks that as.json and en.json have the same keys.

Browser check (API and Vite running): `.venv/Scripts/python -m tests.e2e_browser` drives the Assamese flow, the
English flow and the officer dashboard in the installed Microsoft Edge, checks there is no horizontal scroll at 360,
768 and 1280 px, and saves screenshots to `backend/var/e2e/`.

Assamese strings for native review: `python -m scripts.assamese_review` regenerates `docs/ASSAMESE_REVIEW.md`.

## Layout

```
backend/app/
  api/        auth.py (identity, consent, export/delete), core.py (all feature routes)
  core/       config, db (NFC before every flush), security (argon2, JWT), errors (bilingual), ratelimit, deps
  llm/        gateway.py, providers.py (Gemini, Claude), language.py (detect_lang, bengali_drift),
              untrusted.py (injection scan), fallbacks.py, prompts/<task>_v1.md
  parsers/    ResumeParser (PDF/DOCX/TXT, hidden-text stripping), sections, text_clean
  scoring/    ScoringEngine (code-computed total), checks, texts (bilingual fixes), rubric_fallback
  services/   resumes, skills (alias → trigram → embedding), scoring_service, guidance (roadmap, chat), jobs, embeddings
  translit/   service (override → IndicXlit → LLM → rules), rules
backend/alembic/   0001_initial.py (extensions, enums, all tables, HNSW + trigram indexes)
backend/scripts/   seed.py, local_pg.py
db/seeds/          skills.json, roles.json, jobs.json, translit_overrides.json, institutions_users.json
frontend/src/      pages/, components/ (Header language toggle, AssameseInput with transliteration chips), locales/as.json, en.json
services/xlit/     IndicXlit sidecar (Python 3.9)
docs/              CAREER_SETU.md (spec), RESUMEDOG_AUDIT.md, PORTING_LOG.md, DECISIONS.md, DEMO_CHECKLIST.md,
                   DEMO_SCRIPT.md, DEPLOYMENT.md, ASSAMESE_REVIEW.md
```

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): frontend on Vercel/Netlify, API on Render/Railway, managed Postgres
(Neon or Supabase) with the four extensions.
