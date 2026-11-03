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

## Upgrade for the 4 Nov demo (3 Nov 2026)

* **D-26 Model chains per tier.** `LLM_MODEL_FAST` / `LLM_MODEL_SMART` accept ordered lists. Quota is per model, so a
  429 moves straight to the next model and skips the exhausted one until its retryDelay; OpenRouter is an optional
  last resort (only with `OPENROUTER_API_KEY`). The deterministic templates stay the final fallback.
* **D-27 Record and replay.** `LLM_DEMO_CACHE=record|replay|off`. Keys drop database ids (skill, role and job ids
  change on every re-seed) so a recording still matches after `reset_demo`; the counsellor also has a loose key
  (language + question) because its context carries chat history. Template fallbacks are never recorded.
* **D-28 Every AI text says where it came from.** API responses carry `source: live | cache | fallback`; the UI shows
  "Offline summary" on fallback text and never presents a template as model output.
* **D-29 Readiness is code.** Readiness = 0.50 role score + 0.25 roadmap progress + 0.15 profile completeness + 0.10
  application activity, weights versioned in `readiness_configs`; same number in both languages (docs/SCORING.md).
* **D-30 Market data extends the existing snapshot table.** `role_market_snapshots` (0001) gained source, notes,
  sample flag and config version instead of a duplicate table. Weights move at most +/-30% from the curated
  baseline, shrunk for small samples; one scoring-config version per family per refresh run.
* **D-31 Sample corpus, clearly labelled.** `db/seeds/market_corpus.json` is generated from each role's skill list
  with a fixed seed and marked `is_sample`; every place that shows a snapshot says "sample data". Exam roles (APSC,
  SSC, RRB, IBPS, TET, Oil India GT, tea estate) are not market-calibrated: their syllabus is set by the notifying body.
* **D-32 No scraping of sites that forbid it.** The importer refuses Naukri, LinkedIn, Indeed, Hirect, Glassdoor and
  Monster hosts in code, checks robots.txt, sends an honest user agent and waits one second between requests.
* **D-33 More roles, no invented numbers.** 22 roles (core engineering, QA, DevOps, security, marketing, content,
  bank clerk, SSC CGL, RRB NTPC, school teacher, BPO) and 315 skills with Assamese names and romanised aliases;
  translated (not transliterated) names are flagged REVIEW_AS. No salaries or vacancy counts anywhere.
* **D-34 Career recommendations are ranked in code.** fit = 0.70 weighted skill overlap (must-haves double) + 0.30
  profile-role similarity (e5 cosine stretched from the 0.70-0.90 band); the model writes only the one-line reasons.
* **D-35 Outreach writer as prompt v2.** `draft_v2.md` adds cold email, LinkedIn note (max 300 characters), referral
  request, follow-up and thank-you; `draft_v1.md` is unchanged. Drafting for a saved job moves it to "drafted".
* **D-36 Assessment snapshots.** Every new score also saves an assessment snapshot with the readiness at that moment,
  for the Progress page. Demo history (three earlier points) is inserted by `reset_demo` with `is_demo = true` and the
  UI labels it.
* **D-37 Skill levels and gap priority in code.** strong (confirmed, evidence >= 4), intermediate (evidence 3 or
  level >= 3), beginner (weak evidence or only mentioned), missing; priority high for a missing must-have, medium for
  a missing skill with weight >= 0.6 or a must-have at beginner level, low otherwise.
* **D-38 Job-match factors.** fit = 0.60 skills + 0.10 each for experience, education, role preference and location,
  each computed from the posting text and the profile; skill overlap stays dominant.
* **D-39 Roadmap pace.** A role's configured weeks assume about 10 hours a week; 5/15/20+ hours re-plan the count
  (4 to 12 weeks).
* **D-40 Production build for the demo.** On Windows the Vite dev server's first load of the icon library is slow, so
  the demo and the browser e2e use `npm run build` + `npm run preview` on 127.0.0.1:4173. Vite and the proxy bind
  127.0.0.1 because Node may resolve `localhost` to ::1 while uvicorn listens on IPv4.
* **D-41 One console per service.** A Ctrl+C in a shared Windows console reaches every process attached to it, which
  stopped PostgreSQL several times; `scripts/start_all.py` opens each service in its own window.
