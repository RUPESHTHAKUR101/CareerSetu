# Career Setu: build report (3 Nov 2026)

Everything added to Career Setu in this session, for the Game of Codes demo on 4 Nov 2026 (PS-02 SkillBridge).
Starting point: the working repo at commit `facc29a` (47 tests). End point: commit `0ce0d2a` on `main`, not pushed.

## 1. Status at a glance

| Check | Result |
|---|---|
| Backend tests (`pytest -q`) | **99 passed** (was 47), incl. the six required scenarios AS-1..3 and EN-1..3 |
| Frontend build and language check | build passes; **715 UI strings**, identical keys in `as.json` and `en.json`; no Bengali র |
| Browser end-to-end (Edge) | Assamese, English and placement-cell flows pass; no sideways scroll at 360 / 768 / 1280 px |
| `scripts.doctor` | all green except **LLM key** (none on this machine) |
| Real AI output | **not verified yet**: without a key every AI text is a labelled template ("Offline summary") |
| Commits | 8 commits, no AI credit lines, no mention of the reference project |

## 2. Features by area

### 2.1 AI layer: reliable for a live demo

* **Model fallback chains.** `LLM_MODEL_FAST` and `LLM_MODEL_SMART` accept ordered lists. Free quota is per model, so
  on a 429 or quota error the next model answers and the exhausted one is skipped until its retry time.
* **Optional second provider.** OpenRouter (free models) as a last resort, only when its key is set.
* **Record and replay.** `LLM_DEMO_CACHE=record` stores real answers; `replay` serves them first with zero API calls
  and no internet. Recordings survive a database re-seed. Scripts: `record_demo`, `load_demo_cache`, `check_models`.
* **Honest labels.** Every AI answer reports `live`, `cache` or `fallback`; template answers show "Offline summary"
  in the UI.
* **Status.** `/health` reports the active model, quota hints, cache mode, last answer source and whether the
  embedding model has loaded. A status dot shows this on placement-cell pages only.
* **New AI tasks.** Career reasons, outreach writer (prompt v2), mock-interview questions and feedback, each with an
  Assamese output path, drift check and a deterministic fallback.

### 2.2 Student features

| Feature | What it does |
|---|---|
| Readiness dashboard (new home) | Readiness gauge (50% role score + 25% roadmap + 15% profile + 10% applications, shown with its working), score trend, skill radar, roadmap progress, applications funnel, learning streak, top 3 next actions |
| Onboarding stepper | Profile → Resume → Confirm skills → Target role; write in Assamese / English / English letters, or upload PDF/DOCX with live status steps |
| Confirm skills | Grouped by category; each skill shows the resume line that proves it and a confidence dot; add by search in either script |
| Score page | Animated gauge, 7 weighted parts, top 3 fixes with point gains, skill levels (Strong / Intermediate / Beginner / Missing) with High / Medium / Low priority, radar vs the role, "how this was calculated" with config version and market snapshot. Same number in both languages |
| Market-adjusted scoring | Role skill weights follow posting demand, at most ±30% from the curated baseline; labelled sample corpus so it works offline |
| Roadmap | Week timeline, tickable goals (saved, optimistic), hours-per-week pace (5/10/15/20+) that re-plans the weeks, free resource cards |
| Progress | Every score is saved as a snapshot; line chart of score and readiness, "+N since last time" (demo history labelled) |
| Careers | Browse all 22 roles in Assamese and English, detail page with skills, demand and free resources, compare up to 3 side by side |
| Explore careers | Top 5 roles ranked in code (skill overlap + profile similarity) with a one-line AI reason each |
| Counsellor | Session list, streaming answers, suggestion chips, copy button, romanised Assamese read as Assamese, link to mock interview |
| Mock interview | 5 questions for the target role in the student's language, short feedback and a stronger answer built only from what was said |
| Jobs | Filters (role, location, fit range, Assam only), fit ring, factor breakdown (skills 60%, experience, education, preference, location 10% each), save to tracker |
| Outreach writer | Cover letter, cold email, LinkedIn note (≤300 chars), referral request, follow-up, thank-you; tone and language; every claim quotes a resume line; copy and open in email |
| Applications | Board and table: Saved → Drafted → Applied → Interview → Offer / Rejected |
| History, Settings | Timeline of everything; profile, language, consent toggles, data export, account delete |

### 2.3 Placement-cell features

* Cohort KPIs, average readiness by target role, top skill gaps, score distribution: consenting students only.
* Students who share: table with readiness, latest score, roadmap progress and top gaps.
* Openings: post and list openings.
* Export CSV: aggregated numbers only, no names.
* Market data card: Refresh now (sample corpus / official RSS feeds / job API), run status, postings counted,
  changed weights, SAMPLE DATA or LIVE badge. Blocks Naukri, LinkedIn, Indeed, Hirect and similar in code,
  respects robots.txt, honest user agent, one request per second.

