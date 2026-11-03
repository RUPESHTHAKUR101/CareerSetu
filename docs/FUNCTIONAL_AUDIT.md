# Functional audit

Every route and interactive element in the frontend, what it calls, and its state. Method: every `api(` call,
`streamChat` and raw `fetch` in `frontend/src` was listed and matched against the FastAPI routes in
`backend/app/api/*.py`; every `<Link>`, `href` and `navigate()` target was matched against the routes in
`frontend/src/App.jsx`; then each flow was exercised by `tests/e2e_browser.py` (Microsoft Edge, 360/768/1280 px)
and by the API tests in `backend/tests/`.

Status: **pass** = works and is covered by a test or the e2e run; **fixed** = was broken during the audit and is
fixed (with a regression test); **cut** = removed. Last run: 3 Nov 2026, with `LLM_PROVIDER=mock` (no key on this
machine: AI text comes from the labelled template fallbacks).

**Result: 0 failing rows, 0 dead buttons, 0 links to undefined routes.** Unknown paths redirect to `/`.

## Routes

| Route | Page | Calls | Status |
|---|---|---|---|
| `/` | Landing | none (in-code preview with labelled sample data) | fixed: "How it works" steps only appeared after scrolling into view; now render on load |
| `/language` | Language pick | `PATCH /me` (when logged in) | pass |
| `/signup` | Signup with consent toggles, password strength | `GET /institutions`, `POST /auth/register` | pass |
| `/login` | Login | `POST /auth/login`, silent `POST /auth/refresh` on 401 | pass (wrong password shows a bilingual error: e2e) |
| `/dashboard` | Student readiness dashboard (post-login home) | `GET /dashboard` | pass |
| `/onboarding` | Stepper: write about yourself or upload | `POST /profile/from-text`, `POST /resumes` | fixed: an empty resume was accepted; now a bilingual "no text found" error |
| `/confirm` | Confirm skills (evidence per skill, add/remove) | `GET /resumes/current`, `GET /skills/search`, `PATCH /resumes/{id}/skills`, `PATCH /me` | pass |
| `/role` | Pick target role | `GET /roles`, `PATCH /me`, `POST /scores` | pass |
| `/explore` | Career recommendations (top 5 with reasons) | `GET /recommendations/roles`, `POST /scores` | pass |
| `/careers` | Browse all roles, compare up to 3 | `GET /careers`, `GET /roles/compare` | pass |
| `/careers/:id` | Career detail | `GET /roles/{id}`, `POST /scores` | pass |
| `/score`, `/score/:id` | Score (hero) | `GET /history` (redirect), `GET /scores/{id}`, `POST /roadmaps` | fixed: template explanations were not labelled "Offline summary" (source not persisted) |
| `/roadmap`, `/roadmap/:id` | Roadmap with goal ticks and pace | `GET /roadmaps/{id}`, `GET/PUT /roadmaps/{id}/progress`, `POST /roadmaps` | pass (ticks persist across reload: e2e) |
| `/progress` | Assessment history | `GET /progress`, `POST /scores` | pass |
| `/chat` | Counsellor (sessions, streaming, chips, copy) | `GET/POST /chat/sessions`, `GET /chat/sessions/{id}`, SSE `POST /chat/sessions/{id}/messages`, `POST /transliterate`, `POST /transliterate/accept` | pass |
| `/interview` | Mock interview | `POST /interview/questions`, `POST /interview/feedback` | pass |
| `/jobs` | Jobs with filters, fit ring, factor bar, save | `GET /roles`, `GET /jobs/recommended`, `POST /applications` | pass |
| `/jobs/:id` | Job detail, skills vs requirements, outreach writer | `GET /jobs/{id}`, `POST /drafts`, `POST /applications` | fixed: the writer unmounted (losing the new draft) when the page reloaded after drafting |
| `/applications` | Board / table tracker | `GET /applications`, `POST /applications` | fixed: page scrolled sideways at 360 px (hidden label positioned against the page) |
| `/drafts` | Drafts list and writer for any company | `GET /drafts`, `POST /drafts` | pass |
| `/history` | Timeline of everything | `GET /history` | pass |
| `/settings` | Language, profile, consents, export, delete | `PATCH /me`, `POST /consents`, `GET /me/export`, `DELETE /me` | pass |
| `/officer` | Cohort dashboard, market data card, CSV | `GET /admin/cohort`, `GET /admin/drift`, `GET /admin/market/runs`, `POST /admin/market/refresh`, `GET /admin/cohort.csv`, `GET /health` (status dot) | fixed: roles with no scored student showed "0 students"; market card said "no refresh" although the seed had calibrated |
| `/officer/openings` | Post and list openings | `GET /roles`, `GET /admin/openings`, `POST /admin/jobs` | pass |
| `/officer/students` | Consented students table with filters | `GET /admin/students` | pass |
| `/start` | Old entry point | redirects to `/dashboard` | pass |

## Interactive elements by area

| Area | Element | Behaviour | Status |
|---|---|---|---|
| Shell | Language switch (header, every page) | Switches UI and AI language, keeps page state, saves `preferred_lang`; score number unchanged (e2e) | pass |
| Shell | Sidebar collapse, mobile bottom tabs, "More" sheet, user menu, logout, skip link | Navigation only | pass |
| Shell | Status dot (officer only) | Polls `/health` every 30 s: model, last source, cache mode, quota | pass |
| Inputs | "Type in English letters" toggle and Assamese chips | `/transliterate` after a space; chip inserts the word | pass (e2e picks the chip for "moi") |
| Onboarding | Tabs, example chips (Assamese / English / English letters), file drop, remove file | Client side; upload shows real status steps | pass |
| Confirm | Expand evidence, remove/undo, add from search | Saved with "Confirm and choose a role" | pass |
| Role | Family filter chips, search, role cards (radio), "Not sure? Explore careers" | | pass |
| Score | Score another role, three CTAs, "How this was calculated", skill levels "Show more" | | pass |
| Roadmap | Goal checkboxes (optimistic, rolled back on error, toast), pace 5/10/15/20+, regenerate in current language, resource links | | pass |
| Progress | Role switcher, Reassess now | New score adds a point and a delta | pass |
| Careers | Search, compare toggles (max 3), compare drawer, detail, "Score me for this" | | pass |
| Counsellor | Suggestion chips, send, new conversation, session list, copy, mock interview link | | pass |
| Jobs | Role / location / fit range / Assam-only filters, clear filters, save, view | | pass |
| Outreach writer | Type, recipient, tone, language, write, edit subject/body, copy, open in email | Unsupported claims shown in red | pass |
| Applications | Board/table switch, move stage | Optimistic update, toast | pass |
| Settings | Profile save, consent toggles, export JSON, delete with confirmation dialog | | pass |
| Officer | Export CSV (aggregated, no names), Refresh now with source select, post opening | | pass (e2e downloads the CSV and runs a refresh) |

## Backend routes with no direct UI caller (kept on purpose)

`GET /drafts/{id}`, `GET /roles/{id}/market` (the same data is embedded in score and career responses),
`POST /detect-lang`: public API for tests and integrations, documented at `/docs`.

## Failure paths (backend tests in `tests/test_failure_paths.py`)

Wrong password, refresh-token rotation and reuse refusal, invalid access token, oversize file, wrong file type,
corrupt PDF, empty DOCX, LLM quota error (the request succeeds, the answer is marked `fallback` and the UI shows
"Offline summary"). Replay mode with no network: `tests/test_resilience.py` (recorded answers served with no provider).
