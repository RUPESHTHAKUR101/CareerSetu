# Decisions log

Choices made without stopping to ask, per the build brief. Newest at the bottom of each section.

## Workspace

* **D-01 ResumeDOG location.** The brief expects `./resumedog`; the project lives at
  `C:\Users\Gaura\Downloads\ResumeDOG-main (1)\ResumeDOG-main`. It is read in place (read only) and was not
  copied or moved. The brief's "./resumedog" refers to that path throughout these docs.
* **D-02 Repo.** `career-setu/` is its own git repository. The Desktop-level repo above it is not used.
* **D-03 Spec.** `docs/CAREER_SETU.md` is the text of "Career Setu Technical & Implementation Document" (PDF,
  31 Oct 2026). Where the PDF extraction mangled Assamese conjuncts, the build prompt's spelling is used.

## Porting

* **D-04 Parser licence.** ResumeDOG's PDF reader uses PyMuPDF (AGPL-3.0) and its DOCX path needs LibreOffice;
  the parser module itself is vendored from a third-party repository. Career Setu re-implements the parser on
  pdfplumber (MIT) + python-docx (MIT), porting only the generic cleaning rules and ideas. See PORTING_LOG.md.
* **D-05 No scoring to port.** ResumeDOG has no ATS/scoring logic; `ScoringEngine` is new code.

## Environment

* **D-06 No Docker on this PC.** Docker Desktop is installed but its engine cannot start: WSL2 fails with
  `HCS_E_HYPERV_NOT_INSTALLED` (the "Virtual Machine Platform" Windows feature is off and/or virtualisation is
  disabled in BIOS). Fixing that needs admin rights and a reboot, so it was not done automatically.
  `docker-compose.yml` is still the supported local setup; see README for the no-Docker alternatives
  (managed Postgres such as Neon/Supabase, or a native PostgreSQL 16 + pgvector install).
* **D-07 pgserver rejected.** The PyPI `pgserver` wheel ships Postgres + pgvector for Windows but not the
  contrib extensions (pg_trgm, pgcrypto, citext) the schema requires, so it cannot run the migration.
* **D-08 Redis optional.** Rate limiting uses Redis when `REDIS_URL` is set and an in-process window otherwise.

## LLM and language

* **D-09 `mock` provider.** No LLM key was available while building. `LLM_PROVIDER=mock` (or a missing key)
  routes every task to a deterministic fallback in `app/llm/fallbacks.py`. The same fallbacks are the gateway's
  "safe fallback" when a real provider errors or returns invalid JSON twice. The demo needs a real key
  (`LLM_PROVIDER=gemini|anthropic`, `LLM_API_KEY`).
* **D-10 Default models.** Gemini: `gemini-2.5-flash` (fast) / `gemini-2.5-pro` (smart). Anthropic:
  `claude-haiku-5-5` (fast) / `claude-opus-5-5` (smart, with the server-side refusal fallback enabled). Both
  are overridable via `LLM_MODEL_FAST` / `LLM_MODEL_SMART`. No `temperature` is sent to Claude (current models
  reject it); depth is set with `output_config.effort` (low for extraction, medium for writing).
* **D-11 Drift repair.** When Bengali drift survives the stricter regeneration, the output is kept, `drift_flag`
  is set and logged, and the letter র is replaced by ৰ (in Assamese script র is always a mis-encoding).
  Bengali-only words are left as they are for the reviewer to see.
* **D-12 Hidden text is flagged, not scored.** Hidden/white text is removed by the parser and written to
  audit_log, but it does not lower the score: EN-2 requires the injected copy to score exactly like the clean copy.
  Instruction-like visible lines are likewise removed before scoring and before any LLM call.
* **D-13 Rubric cache ignores language.** The `score_rubric` task is not language-sensitive, so its cache key has
  no `lang`: scoring the same resume in Assamese and English reuses the same rubric and gives the identical total.
