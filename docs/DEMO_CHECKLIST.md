# Demo checklist

Status as of 3 Nov 2026 on the development machine (Windows 11, Git Bash, no Docker): `pytest` 99 passed;
`npm run build` and `npm run check:i18n` (715 keys in both languages) pass; `python -m tests.e2e_browser` passes the
Assamese, English and officer flows in Microsoft Edge with no horizontal scroll at 360, 768 and 1280 px;
`python -m scripts.doctor` is green except the LLM key (none on this machine yet).

## The night before (needs internet)

1. Put a real key in `.env`: `LLM_PROVIDER=gemini`, `LLM_API_KEY=...` (Google AI Studio).
2. `cd backend` then `.venv/Scripts/python -m scripts.check_models` and set `LLM_MODEL_FAST` / `LLM_MODEL_SMART` to
   comma-separated lists of models that answered OK (each free model has its own daily quota).
3. `.venv/Scripts/python -m scripts.doctor` until everything is PASS.
4. `.venv/Scripts/python -m scripts.reset_demo` (rich demo state).
5. `.venv/Scripts/python -m scripts.record_demo`: runs the demo path and the six scenarios once with the real model
   and records every answer; it exports `db/seeds/demo_cache.json` (commit it).
6. `.venv/Scripts/python -m scripts.assamese_golden`: 20 Assamese prompts through the real model, results in
   `docs/ASSAMESE_GOLDEN.md`. Read the answers; any FAIL row is a prompt or model problem to fix before the demo.
7. `.venv/Scripts/python -m scripts.reset_demo` again (the recording added test students).
8. Rehearse the 7-minute script once with `LLM_DEMO_CACHE=replay` in `.env` and Wi-Fi off.

## On stage

1. `.env`: `LLM_DEMO_CACHE=replay` (recorded answers first, live model for anything else when online).
2. `cd backend` then `.venv/Scripts/python -m scripts.start_all --demo` (opens the API and web in their own windows,
   waits for the embedding model).
3. Open http://127.0.0.1:4173 in two windows (student.as@ and officer@), see DEMO_SCRIPT.md.
4. Never press Ctrl+C in the Postgres or API window during the demo; close windows only afterwards.

## The 13 hard requirements

| # | Requirement | Status | Proof |
|---|---|---|---|
| 1 | Responsive web app | PASS | e2e asserts no horizontal scroll at 360/768/1280 on every page it visits; `docs/screenshots/` |
| 2 | Backend with APIs | PASS | FastAPI, about 60 endpoints under `/api/v1`, OpenAPI at `/docs`; `/health` reports DB, model, AI source, quota, cache |
| 3 | Persistent storage | PASS | PostgreSQL 16 + pgvector, pg_trgm, pgcrypto, citext; migrations 0001-0003 |
| 4 | Meaningful generative AI | PASS in code; live output needs the key | one gateway: extraction, rubric, explanations, roadmaps, streamed counsellor, job and career reasons, six outreach types, mock interview; model chains, quota fallthrough, record/replay |
| 5 | Assamese and English | PASS | 715 UI keys in both files; every AI task has an Assamese output path with drift check |
| 6 | Core AI accepts Assamese input | PASS | AS-1 Assamese profile, AS-2 Assamese and romanised questions, Assamese mock-interview answers |
| 7 | Core AI outputs Assamese | PASS in code; re-check with key | Assamese roadmap, counsellor, explanations, drafts, career reasons; `scripts/assamese_golden.py` |
| 8 | Choose language | PASS | language pick page and the header switch on every page; saved to the profile |
| 9 | One complete workflow in each language | PASS | e2e flow A (Assamese) and flow B (English) |
| 10 | Assamese functional, not translated UI | PASS | Assamese processed natively (romanised read as Assamese, Assamese trigram search, Assamese generation) |
| 11 | Assamese Unicode rendering, input, storage | PASS | NFC before every write, UTF-8 DB with Unicode ctype, Noto Sans/Serif Bengali bundled, ৰ/ৱ preserved |
| 12 | Accurate Assamese (not Bengali) | PENDING: key + native review | drift check on every Assamese output; `docs/ASSAMESE_REVIEW.md` (95 flagged strings) |
| 13 | 3 + 3 test scenarios | PASS | `tests/test_scenarios.py` AS-1..3, EN-1..3 |

## Backup

`docs/screenshots/` (1280 px, from the e2e run) and a screen recording of the script.