### 2.4 Content and data

* Roles: 8 → **22** (ML Engineer, DevOps/Cloud, QA, Cybersecurity, Digital Marketing, Content Writer, Civil,
  Electrical, Mechanical, Bank Clerk IBPS, SSC CGL, Railway NTPC, School Teacher TET/B.Ed, Customer Support BPO).
* Skills: about 167 → **315**, with Assamese names and romanised aliases; translated names flagged for review.
* Sample market corpus (168 postings, labelled "sample, not live market data").
* No salaries, vacancy counts or invented openings anywhere.

### 2.5 Design

* New look: Brahmaputra ink blue, Muga gold, tea green, gamosa red; gamosa stripe and jaapi pattern used sparingly.
* Self-hosted fonts (Inter, Fraunces, Noto Sans and Serif Bengali) so it works offline; Assamese line height 1.8.
* Component library: buttons, fields, toggles, cards, stat tiles, badges, tabs, stepper, gauges, skeleton loaders,
  empty states, toasts, dialogs, accordion, data table; charts with text alternatives.
* App shell: sidebar on desktop, bottom tab bar with "More" sheet on mobile, language switch one tap away.
* Landing page: hero with a product preview, Assamese/English side by side, how it works, features, Assam career
  paths, trust block.

## 3. Tooling and docs

| Item | Purpose |
|---|---|
| `scripts/doctor.py` | Checks Python, Node, .env, Postgres + extensions + ctype, migrations, seed data, embedding model, LLM key and models, cache, ports, fonts; gives a fix for each failure |
| `scripts/start_all.py --demo` | Starts Postgres, API and the production web app, each in its own window |
| `scripts/reset_demo.py` | Demo accounts with finished flows, ticked goals, applications, drafts and labelled history |
| `scripts/market_refresh.py` | Market calibration from a file, RSS feeds or a job API |
| `scripts/assamese_golden.py` | 20 Assamese prompts through the real model, checked for ৰ, Bengali drift, NFC and invented facts |
| Migrations 0002, 0003 | Roadmap progress, readiness config, market columns, draft metadata, assessment snapshots, market runs |
| Docs | `FUNCTIONAL_AUDIT.md`, `SCORING.md`, `DECISIONS.md` (D-26 to D-42), `DEMO_SCRIPT.md` (7 min), `DEMO_CHECKLIST.md`, `DEPLOYMENT.md`, `ASSAMESE_REVIEW.md`, `README.md`, `screenshots/` |

## 4. Bugs found and fixed

1. An empty resume was accepted; it now gets a clear bilingual message.
2. A new draft vanished from the job page right after writing it.
3. Template explanations were not labelled "Offline summary" (source not saved).
4. The clean test resume was flagged as hiding text (a line ran past the page edge).
5. Applications, roadmap and drafts scrolled sideways on phones.
6. "How it works" steps on the landing page were invisible until scrolled into view.
7. Placement-cell view listed roles with 0 students; market card said "no refresh" after seeding.
8. Optional job-API keys in `.env` were never read.
9. Dev setup: Vite now binds 127.0.0.1 (Windows IPv6 issue); start-up waits for the embedding model.

## 5. Not done or limited

* **Real AI not verified**: needs a Gemini key (see section 6).
* Dark mode: cut.
* Screenshots of landing, dashboard, score, roadmap, progress, careers, officer, job detail and applications were
  reviewed by eye; the other pages pass the automated checks only.
* Without a key, the template roadmap repeats "Portfolio project" for the last weeks.
* On this laptop Postgres stopped several times when a Ctrl+C reached its console; use `start_all` and do not press
  Ctrl+C in the service windows.

## 6. What the team must do before the demo

1. Put a Gemini key in `.env` (`LLM_PROVIDER=gemini`, `LLM_API_KEY`).
2. From `backend/`: `.venv/Scripts/python -m scripts.check_models`, set the model lists, then `scripts.record_demo`
   (commit `db/seeds/demo_cache.json`), `scripts.assamese_golden`, and `scripts.reset_demo`.
3. Rehearse once with `LLM_DEMO_CACHE=replay` and Wi-Fi off (`docs/DEMO_CHECKLIST.md`).
4. Native speaker reviews the 95 flagged strings in `docs/ASSAMESE_REVIEW.md`.
5. Optional: OpenRouter and Adzuna keys, official RSS feeds in `db/seeds/market_feeds.json`.
6. Push to GitHub.
7. Free space on C: (about 1 GB left).