* **D-14 Transliteration chain.** Overrides (translit_overrides + romanized skill aliases) -> IndicXlit sidecar
  (Python 3.9 container, because fairseq does not build on 3.12) -> LLM `translit` task -> built-in rule-based
  transliterator (`app/translit/rules.py`). Rules never emit Bengali র.

## Schema additions (beyond the brief's table list)

* **D-15** `refresh_tokens` (rotation + reuse detection), `llm_cache` and `llm_calls` (gateway cache and
  token/latency log, the spec's P1 `llm_calls` table brought forward), `chat_messages.meta` (what the counsellor
  used), `jobs.role_id` and `jobs.institution_id` (role filter, officer-posted openings),
  `skill_taxonomy.resources` (free learning resources for roadmaps). Trigram indexes on `users.full_name` and role titles.

## Content

* **D-16 Seeded jobs are labelled demo data.** All 50 seed jobs say "Sample listing for the Career Setu demo, not a
  live opening" and link to the employer's official careers page; fictional companies carry "(demo)". This keeps
  the "never invent openings" rule honest.
* **D-17 Demo passwords.** Not committed. `SEED_DEMO_PASSWORD` in `.env`, or the seeder generates one and prints it.

## Local database without Docker (added after verification)

* **D-18 Assembled PostgreSQL 16.2.** `scripts/local_pg.py` combines the `pgserver` wheel's PostgreSQL 16.2 server
  and pgvector 0.6.2 with EnterpriseDB 16.2's pg_trgm, pgcrypto and citext. Each half alone fails: EDB's server
  lacks the `pg_strtof` export pgserver's vector.dll imports, and pg_trgm from later 16.x minors imports symbols
  16.2 does not export. Verified: all four extensions load, the migration and seed run, HNSW index created.
* **D-19 LC_CTYPE must be Unicode-aware.** Collation stays `C` (stable sort), but the ctype must classify Assamese
  letters: with `LC_CTYPE=C`, pg_trgm builds no trigrams for Assamese text (similarity 0). Docker uses `C.UTF-8`;
  the Windows local cluster uses `--lc-ctype=en-US`. Managed Postgres must also use a UTF-8 ctype (Neon/Supabase do).
* **D-20 Text-layer check counts visible characters only, and needs >= 10 unmapped glyphs.** Hidden text had been
  diluting the cid ratio, so an injected copy scored higher than the clean one; a few unmapped bullet glyphs no
  longer mark a whole PDF as unreadable.

## Real LLM (added 2 Nov 2026)

* **D-21 Gemini models.** The key supplied is a Gemini (Google AI Studio) key. `gemini-2.5-pro` is closed to new
  keys and the 3.x pro models have no free-tier quota, so: `LLM_MODEL_FAST=gemini-2.5-flash` (extraction, rubric,
  job reasons; thinking off) and `LLM_MODEL_SMART=gemini-3.6-flash` (explanations, roadmap, counsellor, drafts; low
  thinking). Picked on the AS-2 counsellor prompt: both wrote correct Assamese (ৰ throughout, no র, no Bengali-only words).
* **D-22 Gemini thinking eats the output cap.** Thinking tokens count against `max_output_tokens`, which truncated
  JSON (many `invalid` outcomes in the first real run). Gemini calls now get >= 8192 output tokens.
* **D-23 Busy/over-quota handling.** On 503/429 the provider retries once, then tries the other tier's model; a
  per-day quota error marks that model as skipped until Gemini's retryDelay, so later requests fall back at once.
* **D-24 Free-tier limit.** The free tier allows 20 requests per day per model; one full student flow uses about
  8-12. Enough for a check, not for rehearsals plus a live demo: enable billing on the Google AI project (flash
  pricing is low) or use a paid key for 4 Nov.
* **D-25 Counsellor scope.** The counsellor now also receives any role the question names (`mentioned_roles`), may
  give general, well-known study advice, and still never states specific dates, vacancies, cut-offs or salaries.
