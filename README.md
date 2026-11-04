# Career Setu · কেৰিয়াৰ সেতু

An Assamese-first, bilingual (**অসমীয়া + English**) AI career-guidance and placement-readiness platform for students
in Assam. A student registers and verifies their email, completes a profile (or uploads a resume and lets AI build it,
reviewing every field), and gets: skill analysis with evidence-based proficiency, semantic skill matching (including
transferable skills), personalised and justified career recommendations, a skill-gap analysis per role, a six-phase
learning roadmap with tickable tasks, **real jobs from FreeHire** ranked by an explained match score, a placement
readiness dashboard with next actions, and a counsellor that knows the whole profile. Every AI answer follows the
chosen language; the backend enforces it (Bengali drift and English drift are detected and regenerated).

Stack: React 18 + Vite 5 + Tailwind + react-i18next · FastAPI (Python 3.11/3.12) · SQLAlchemy 2 + Alembic ·
PostgreSQL 16 with pgvector · multilingual-e5-base embeddings · one LLM gateway (OpenRouter free models by default;
Gemini/Claude optional) with schema validation, retry, cache and language checks · FreeHire job API.

## The student journey

1. **Register** (name, email, password, confirm) → 6-digit **email code** (SMTP) → **Complete your profile**:
   personal, academic (CGPA, backlogs, semester), technical, professional (projects, internships, certifications,
   hackathons), career preferences. Forgot-password reset by emailed code (all sessions signed out).
2. **Upload your resume – let AI build your profile**: PDF/DOCX → text on the server → `resume_extract` (v2) to
   validated JSON with the resume line for every item → a review screen. Existing values are never overwritten
   silently (conflicts must be ticked), items whose line does not show them are flagged "check this", proficiency is
   "unknown" unless the resume proves use.
3. **Recommendations** (`/explore`): every role ranked by 70% skill compatibility + 30% semantic similarity; the top 5
   explained (why, what you have, what is missing, learn next, projects, job titles to search, timeline).
4. **Skill gap** (`/gap/:role`): possessed / partly there (weak evidence, profile-only, transferable) / missing
   essentials / optional, learning priorities with hour estimates, recruiter signals, an AI strategy and project ideas.
5. **Roadmap**: six phases (foundation, core skills, practice, portfolio, interview, placement), each with objectives,
   topics, resources (curated links only), exercises, projects, tasks and outcomes; durations from the gap's hours and
   the student's weekly time; progress persisted; "adapt" when skills change.
6. **Jobs**: live FreeHire postings fetched from the profile (target and preferred roles, internship/full-time),
   North-East first; search, filters, sort, pagination; match % = documented factors; clear empty states. No demo jobs.
7. **Dashboard**: readiness v2 (six measured parts, "not measured" when data is missing) kept separate from profile
   completeness, skill compatibility, resume quality and role fit; technical, resume, career-progress and job-market
   sections; next actions from the student's own data.
8. **Counsellor**: streaming, bilingual, with the whole file in context (profile, gap, recommendations, roadmap
   progress, readiness, real matched jobs).

How every number is calculated: [docs/SCORING.md](docs/SCORING.md). The scoring review (flaws found, fixes, test
results on contrasting profiles): [docs/SCORING_REVIEW.md](docs/SCORING_REVIEW.md).

## Run it on Windows (Git Bash or PowerShell)

Prerequisites: Python 3.11 or 3.12, Node 20+. Docker is optional.

```bash
cp .env.example .env                      # then set JWT_SECRET, SEED_DEMO_PASSWORD, OPENROUTER_API_KEY, SMTP_* (HF_HOME if C: is full)
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m scripts.local_pg setup          # PostgreSQL 16 + extensions on port 5433 (or: docker compose up -d db)
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m scripts.seed                    # roles, skills, sample market data, demo accounts (no jobs)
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
cd backend && .venv/Scripts/python -m pytest -q          # 141 tests: unit, scenarios, API, auth, profile, gap, jobs, failure paths
cd backend && .venv/Scripts/python -m scripts.live_smoke  # whole journey against real FreeHire (+ OpenRouter when a key is set)
cd backend && .venv/Scripts/python -m scripts.scoring_review  # the scoring experiment in docs/SCORING_REVIEW.md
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
                   market_refresh, build_market_corpus, assamese_golden, assamese_review, local_pg,
                   live_smoke, scoring_review
db/seeds/          skills (315), roles (22), market_corpus (labelled sample), market_feeds, demo_cache
frontend/src/      components (design system, shell, charts), pages, locales/as.json + en.json
docs/              SCORING, SCORING_REVIEW, DECISIONS, DEMO_SCRIPT, DEMO_CHECKLIST, DEPLOYMENT, FUNCTIONAL_AUDIT, ASSAMESE_REVIEW, screenshots/
```

Jobs are never sample data: every listing comes from FreeHire (or an opening a college's placement cell posts). The
labelled sample corpus only calibrates role skill weights (snapshots say "sample data"), and seeded history points say
"demo data". When the AI provider fails, screens say so ("AI service did not answer") and show only what was computed
from the student's own data.
Market data never comes from sites whose terms forbid automated access (Naukri, LinkedIn, Indeed, Hirect and similar).

Deployment (Vercel/Netlify + Render/Railway + Neon/Supabase, and the offline fallback): [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).


