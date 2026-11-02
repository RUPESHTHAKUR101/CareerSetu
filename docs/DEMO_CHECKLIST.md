# Demo checklist: the 13 hard requirements

Status as of 2 Nov 2026, verified on this machine with: `pytest` (47 passed: unit tests plus the six scenarios
against PostgreSQL 16 + pgvector) and `python -m tests.e2e_browser` (Assamese flow, English flow and officer
dashboard in Microsoft Edge at 360/768/1280 px; screenshots in `backend/var/e2e/`).

**Open item before 4 Nov:** no LLM key has been set, so every AI output so far came from the deterministic
fallbacks (`LLM_PROVIDER=mock`). Requirements 4, 7, 10 and 12 need the real model on stage: set `LLM_PROVIDER` and
`LLM_API_KEY` in `.env`, re-run `pytest` (the scenarios then call the real LLM) and the browser flows.

| # | Requirement | Status | Proof (screen / file) |
|---|---|---|---|
| 1 | Functional, responsive web app (360 / 768 / 1280 px) | **PASS** | `tests/e2e_browser.py` asserts no horizontal scroll at all three widths on every screen; screenshots `backend/var/e2e/*_{360,768,1280}.png`. Full nav from 1024 px, menu button below. |
| 2 | Working backend with APIs | **PASS** | FastAPI, 34 endpoints under `/api/v1`, OpenAPI at `http://localhost:8000/docs`; `GET /api/v1/health` returns db/llm/embeddings status. |
| 3 | Persistent storage: PostgreSQL | **PASS** | PostgreSQL 16 with vector 0.6.2, pg_trgm, pgcrypto, citext (`alembic/versions/0001_initial.py`, `test_db_extensions_unicode_and_trigram`). Data survives logout/login (AS-3 test logs in again and reads the Assamese name back). |
| 4 | Meaningful generative AI integration | **PASS in code, needs key for demo** | One gateway (`app/llm/gateway.py`): resume extraction, profile from text, scoring rubric, score explanation, roadmap, streamed counsellor, job reasons, cover-letter drafts, translit fallback; Pydantic validation + retry + cache + token/latency log (`llm_calls`). Embeddings (multilingual-e5-base) power skill mapping and job retrieval (pgvector HNSW). With no key, the deterministic fallbacks run instead. |
| 5 | Assamese and English both mandatory | **PASS** | `frontend/src/locales/as.json` and `en.json` (227 keys each, `npm run check:i18n`); every prompt has Assamese and English output blocks; seeds carry Assamese names for roles and skills. |
| 6 | Core AI accepts Assamese and English text input | **PASS** | AS-1 (Assamese profile), AS-2 (Assamese question + romanized "moi data analyst hobo bisaru"), EN-1 (English resume). `language.detect_lang` / `input_kind`; romanized text transliterated before processing. |
| 7 | Core AI generates meaningful output in Assamese and English | **PASS (templates) / re-check with key** | AS-1 roadmap and AS-2 answers are Assamese with ৰ and no Bengali drift (asserted); EN-1 output in English. With mock, the Assamese prose comes from fixed templates; the real model must produce it on stage (prompts `llm/prompts/_lang_as_v1.md`). |
| 8 | User can select preferred language | **PASS** | Language pick page plus the header toggle on every page; `PATCH /me` saves `preferred_lang`; the e2e test switches language on the score page without logging out. |
| 9 | One complete workflow end to end in Assamese and in English | **PASS** | `e2e_browser.py` flow A (Assamese: sign up → profile text → confirm skills → Data Analyst → score → roadmap → counsellor) and flow B (English: upload → Software Developer → score → roadmap → jobs → draft). |
| 10 | Assamese is functional, not a translated interface | **PASS (pipeline) / re-check with key** | Assamese input is processed (skill extraction from Assamese script, romanized Assamese read as Assamese, Assamese trigram search) and output is generated in Assamese by the AI tasks, not by translating English. Final confirmation needs the real LLM. |
| 11 | Correct Assamese Unicode rendering, input and storage | **PASS** | UTF-8 database with Unicode-aware ctype (Assamese trigrams work, D-19); NFC before every write (`core/db.py` before_flush); "গৌৰৱ" round-trips (U+0997 U+09CC U+09F0 U+09F1); Noto Sans Bengali bundled locally; "Type in English letters" chips. |
| 12 | AI Assamese accurate and understandable (Assamese, not Bengali) | **PENDING: needs key + native review** | Drift check on every Assamese output with one stricter regeneration (`gateway.py`, unit tests `test_gateway_regenerates_on_bengali_drift`, `test_gateway_flags_persistent_drift`). Native speaker to review `docs/ASSAMESE_REVIEW.md` (34 flagged strings) and 20 fixed prompts with the real model. |
| 13 | ≥ 3 Assamese + 3 English test scenarios, ≥ 1 language-specific | **PASS** | `backend/tests/test_scenarios.py`: AS-1, AS-2 (language-specific: drift + romanized input), AS-3 (language-specific: identical score across languages, Assamese name persistence), EN-1, EN-2 (injection), EN-3 (grounded draft). All pass. |

## Before going on stage

1. `.env`: real `LLM_PROVIDER` + `LLM_API_KEY`; then `pytest` and `python -m tests.e2e_browser` once more.
2. `python -m scripts.seed` and `python -m scripts.seed_demo_cohort` on the demo database (officer dashboard data).
3. Start the API early: it warms the embedding model in the background (about 20 s).
4. Keep `backend/var/e2e/` screenshots and a screen recording as the offline backup.