* **D-42 Design system.** Brahmaputra ink, Muga gold, tea green and gamosa red as CSS variables; Inter, Fraunces and
  Noto Sans/Serif Bengali self-hosted; recharts and framer-motion with `prefers-reduced-motion` respected. Gold text
  uses a darker muga-700 so it passes WCAG AA on light surfaces.
* **D-43 English stays English in an Assamese session.** Latin text in an Assamese session used to be treated as
  romanized Assamese and transliterated, so "I am a B.Tech student and I know Python" became Assamese-script
  nonsense, its skills were missed and its score dropped. Now Latin text is English when English function words make
  up at least 20% of it (two or more) and it has fewer than two romanized-Assamese markers; romanized Assamese
  ("moi data analyst hobo bisaru") and ambiguous Latin text in an Assamese session are still read as Assamese.
* **D-44 Resume library.** A student keeps up to 10 resumes (uploads or written profiles), each with a name; exactly
  one is active (partial unique index) and jobs, counsellor, roadmap and interview read that one. Any resume can be
  scored for any role (`POST /scores` with `resume_id`) and the library compares resumes scored for the same role.
  Uploading an identical file again re-activates the stored copy instead of parsing it and calling the LLM again.
  Deleting a resume deletes its skills and scores; roadmaps built from them keep their plan (`score_id` set to null).
* **D-45 Faster parsing and scoring, same results.** The skill scan tests only aliases present anywhere in the text
  (one pass) instead of every alias on every line; skill-name lookups no longer load embeddings; the engine compiles
  each alias matcher once and copies only the fields a simulated fix changes; the PDF parser decides hidden/visible
  once per character, skips table detection on pages without ruling lines or boxes, and splits columns in one pass.
  A before/after snapshot of 140 parser, scan and score outputs is identical.
* **D-46 FreeHire as a live job source, off by default.** freehire.me aggregates postings from public company career
  boards behind a public JSON API (canonical skills, city/country codes, seniority, employment type, a "posting
  reality" freshness signal). Its terms: without an API plan the API is for personal, non-commercial use; showing its
  postings in a product offered to others, paid or not, needs a plan (API plan USD 29/month on 3 Nov 2026). So
  `FREEHIRE_ENABLED` defaults to false and `FREEHIRE_API_KEY` carries the plan's token. Postings are imported into
  `jobs` (source `freehire`, `jobs.meta` for the source facts) so the recommender, fit ring, factors, job detail,
  scoring against a job, drafts and applications work unchanged. Searches: fresh postings only (`reality=fresh`, 45
  days), interns/juniors/unspecified seniority, role matched in the TITLE (`q_fields=title`: across the body "software
  developer" also found CRM and sales jobs), North-East cities first (sent WITHOUT `countries`, which silently drops
  `cities`), then India. The search role is only a hint: a posting gets it when its title fits. FreeHire's own skill
  tags are must-haves; text scanning adds only tools and languages when tags exist, never exam subjects or soft skills.
  Text is neutralised for injected instructions on import. Embeddings are computed in a background task (the e5 model
  takes 0.1-0.5 s a posting on a laptop CPU); role-matched postings rank with a neutral similarity until then. Job
  detail re-checks a posting at most every 12 h and marks it closed. Every listing keeps the company's apply link and
  a link back to FreeHire, and shows a warning when FreeHire flags it as re-posted, mass-posted or falsely fresh.
* **D-47 Fuzzy skill matching may fix spelling, never swap a word.** pg_trgm similarity alone mapped "data science" to
  General Science, "financial reporting" to Journalism, "integration testing" to Ethical Hacking and "vendor management"
  to Event Management (similarities 0.48-0.69, overlapping real typo fixes at 0.56-0.64), and the same function maps
  the skills the LLM extracts from resumes. A trigram candidate is now accepted only when every word of the term is a
  close spelling (ratio >= 0.8) of a word of the alias, or the two match with spaces removed.
* **D-48 Injection patterns allow qualifier words.** "Ignore all previous instructions" was not caught (one optional
  word was allowed between the verb and "instructions"). Up to four qualifiers are now allowed, and "forget" and
  "override" join "ignore" and "disregard"; ordinary sentences ("followed all instructions from the client") still pass.
