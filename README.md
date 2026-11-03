# Career Setu · কেৰিয়াৰ সেতু

A bilingual **Assamese + English** career and placement navigator for students of colleges in Assam. Upload a resume or write about yourself in Assamese, English or Assamese typed in English letters, and
get a role-fit score that shows its working, skill levels and gaps, a 4-12 week roadmap you can tick off, a counsellor
who answers in your language, ranked jobs, outreach drafts where every claim quotes your resume, and a placement
readiness dashboard. Placement cells see cohort gaps from consenting students only and can refresh market data.

Stack: React 18 + Vite 5 + Tailwind 3.4 + react-i18next + recharts + framer-motion · FastAPI (Python 3.11/3.12) ·
SQLAlchemy 2 + Alembic · PostgreSQL 16 with pgvector, pg_trgm, pgcrypto, citext · multilingual-e5-base embeddings
(local) · one LLM gateway for Gemini or Claude (model chains, optional OpenRouter, record/replay) · IndicXlit for
Roman to Assamese typing.

## What it does

| For students | For placement cells |
|---|---|
| Write about yourself (Assamese, English or English letters) or upload PDF/DOCX; skills with the resume line that proves each | Cohort KPIs, readiness by role, top skill gaps, score distribution, consented students only |
| Resume library: up to 10 named resumes, one active; score any of them for any role and compare | |
| Role-fit score (same number in both languages), seven weighted parts, top fixes with point gains, skill levels and priorities, market calibration | Students who share: readiness, latest score, top gaps |
| Roadmap with goal ticks, pace selector, free resources | Post openings; export aggregated CSV (no names) |
| Readiness dashboard and progress over time | Market data: refresh from the sample corpus, official RSS feeds or a job API, with run history |
| Careers browse, detail and compare; recommendations for you | AI status dot: model, last answer source, quota, cache mode |
| Counsellor (streaming, Assamese chips), mock interview | |
| Jobs with fit ring and factor breakdown; applications board; outreach writer (6 types) | |
| Live jobs from company career pages via [FreeHire](https://freehire.me) (North-East first, then India): find fresh jobs, paste a job link, ghost-job warnings; off by default (`FREEHIRE_ENABLED`, needs a FreeHire API plan to show to students, see D-46) | Market refresh from FreeHire postings (same switch) |

How every number is calculated: [docs/SCORING.md](docs/SCORING.md).

## Run it on Windows (Git Bash or PowerShell)

Prerequisites: Python 3.11 or 3.12, Node 20+. Docker is optional.

```bash
cp .env.example .env                      # then set JWT_SECRET, SEED_DEMO_PASSWORD, LLM_API_KEY (and HF_HOME if C: is full)
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m scripts.local_pg setup          # PostgreSQL 16 + extensions on port 5433 (or: docker compose up -d db)
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m scripts.seed                    # roles, skills, demo jobs, sample market data, demo accounts
.venv/Scripts/python -m scripts.seed_demo_cohort        # ten fictional students for the placement-cell view
.venv/Scripts/python -m scripts.reset_demo              # demo accounts with finished flows and history
(cd ../frontend && npm install)
.venv/Scripts/python -m scripts.doctor                  # checks everything, with a fix for each problem
.venv/Scripts/python -m scripts.start_all --demo        # DB, API and the web app, each in its own window
```

Open http://127.0.0.1:4173 (production build). For development use `scripts.start_all` without `--demo`
(dev server on http://127.0.0.1:5173, API on http://127.0.0.1:8000, docs at `/docs`). macOS/Linux: use
`.venv/bin/python`.

Demo accounts (password = `SEED_DEMO_PASSWORD`): `student.as@demo.careersetu.in` (অসমীয়া),
`student.en@demo.careersetu.in` (English), `officer@demo.careersetu.in` (placement cell, DUIET).

## AI: live, recorded or offline

* `LLM_PROVIDER=gemini` + `LLM_API_KEY`. `LLM_MODEL_FAST` / `LLM_MODEL_SMART` take ordered lists; on a quota error
  the next model is used. `python -m scripts.check_models` shows which models your key can call.
* `LLM_DEMO_CACHE=record` stores real answers; `python -m scripts.record_demo` records the whole demo path and exports
  `db/seeds/demo_cache.json`. `LLM_DEMO_CACHE=replay` serves them first, with no network needed
  (`python -m scripts.load_demo_cache` loads the committed file).
* Without a key, every AI task uses deterministic templates, and the UI labels them "Offline summary".

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q          # 99 tests: unit, scenarios AS-1..3 / EN-1..3, API, failure paths
cd frontend && npm run build && npm run check:i18n         # build, and as.json/en.json have the same keys
cd backend && .venv/Scripts/python -m tests.e2e_browser    # Edge: Assamese, English and officer flows at 360/768/1280 px
```

Scenario and API tests need `TEST_DATABASE_URL` (a scratch database, wiped and re-seeded). The browser test needs the
API and the web app running (`scripts.start_all --demo`); `--docs` copies screenshots to `docs/screenshots/`.
Assamese quality: `python -m scripts.assamese_golden` (20 prompts, real model) and `python -m scripts.assamese_review`
(strings for a native reviewer).

## Layout

```
backend/app/
  api/        auth.py (identity, consent, export/delete), core.py (feature routes)
  core/       config, db (NFC before every flush), security, bilingual errors, rate limit
  llm/        gateway (routing, validation, retry, cache, drift check, record/replay), providers (Gemini, Claude,
              OpenRouter), demo_cache, fallbacks, prompts/<task>_v<n>.md
  parsers/    resume parser (PDF/DOCX, hidden-text stripping)
  scoring/    ScoringEngine (code-computed total), levels (skill levels and priority), texts
  services/   resumes, skills, scoring_service, guidance (roadmap, counsellor), jobs, match_factors, careers,
              dashboard (readiness, progress), market (adapters, calibration, runs), interview, embeddings
backend/alembic/   0001_initial, 0002_readiness_market, 0003_progress_market_runs
backend/scripts/   seed, seed_demo_cohort, reset_demo, record_demo, load_demo_cache, check_models, doctor, start_all,
                   market_refresh, build_market_corpus, assamese_golden, assamese_review, local_pg
db/seeds/          skills (315), roles (22), jobs (50 demo), market_corpus (labelled sample), market_feeds, demo_cache
frontend/src/      components (design system, shell, charts), pages, locales/as.json + en.json
docs/              SCORING, DECISIONS, DEMO_SCRIPT, DEMO_CHECKLIST, DEPLOYMENT, FUNCTIONAL_AUDIT, ASSAMESE_REVIEW, screenshots/
```

Demo and sample data are labelled as such everywhere: job listings say "Sample listing for the Career Setu demo",
market snapshots built from the sample corpus say "sample data", and seeded history points say "demo data".
Market data never comes from sites whose terms forbid automated access (Naukri, LinkedIn, Indeed, Hirect and similar).

Deployment (Vercel/Netlify + Render/Railway + Neon/Supabase, and the offline fallback): [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).


