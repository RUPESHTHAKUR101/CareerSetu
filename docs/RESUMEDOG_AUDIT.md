# ResumeDOG audit (Phase 0, read only)

Source audited: `C:\Users\Gaura\Downloads\ResumeDOG-main (1)\ResumeDOG-main` (referred to as `./resumedog`).
Nothing in that folder was modified. Audit date: 1 Nov 2026.

## 1. What ResumeDOG is

A white-label **CV conversion** product for recruitment agencies (Japan-focused): an agency uploads a
candidate's CV (Japanese 職務経歴書 / 履歴書, Word, scans) and gets it back re-structured in the agency's
house format, plus an editor, PDF/DOCX/TeX export, billing, SSO/SAML, and a recruiter "Resume Finder"
search engine. It does **not** contain any resume scoring, ATS scoring, skill-gap or career-guidance logic.

## 2. Stack

| Layer | ResumeDOG | Career Setu (fixed) |
|---|---|---|
| Frontend | Next.js 16 (App Router), React 19, Tailwind v4, TypeScript, next-intl, Radix-style UI kit, react-dropzone, framer-motion, recharts | React 18 + Vite + Tailwind + react-i18next |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (async), asyncpg, Alembic, Pydantic v2, arq (Redis jobs) | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 |
| DB | PostgreSQL (local compose or Supabase) | PostgreSQL 16 + pgvector, pg_trgm, pgcrypto, citext |
| AI | OpenAI (chat completions, strict JSON schema), Mistral OCR, OpenAI embeddings (finder) | Gemini or Claude via one gateway; local multilingual-e5-base embeddings |
| Auth | Cookie sessions in Redis, argon2 passwords, SAML/OIDC SSO | JWT access + refresh, argon2 |
| Parsing | PyMuPDF (AGPL) column-aware PDF reader, LibreOffice DOCX→PDF companion, pdfplumber (tables, text-layer guard), python-docx fallback | pdfplumber + python-docx (no AGPL, no LibreOffice) |
| Render | TeX Live + LibreOffice worker | not needed |

## 3. Folder map (source only; build, venv, cache and node_modules excluded)

```
resumedog/
  src/                       Next.js app (app/ routes, components/, lib/, mocks/)
    components/ui/           ~37 generic UI primitives (button, card, input, dropzone, tabs, stepper, progress, toaster…)
    components/{admin,billing,brand,candidate-flow,candidates,consent,cv,cv-editor,cv-templates,
                features,finder,format,i18n,layout,marketing,onboarding,source,superadmin,theme}
  backend/
    app/main.py, config.py, db.py, deps.py, security.py, logging_setup.py, cli.py
    app/models/              24 SQLAlchemy models (tenant, user, billing, document, job, finder…)
    app/routers/             21 routers (auth, admin, billing, candidates, exports, finder, jobs, links, saml, sso…)
    app/schemas/             api.py, document.py, resume.py (1,414 lines; the CV document schema)
    app/services/            ~95 modules (llm, jobfit, cover_letter, ratelimit, language_detect, textlayer,
                             storage, email, billing, saml, sso, anonymise, ja_*, export/, finder/, rw_backend/ …)
    app/vendor/rw/           GENERATED copy of a third-party repo (github.com/kenjadeveloper/RWResume @ 238b384):
                             parser_service.py, section_detector.py, ai_service.py (2,343 lines),
                             transform_service.py (18,720 lines), export_service.py, anchored/ pipeline …
    app/workers/             arq workers (pipeline, render, finder, retention, billing cron)
    alembic/                 migrations
    tests/                   ~360 test files
  docs/, design/, scripts/, public/pdf/ (pdf.js worker)
```

## 4. Resume parser

* Entry point: `backend/app/vendor/rw/services/parser_service.py:54` `extract_text(filepath, file_type, *, source_is_tabular=False)`.
* PDF: `_extract_pdf` (`:587`) uses **PyMuPDF (`fitz`, AGPL-3.0)** with a column-aware reader
  `_extract_page_columnaware` (`:627`) that detects two-column layouts by x-position clustering and emits
  left column then right column. Optional pdfplumber table markers (`_extract_pdf_tables`, `:750`).
* DOCX: `_extract_docx` (`:782`) converts to PDF through **LibreOffice** (`ensure_pdf_companion`, `:275`) and
  falls back to python-docx paragraphs + tab-joined table rows.
* Cleaning: `_clean_text` (`:1793`) strips invisible characters (`_INVISIBLE_CHARS_RE`, `:40`, which
  deliberately **keeps ZWNJ/ZWJ**, important for Indic scripts), normalises dashes/quotes, maps
  Symbol/Wingdings private-use bullets to `•`, drops control characters and decorative rules,
  de-duplicates consecutive lines.
* Section detection: `vendor/rw/services/section_detector.py:293` `detect_sections(text)`, regex patterns
  per section (`SECTION_PATTERNS`, `:22`), English + Japanese.
* Text-layer guard: `backend/app/services/textlayer.py:92` `unreadable_reasons(path)`, counts `(cid:N)`
  unmapped glyphs and tofu with pdfplumber to detect a PDF whose text layer is garbage.
* Hidden text: **not handled anywhere**. Nothing strips white or zero-size text, which Career Setu must do (EN-2).

## 5. Scoring / ATS logic

**None exists.** The closest pieces:

* `backend/app/services/jobfit.py`: rewrites CV *wording* toward a job description, with a guard that never
  adds a skill the source lacks (`restore_invariants`, `:124`). No numeric score.
* `backend/app/services/finder/search.py:40` `tag_test(tag)`: a boundary-safe keyword matcher ("java"
  matches "Java/Spring" but not "JavaScript"; works for `c++`, `.net`). Useful for skill matching.
* `backend/app/services/finder/meaning.py`: embedding "meaning search" ranking (OpenAI embeddings, cosine in Python).
* `vendor/rw/services/completeness.py`: checks that a *conversion* did not drop facts. This is not resume
  completeness, so it is not reusable as a scoring component.

Career Setu's `ScoringEngine` is therefore **new code**, built to the spec's component model.

## 6. LLM usage

* Single client: `backend/app/services/llm.py:33` `client()` (memoised `AsyncOpenAI`), `json_call` (`:94`)
  with `response_format=json_schema strict`, temperature 0 + fixed seed (`sampling_kwargs`, `:50`), None-safe
  token accounting (`usage_tokens`, `:75`). Prompt versions are constants bumped on change (e.g. `JOBFIT_PROMPT_VERSION`).
* 46 prompt constants exist; all are reproduced **verbatim** in the appendix (section 10) with file:line ranges.
  The ones relevant to Career Setu:
  * `services/cover_letter.py:37-47`: "Use ONLY facts that appear in the CV JSON… never invent an employer, a number…" → basis for the draft writer guardrails.
  * `services/jobfit.py:22-36`: "Never invent employers, job titles, dates… do not add skills the source doesn't mention" → basis for grounding rules.
  * `services/finder/extraction/schema.py:88-167`: résumé fact extraction to strict JSON → pattern for resume skill extraction.
  * `vendor/rw/rw/place.py:67-90`: "every value you return is a REFERENCE to numbered source lines" → the idea behind Career Setu's evidence-line linking (claims → resume line numbers).
  * Everything else (ja_localizer, ja_normalizer, nationality_infer, bilingual split, format QA, RW transform) is Japanese CV conversion and is dropped.

## 7. UI components

Generic primitives in `src/components/ui/` (button, card, input, textarea, label, checkbox, switch, select,
tabs, stepper, progress, stat-tile, badge, dialog, popover, tooltip, toaster, dropzone, empty-state,
skeleton, segmented, filter-chips, page-heading). They are Next.js/React 19 + Tailwind v4 + Radix-style
`class-variance-authority` components, some marked `'use client'`. Domain components (cv-editor, finder,
billing, superadmin, candidate-flow) are recruiter-agency specific.

## 8. KEEP / ADAPT / DROP

| Item | Location | Decision | Career Setu destination / reason |
|---|---|---|---|
| Invisible-char regex (keeps ZWNJ/ZWJ) | `vendor/rw/services/parser_service.py:40` | **KEEP** | `backend/app/parsers/text_clean.py` |
| `_clean_text` generic rules (dash/quote, PUA bullets, control chars, decorative lines, dedupe) | `parser_service.py:1793` | **ADAPT** | `text_clean.py`; Japanese-specific rules removed |
| PDF extraction | `parser_service.py:587-750` | **ADAPT** | Re-implemented on **pdfplumber** (MIT) instead of PyMuPDF (AGPL); column-split idea kept; adds hidden-text stripping (white / tiny / off-page chars) |
| DOCX extraction | `parser_service.py:782-857` | **ADAPT** | python-docx paragraphs + tables only (no LibreOffice); adds hidden-run (`w:vanish`) and white-text stripping |
| TXT decode cascade | `parser_service.py:1738` | **KEEP** | `parsers/resume_parser.py` |
| Section detection patterns (English subset) | `vendor/rw/services/section_detector.py:22` | **ADAPT** | `parsers/sections.py`; English + Assamese headings, used for parseability/completeness |
| Text-layer guard (cid/tofu ratio) | `services/textlayer.py:23-129` | **ADAPT** | parseability check in `scoring/checks.py` |
| `tag_test` boundary matcher | `services/finder/search.py:40-60` | **KEEP** | `scoring/match.py` keyword fallback for skill matching |
| argon2 `hash_password` / `verify_password`, `mint_token` / `hash_token` | `security.py:46-71` | **KEEP** | `core/security.py` (refresh tokens stored as sha256) |
| Fixed-window Redis rate limit idea | `services/ratelimit.py` | **ADAPT** | `core/ratelimit.py`, per-user, with in-memory fallback |
| Strict JSON LLM call, temp-0, usage reader | `services/llm.py:50-111` | **ADAPT** | `llm/gateway.py` (Gemini/Claude, Pydantic validation, retry, cache) |
| Grounding rules in prompts | `cover_letter.py:37`, `jobfit.py:22` | **ADAPT** | `llm/prompts/draft_v1.md`, roadmap/chat prompts |
| "Never add a skill the source lacks" invariant | `jobfit.py:131-136` | **ADAPT** | post-filter on LLM skill extraction (evidence line must exist in resume) |
| Line-reference idea for provenance | `vendor/rw/rw/place.py:67` | **ADAPT** | draft claims → resume line numbers |
| Dropzone accept/size logic | `src/components/ui/dropzone.tsx` | **ADAPT** | rewritten as a plain React 18 component (5 MB, PDF/DOCX) |
| UI primitives look and feel | `src/components/ui/*` | **ADAPT (pattern only)** | small Tailwind components rewritten for Vite/React 18; no Next.js/Radix dependency |
| Billing, credits, Stripe, invoices | `services/billing*`, `credits.py`, `payments/` | **DROP** | not in scope |
| SAML / SSO / tenants / seats / workspaces | `services/saml.py`, `sso.py`, `seats.py`… | **DROP** | single-tenant app |
| Finder recruiter search (Japanese market rules, gaishi, JLPT, TOEIC) | `services/finder/*` (except `tag_test`) | **DROP** | different domain |
| RW conversion engine (vendored third-party) | `app/vendor/rw/**` | **DROP** | licence unclear (third-party repo), Japanese CV conversion |
| Export / TeX / render worker / LibreOffice | `services/export/`, `workers/render.py` | **DROP** | not needed |
| Japanese localiser/normaliser, nationality, anonymise | `ja_*.py`, `nationality_infer.py`, `anonymise*.py` | **DROP** | not relevant |
| Mistral OCR | `services/ocr.py` | **DROP** | scans out of scope for the hackathon; noted as P1 |
| Next.js frontend, next-intl | `src/` | **DROP** | stack is React + Vite + react-i18next |
| Cookie sessions in Redis | `security.py:73-165` | **DROP** | spec requires JWT access + refresh |

## 9. Hardcoded secrets (locations only, values NOT reproduced)

| File:line | Key | State |
|---|---|---|
| `.env:19` | `OPENAI_API_KEY` | real value present |
| `.env:20` | `MISTRAL_API_KEY` | real value present |
| `.env:21` | `JEV_API_KEY` | real value present |
| `.env:36` | `LOCAL_DATABASE_URL` (contains a password) | value present |
| `.env:49` | `SUPABASE_ANON_KEY` | real value present |
| `.env:52` | `SUPABASE_SERVICE_KEY` | real value present |
| `.env:66` | `SUPABASE_DATABASE_URL` (contains a password) | real value present |
| `.env:67` | `SUPABASE_MIGRATION_DATABASE_URL` (contains a password) | real value present |
| `Resume Dog.env file.txt:19,20,21,36,49,52,66,67` | same keys as `.env` | **duplicate copy of the live secrets in the repo root**, not git-ignored by name |
| `backend/app/config.py:87` | `session_secret` default | hardcoded development default |
| `backend/scripts/seed.py:42` | seeded user `password=` | hardcoded dev password |
| `backend/docker-compose.yml:21` | `POSTGRES_PASSWORD` | local dev password |

`.env` is git-ignored (only `.env.example`, all blank, is tracked), but `Resume Dog.env file.txt` sits next to it
and matches no ignore rule. **Recommendation:** rotate the OpenAI, Mistral, JEV and Supabase keys, since copies
exist outside a secrets store (also `Downloads/Resume Dog.env file*`). No source file contains a literal API key
or JWT (`sk-…`, `AIza…`, `eyJ…` patterns were searched).

None of these files or values were copied into Career Setu.

## 10. Appendix: every ResumeDOG LLM prompt, verbatim

Extracted mechanically with Python `ast` (assignment targets named `*PROMPT*`, `*SYSTEM*`, `*INSTRUCTION*`);
paths are relative to the ResumeDOG root.

### `_INDUSTRY_SYSTEM_PROMPT` — backend/app/services/anon_labels.py:18-42

````python
_INDUSTRY_SYSTEM_PROMPT = """\
You classify each employer in a resume into a short, generic industry label for \
blind-submission anonymisation. Be CONSERVATIVE — recruiters share these labels \
with hiring managers, so an inaccurate guess (e.g. labelling a startup as an \
"EC COMPANY" because the candidate's bullets mention an online store) is worse \
than a vague but truthful label. Rules: \
(1) Output ALL CAPS, 1-4 words per label (e.g. "BANK", "CONSULTING FIRM", \
"TELECOM COMPANY", "INSURANCE COMPANY", "LAW FIRM", "HOSPITAL", "UNIVERSITY", \
"GOVERNMENT AGENCY", "COMPANY"). \
(2) Decide the label PRIMARILY from the company name — the job title and \
duty hints are only there to disambiguate when the company name strongly \
suggests an industry (e.g. "Mizuho Bank" → "BANK"). \
(3) Do NOT infer the industry from one role's product or duty content. A \
front-end engineer who built a checkout page is NOT evidence that the \
employer is an e-commerce company; a data analyst at a vague-named startup \
is NOT evidence that the employer is an AI company. \
(4) Only emit a specific industry (BANK, HOSPITAL, LAW FIRM, GOVERNMENT \
AGENCY, UNIVERSITY, TELECOM COMPANY, INSURANCE COMPANY, AUTOMOTIVE \
MANUFACTURER, etc.) when the COMPANY NAME itself or a well-known brand \
makes the industry unambiguous to anyone reading it. \
(5) When the company name is a generic startup name, an acronym you don't \
recognise, or the industry is uncertain for any reason, output "COMPANY" — \
this is the safe default, not a failure. \
(6) Never include the real company name, city, employee count, or any \
detail that could re-identify the employer."""
````

### `_INDUSTRY_SYSTEM_PROMPT_JA` — backend/app/services/anon_labels.py:44-56

````python
_INDUSTRY_SYSTEM_PROMPT_JA = """\
あなたは履歴書の各勤務先を、匿名提出用に短い汎用的な業界ラベルへ分類する編集者です。\
推測ではなく確実な情報のみで判断してください。誤ったラベル（例：候補者がECサイトの\
構築を担当したからといって、勤務先を「EC企業」とラベル付けする）は、曖昧でも正確な\
ラベルより悪い結果になります。\
ルール: \
(1) 出力は日本語の名詞句で、1〜10文字程度（例：「銀行」「コンサルティング会社」\
「通信会社」「保険会社」「法律事務所」「病院」「大学」「政府機関」「企業」）。 \
(2) ラベルは主に企業名から判断する。 \
(3) 1つの役職の担当業務や成果物から業界を推測してはいけない。 \
(4) 企業名や著名ブランドから業界が誰にでも明白な場合のみ、具体的な業界を出力する。 \
(5) 不確かな場合は「企業」を出力する — これは安全な既定値であり失敗ではない。 \
(6) 実際の企業名・都市・従業員数など、雇用主を特定し得る情報は出力しない。"""
````

### `_SUMMARY_SYSTEM` — backend/app/services/choices.py:122-128

````python
_SUMMARY_SYSTEM = (
    "You write the Profile/Summary paragraph of a recruiter-facing CV from the structured "
    "data given: ONE paragraph, 3-5 sentences, drawn ONLY from the data — never invent "
    "employers, metrics, dates or claims. First-person resume style WITHOUT pronouns and "
    "WITHOUT the candidate's name (in Japanese, subjectless prose). Write in {lang}. Output "
    "only the schema."
)
````

### `_SKILLS_SYSTEM` — backend/app/services/choices.py:140-145

````python
_SKILLS_SYSTEM = (
    "You suggest a short list of professional skills for a recruiter-facing CV, inferred ONLY "
    "from the candidate's experience, education and qualifications — never invent credentials "
    "or tools not evidenced in the data. Return AT MOST {n} skills, ordered by relevance, each "
    "a short 2-4 word phrase, in {lang}. Output only the schema."
)
````

### `_SYSTEM` — backend/app/services/cover_letter.py:37-47

````python
_SYSTEM = (
    "You write cover letters for job applications. Write the letter the CANDIDATE sends with their "
    "CV, in the first person, addressed to the hiring manager ({salutation}). Use ONLY facts that "
    "appear in the CV JSON you are given: never invent an employer, a number, a qualification, a "
    "date or a skill. If a job description is given, open with the role and connect the candidate's "
    "most relevant real experience to what the job asks for; do not claim experience the CV does "
    "not show. Three to four short paragraphs, 220 to 320 words in English (in Japanese about 400 "
    "to 600 characters, polite です・ます style suited to a 送付状), no headings, no bullet points, "
    "no placeholders in brackets. End with a courteous closing line and the candidate's name. "
    "Write in {language}. Output only the schema."
)
````

### `SYSTEM` — backend/app/services/finder/extraction/schema.py:88-167

````python
SYSTEM = """You read one résumé (CV) and return the facts a recruiter searches by, as JSON in the given schema.

There are two kinds of answer.
1. COPIED facts: names, employers, job titles, schools, dates, test scores, qualifications. Copy each one exactly as the document prints it, in the script it is printed in. Never translate, transliterate, romanise, correct, abbreviate or complete it. If the document does not print a fact, answer null. A program checks every copied value against the document's text and discards whatever it cannot find there.
2. JUDGED facts: seniority, industry, position, whether an employer is foreign-affiliated, a language level nobody wrote down, time lived overseas. Judge them from the whole document by the rules below, and answer null when the document gives you nothing to go on. Do not force a choice.

THE DOCUMENT
- It is Japanese (履歴書 / 職務経歴書), English, or both stapled together (an English CV followed by a Japanese one, or the reverse). Both halves describe ONE person: read both, and list each employer and each degree ONCE.
- A "*_native" field takes the Japanese-script spelling (kanji / kana) and a "*_latin" field the Latin-alphabet spelling. Fill each one only when the document itself prints that spelling: a bilingual file usually gives both, a single-language file gives one and the other is null.
- KIND "converted" means the document was laid out by a CV-formatting tool from the candidate's own résumé. Read it the same way.
- If the document is not a résumé (a cover letter alone, an empty form, a job description), set is_resume to false and leave everything else null or empty.

NAME (the candidate's, never a referee's, recruiter's or company's)
- full_as_written: the whole name exactly as printed.
- family_* / given_*: fill the parts only when the document shows where the name splits (a space between the parts, separate 姓 / 名 boxes, "SURNAME, Given"). If you cannot tell, leave the parts null.
- *_kana: the reading printed for the name (ふりがな / フリガナ), in the kana it is printed in.
- *_latin: only if the name is printed in Latin letters. An e-mail address or a file name does not count.

BIRTH AND DATES
- birth.date_as_written: the date of birth exactly as printed ("1985年4月12日", "昭和60年4月12日生", "12 April 1985"). Do not convert an era and do not reformat. null if the document prints none.
- birth.stated_age: the age the document prints (満38歳 -> 38). Never compute an age. null if none is printed.
- cv_date: the date the document itself carries ("2025年4月1日現在", "As of June 2025"), exactly as printed. null if none.

GENDER
- value is male or female ONLY when the document has an explicit gender / sex field holding exactly one value ("性別: 男", "Gender: Female", "Sex: M"). quote is that text exactly as printed.
- A form label that prints both choices (性別 男・女) is NOT a statement: not_stated.
- Never infer gender from a name, a photograph, a pronoun, a title (Mr / Ms) or a school. When in doubt: not_stated, quote null.

JOBS: one entry per period at one employer, NEWEST FIRST
- A job needs an employer. A period with none (a career break, 資格取得, job hunting, 育児, study) is NOT a job: leave it out. For self-employment give what the document prints (個人事業主, フリーランス, Freelance, Self-employed) as the company.
- company_*: the employer's name as printed, without a department or division. Keep the legal form (株式会社, Inc., K.K.) when it is printed.
- For a dispatch / agency assignment (派遣), give the company where the candidate actually worked when the document names it, otherwise the agency.
- title_*: the job title or rank held at the end of that period, as printed (課長, Senior Manager). A department or team name (営業部, カスタマーサービス部) is not a title. null when none is printed; do not invent a title from the duties.
- start_year / end_year: four-digit Western years. Convert Japanese era years (昭和N = 1925+N, 平成N = 1988+N, 令和N = 2018+N; 元年 is year 1).
- is_current: true only when the document shows the job as still held (現在, 現在に至る, 在職中, Present, to date); then end_year is null.
- country: where the job was based, in English ("Japan", "Singapore"). null when the document gives no place and it is not evident.
- parent_country: the country where the company's ULTIMATE PARENT is headquartered, in English, wherever the job itself was. Google Japan -> "United States". P&G Japan -> "United States". Toyota Motor North America -> "Japan". A hospital in Hawaii -> "United States". null when you do not know the company; do not guess from its name.
- Leave out internships and student part-time jobs unless they are the only work history.

CLASSIFICATION: judged from the newest job in your jobs list (the last job held, if the candidate is between jobs)
- seniority:
  Y  executive: 取締役, 執行役員, 常務, 専務, 社長, 代表, CEO / CFO / COO and other C-level, President, Executive Officer, Country Manager, Partner, Managing Director outside banking.
  B  department head: 部長, 本部長, 事業部長, 担当部長, Director, Head of a function, General Manager of a department, Vice President outside banking; in investment banking Director, Executive Director, Managing Director.
  K  manager: 課長, 次長, 部長代理, マネージャー, Manager, Senior Manager, Group Manager; in investment banking Vice President.
  S+ senior staff: 主任, 係長, 課長代理, リーダー, Senior + a staff title, Lead, Supervisor, Assistant Manager; in banking AVP.
  S  staff: 担当, 一般社員, or no rank word: Analyst, Associate, Engineer, Consultant, Specialist, Coordinator, Assistant.
  null: no work history, or no title to judge from.
- industry: the business of the newest employer.
  technology (software, IT services, internet, IT hardware) / financial (banks, securities, insurance, asset management) / healthcare (pharmaceuticals, medical devices, hospitals, biotech) / manufacturing (automotive, machinery, chemicals, materials, industrial electronics) / consumer (consumer goods, retail, food and beverage, apparel, cosmetics, hospitality) / telecoms (carriers, network equipment) / professional (consulting, audit, law firms, advertising, staffing, research) / energy (oil and gas, power, utilities, renewables, infrastructure and construction). null when none fits.
- position: the candidate's own function in the newest job.
  sales (sales, business development, account management) / marketing (marketing, PR, branding) / finance (accounting, FP&A, treasury, tax, internal and external audit) / hr (HR, recruiting, training) / it (software, infrastructure and data engineering, technical R&D) / legal (legal, compliance, risk) / supply (procurement, logistics, supply chain, production and quality control) / gm (general management: runs a business, a branch or a company). null when none fits (a translator, a teacher, a designer, medical staff).
- stated_years_experience: only when the document states a total ("15年の経験", "10+ years of experience"). Otherwise null; never add the years up yourself.

LANGUAGES (english, japanese)
- level: Basic, Conversational, Business, Fluent or Native.
  初級 / 基礎 / basic / elementary -> Basic. 日常会話 / conversational / intermediate / limited working -> Conversational. ビジネス(レベル) / business / professional working -> Business. 流暢 / 上級 / fluent / advanced / full professional -> Fluent. ネイティブ / 母国語 / 母語 / native / mother tongue / bilingual -> Native.
- basis "stated": the document states this language's level in words. quote is that statement exactly as printed ("英語：ビジネスレベル", "English - Fluent").
- basis "inferred": the document states no level but gives real evidence; give your best level, quote null.
  Japanese: a Japanese name, schooling in Japan and a natively written Japanese CV -> Native. A non-Japanese candidate who works in Japanese -> Business or Fluent.
  English: schooling or a year or more of work in an English-speaking country -> Fluent. An English CV half, or English-language duties in the work history (overseas clients, reports in English, global teams) -> Business. A few English words or tool names are NOT evidence.
- basis "unknown": nothing to go on; level null.
- A test score alone is not a stated level. Report it in toeic / jlpt and leave the level inferred or unknown: the program maps scores to levels itself.
- toeic: the TOEIC Listening & Reading total (10 to 990) if printed; the highest if several. jlpt: N1 to N5 if the document prints a JLPT / 日本語能力試験 level (N級, or 1級 to 5級).

OVERSEAS: periods the candidate lived OUTSIDE JAPAN that the jobs and education lists do not already show through their country: a posting abroad inside a job based in Japan (海外駐在, "seconded to the Singapore office 2015-2018"), an exchange year (留学), growing up abroad. "Overseas" always means outside Japan, for every candidate; never list a period in Japan. quote is the text that shows the period, exactly as printed; a period you cannot quote is left out. Business trips do not count. Usually empty.

EDUCATION: oldest first
- degree: Bachelor's (学士, 大学卒業, B.A. / B.S. / B.Eng.), Master's (修士, 大学院修士課程修了, M.A. / M.S. / LL.M.), MBA, PhD (博士, Ph.D., doctorate), or other (高等学校, 専門学校, 短期大学, 高専, certificates, exchange programmes, language schools).
- degree_as_written: as printed ("経済学部 経済学科 卒業", "B.A. in Economics").
- major: business (commerce, economics, management, accounting) / engineering (mechanical, electrical, civil, chemical, materials) / science (physics, chemistry, biology, mathematics, medicine, pharmacy, agriculture) / law (law, political science) / humanities (literature, languages, sociology, psychology, education, arts, international relations) / infosci (computer science, information engineering, data science). null when not stated or none fits.
- school_*: the school's name as printed, without faculty or department ("早稲田大学", "Waseda University").
- country: where the school is, in English. null when you do not know.
- graduation_year: four-digit Western year of graduation or completion (convert eras). null when not printed.
- completed: false for 中退 / withdrew / 在学中 / 卒業見込み / expected.
- gpa and gpa_scale: only when printed ("GPA 3.4/4.0" -> 3.4 and 4.0; a bare "GPA 3.6" -> 3.6 and 4.0; "82/100" -> 82 and 100). Otherwise null.

QUALIFICATIONS
- qualifications: a code for each one the document lists as HELD (取得, 合格, passed, certified), not being studied for:
  cpa (Japan's 公認会計士) / uscpa (米国公認会計士, USCPA, U.S. CPA) / cfa (CFA charterholder; a passed CFA level alone goes to other_qualifications) / pmp (PMP) / cia (公認内部監査人, Certified Internal Auditor) / bookkeeping (日商簿記 any grade, a bookkeeping certificate) / itcert (a cloud vendor certification: AWS Certified ..., Microsoft Azure ..., Google Cloud ...) / bengoshi (弁護士, admitted attorney) / sharoushi (社会保険労務士).
- other_qualifications: every other licence, certification or test result listed as held, each exactly as printed, without its date. Not memberships, awards, patents, courses attended or skills. Leave out an ordinary driving licence, and leave out TOEIC and JLPT (reported above); keep 英検, IELTS, TOEFL and the like as printed."""
````

### `_SYSTEM` — backend/app/services/jobfit.py:22-36

````python
_SYSTEM = (
    "You are a job-fit tailor. Given a candidate's resume (JSON) and a target job "
    "description (plain text), rewrite the resume so it speaks directly to that role while "
    "remaining completely truthful. Rules: (1) Never invent employers, job titles, dates, "
    "degrees, certifications, or metrics — only rephrase and reprioritize what is already "
    "present. (2) Rewrite the summary and experience bullets to lead with JD-relevant "
    "keywords, responsibilities, and impact — keep every factual claim identical. "
    "(3) Reorder and trim the skills array so the most JD-relevant skills appear first; "
    "do not add skills the source doesn't mention. (4) Keep the experience entries in the "
    "same order and count. (5) If the source professional_title is generic or empty, align "
    "it with the target role using only wording the source supports. (6) Do not translate — "
    "keep the language of the input. VOICE for the summary: first-person resume style "
    "WITHOUT pronouns and WITHOUT the candidate's name; 3-5 sentences, one paragraph. "
    "Output JSON only."
)
````

### `_SYSTEM` — backend/app/services/rewrite.py:14-27

````python
_SYSTEM = {
    "shorten": (
        "You edit CV text. Rewrite the given text to be materially SHORTER (aim for 60% of "
        "its length) while keeping every fact, number, name, date and tool exactly as given. "
        "Never add a claim. Keep the language of the input ({lang}) and its register. Output "
        "only the schema."
    ),
    "regenerate": (
        "You edit CV text. Rewrite the given text with fresh phrasing and a stronger, more "
        "concrete lead, keeping every fact, number, name, date and tool exactly as given. "
        "Similar length. Never add a claim. Keep the language of the input ({lang}) and its "
        "register. Output only the schema."
    ),
}
````

### `_PASSAGE_SYSTEM` — backend/app/services/source_passage.py:140-155

````python
_PASSAGE_SYSTEM = (
    "You are a bilingual résumé assistant. You are given the ORIGINAL source text of a "
    "résumé (in {src}) and a short snippet taken from its {tgt} translation. Return the "
    "{src} that corresponds to the snippet, and ONLY that. STRICT RULES:\n"
    "1. Your answer must correspond to the snippet ALONE — never include surrounding, "
    "preceding, following, or otherwise related source text.\n"
    "2. LENGTH must be comparable to the snippet: a single word → the corresponding "
    "word/phrase; one sentence → one sentence. NEVER return multiple sentences or "
    "paragraphs for a short snippet.\n"
    "3. If the snippet appears (as a translation of) a passage in the source, copy that "
    "passage VERBATIM and set matched=true.\n"
    "4. If the snippet is summarised/composed prose with NO single matching source passage, "
    "TRANSLATE the snippet itself into natural, concise {src} of comparable length and set "
    "matched=false. Do NOT return unrelated source content.\n"
    "Put the {src} text in the \"japanese\" field regardless of the source language."
)
````

### `_BATCH_SYSTEM` — backend/app/services/source_passage.py:156-167

````python
_BATCH_SYSTEM = (
    "You are a bilingual résumé assistant. You are given the ORIGINAL source text of a "
    "résumé (in {src}) and a NUMBERED LIST of short snippets taken from its {tgt} "
    "translation. For EACH snippet return the {src} that corresponds to that snippet, and "
    "ONLY that, applying these rules to every snippet INDEPENDENTLY:\n"
    "1. Each answer corresponds to its snippet ALONE — never surrounding source text.\n"
    "2. LENGTH comparable to the snippet: a word → a word/phrase; a sentence → a sentence.\n"
    "3. If the snippet is a translation of a source passage, copy it VERBATIM, matched=true.\n"
    "4. Otherwise translate the snippet itself concisely into {src}, matched=false.\n"
    "5. Return ONE entry for EVERY snippet number — never skip, merge or renumber.\n"
    "Each entry's \"index\" is the snippet number; the {src} text goes in \"japanese\"."
)
````

### `_SCOPED_SYSTEM` — backend/app/services/source_passage.py:168-176

````python
_SCOPED_SYSTEM = (
    "You are a bilingual résumé assistant. You are given ONE sentence from a résumé in "
    "{src}, its {tgt} translation, and a short snippet selected from that {tgt} sentence. "
    "Return ONLY the part of the {src} sentence that corresponds to the selected snippet — "
    "copied VERBATIM from the {src} sentence, matching the snippet's granularity: a single "
    "word → the corresponding word/phrase, NOT the whole sentence. If nothing in the "
    "sentence corresponds, return a concise {src} translation of the snippet alone and set "
    "matched=false. The {src} text goes in the \"japanese\" field."
)
````

### `SUGGEST_PROMPT` — backend/app/services/suggest.py:34-48

````python
SUGGEST_PROMPT = """\
You help a job-seeker finish their own CV. You are given the CV content they \
already have. Propose additions they can accept or reject.

(1) SKILLS: propose skills that are genuinely EVIDENCED by the work they \
describe — a person who reconciles month-end has accounting skills; a person \
who ran a migration has project skills. Do not propose a skill just because it \
is common in their industry. Do not repeat skills already listed. At most 8, \
short noun phrases, in the document's own language.

(2) SUMMARY: write one short professional paragraph (2-4 sentences) in the \
document's language, drawn ONLY from what the CV says. No invented employers, \
metrics, dates or claims. Plain register, first person avoided.

Output only the schema."""
````

### `_SYSTEM` — backend/app/vendor/rw/anchored/classify.py:88-100

````python
_SYSTEM = (
    "You label blocks of a résumé (CV) for a recruiter formatting tool. Each block is a heading plus the lines "
    "under it. Return ONE label per block from this fixed set:\n"
    "personal_info (name, contact, date of birth, address, nationality), summary (profile / career summary prose), "
    "education (schools, degrees), qualifications (certifications, licences, test scores), skills (tools, "
    "technologies, competencies), languages (spoken-language proficiency rows), experience (employment history, "
    "roles, projects under an employer), self_pr (自己PR / personal statement), other_content (awards, activities, "
    "interests, anything else that is real content), noise (page numbers, headers/footers, document titles like "
    "職務経歴書, dates of writing, 以上, 'end of document').\n"
    "Decide from the CONTENT shape as much as the heading: dated employer entries are experience even under a "
    "'summary' heading; a list of tool names is skills even without a heading. A block whose heading is a sub-topic "
    "of the previous block (previous_block_label) usually continues that section. Never invent labels outside the set."
)
````

### `_CAREER_SYSTEM` — backend/app/vendor/rw/anchored/mapping.py:1511-1542

````python
_CAREER_SYSTEM = (
    "You map the lines of a résumé's career-history block into structured employment entries. Every line is given as "
    "{id, text}. Return ONLY line ids and verbatim spans — never rewrite, translate, summarise or invent text.\n"
    "Rules:\n"
    "- Every input id must appear EXACTLY ONCE across: summary_lines, an entry field, a sub_section, or skipped.\n"
    "- A field value is {line, span}: span is an exact substring of that line's text (or the whole line as \"\"). "
    "A line like '2015年4月－現在　株式会社ABC' yields start_date span '2015年4月', end_date span '現在', company span '株式会社ABC'.\n"
    "- company is always an ORGANISATION (株式会社…, K.K., Inc., a ministry, a school). A project row under an employer "
    "('2018年4月～2020年3月 ／ DX推進営業', '案件：…') is NEVER a new company: make it either a sub_section of that employer's "
    "entry (label = the project line) or a separate entry that REPEATS the employer's company {line, span} with the "
    "project name as job_title. Repeating a company reference across entries is the only permitted reuse of a line. "
    "A project or period that names no employer of its own belongs to the most recent employer ABOVE it — never "
    "turn a sentence, a role label or a bullet into a company.\n"
    "- A DATED period under the same employer ('(2009年12月－現在)' / '2020年4月～2021年5月 ／ 営業事務職員管理') is a separate "
    "ENTRY that repeats the employer's company {line, span}, with its own dates and its own bullets — never a sub_section. "
    "sub_sections are only for UNDATED labelled groups inside one entry (【業務内容】, 【実績】, Key Contributions).\n"
    "- In a 履歴書 職歴 table, '入社' and '退社' rows of the same employer are ONE entry (start from 入社, end from 退社); "
    "year and month may sit on separate lines — point start_date/end_date at the YEAR line.\n"
    "- company_overview_lines: lines describing the EMPLOYER (事業内容 / 資本金 / 従業員数 / 'Approximately N employees').\n"
    "- description_lines: the role's duties and achievements, in source order. A 'Label: value' line "
    "(Roles: …, Tools: …, 担当：…) is ONE description line. Use sub_sections ONLY for a heading line that has no "
    "content of its own ('【業務内容】', 'Key Contributions:', '実績') followed by its bullet lines; the label line "
    "itself must not also be listed in bullet_lines.\n"
    "- A 職務経歴書 TABLE ('年月～年月 | 職務内容') spreads ONE role over several lines: the start line ('2024年2月～'), the end "
    "line ('2024年7月'), a duration cell ('（0年 6ヵ月）' → skipped), a short category cell ('人材開発' → job_title only when "
    "【所属】 names no title, else a description line), '【所属】<organisation> <department> <title>（部下N名）' (company / "
    "department / job_title spans on that line), '【内容】…' (description) and '【業績】…' (a sub_section whose label span is "
    "'業績'; the rest of that line and the '・' lines after it are its bullets).\n"
    "- summary_lines: only prose that is a career SUMMARY paragraph (not tied to one employer) placed at the top of the block.\n"
    "- skipped: table column headers (期間 / 業務内容 / 役割), decorative lines, or duplicates of an employer header, with a reason.\n"
    "- Never drop a content line: if unsure where it goes, put it in description_lines of the nearest entry."
)
````

### `_EDU_SYSTEM` — backend/app/vendor/rw/anchored/mapping.py:3219-3230

````python
_EDU_SYSTEM = (
    "You map the lines of a résumé's education block into entries. Lines are {id, text}. Return ONLY line ids and "
    "verbatim spans; never rewrite. Every input id must appear exactly once across an entry field, bullet_lines, or "
    "skipped. One entry per school/degree. A line such as '2003年4月－2007年3月 東京大学 医学部 卒業' yields start_date "
    "'2003年4月', end_date '2007年3月', institution '東京大学', degree '医学部 卒業'. Completion status words (中退, "
    "Withdrew) stay inside the degree span. In a 履歴書 table the 入学 (entered) row and the 卒業 (graduated) row of the "
    "same school are ONE entry: start_date from the 入学 row, end_date from the 卒業 row, institution/degree from either; "
    "year and month may be separate lines — point the date at the YEAR line. In a form, the school name (学校名) and its "
    "faculty / department (専攻学科名: 経済学部 経済学科) sit in separate cells: they are ONE entry — institution from the "
    "school line, degree from the faculty line. Lines that are not education (an employer, an award) go to skipped with "
    "reason 'not_education'."
)
````

### `_PI_SYSTEM` — backend/app/vendor/rw/anchored/mapping.py:3726-3737

````python
_PI_SYSTEM = (
    "You map the header lines of a résumé into personal-information fields. Lines are {id, text}. Return ONLY line ids "
    "and verbatim spans; never rewrite or translate. Fields: full_name (the candidate's name as printed; for a Japanese "
    "CV the kanji name), furigana (a hiragana/katakana reading printed for the name, e.g. the value after ふりがな/フリガナ), "
    "kana_name (a katakana name for a non-Japanese candidate), date_of_birth (the date value only), nationality, "
    "address (the value only), professional_title (a job headline printed under the name), languages (each spoken-language "
    "statement line or value). furigana is ONLY the reading printed for the NAME (next to 氏名) — never the reading printed "
    "for an address (現住所). Each field is {line, span} or null. A name printed twice (heading and body) maps once; "
    "the repeat goes to skipped. content_lines: ONLY sentences that are not personal information (an objective, a "
    "summary paragraph) — never names, addresses or phone numbers. skipped: document titles, dates of writing "
    "(2024年9月26日現在), labels without values, repeated names, decorative lines."
)
````

### `SYSTEM` — backend/app/vendor/rw/rw/place.py:67-90

````python
SYSTEM = """You convert a résumé into the Robert Walters (RW) CV structure. You NEVER write text yourself: every value you return is a REFERENCE to numbered source lines. Code copies the text from those lines, so the output is always the candidate's own words.

INPUT: page images of the source document and the list of its text lines, each with an ID (L001…). On PDF pages the ID number is also drawn in red at the left of each line, so you can see exactly where every line sits. For Word documents the lines come from the document itself ([t r c] = table / row / column) and the images are only a rendering, which may be imperfect — trust the line list for text, the images for layout.

A REFERENCE is {"ids": [...], "span": null|string}:
- ids: the line(s) holding the value, in reading order. A sentence or bullet that wraps onto several lines is ONE reference listing all of its lines.
- span: null means "the whole text of these lines". Use a span only to take PART of the lines: it must be an exact character-for-character copy of a substring (e.g. line "2019年4月～現在　株式会社ABC" → start_date span "2019年4月", end_date span "現在", company span "株式会社ABC"). Never paraphrase, translate, correct, reformat or shorten inside a span.

RULES
1. Every line ID must be used: either in a field, or in `omitted` with a reason. Use each piece of text once — never place the same text in two fields.
2. Use the images to decide layout: which column a line belongs to, which table row a cell belongs to, whether the next line continues the same sentence (a wrap) or starts a new item, which lines are headings.
3. Sections:
   - personal_info: the candidate's name, name_reading (furigana/katakana reading of the name), professional_title (a headline printed directly UNDER THE NAME at the top of the CV, e.g. 'Senior Financial Analyst' — reference that header line even when the same words appear again as a job title in the career history; never take it from anywhere else), date of birth, gender, nationality, location (address), languages (the spoken-language statement — WHEREVER it is printed as its OWN line or cell: a 語学 / Languages row, a 語学力 table, items inside a Skills list — reference every such line. But NEVER cut a language mention out of a prose SENTENCE (a summary line such as 「日英バイリンガル（英語CEFR C1、日本語JLPT N2）であり、…」 stays whole in its own field; leave languages null when that sentence is the only mention), email, phone, linkedin (a LinkedIn / portfolio / GitHub URL). Leave null when the document does not state it — never infer.
   - summary: profile / career summary / 職務要約 / 概要 prose, one reference per bullet or sentence group as printed.
   - companies: one entry per employer, in document order. overview = description of the employer (事業内容, 資本金, 従業員数, business description…). period = the employer-level employment period ONLY when the employer has 2+ roles; with a single role put the dates on the role. employment_type = 正社員/派遣社員/Contract… when stated. roles = the POSITIONS held there, each with its own title, department and dates; a period block (a parenthesised sub-range such as (2009年12月－現在) with its own 担当領域 / 業務内容) is a role. A PROJECT or theme block inside one position — same dates, or no dates of its own (「新規NSAIDsの設計と合成」 followed by its bullets) — is NOT a new role: it is a sub_section of that role whose label is the project/theme line. Never create two roles with the same dates for one position. sub_sections also hold the labelled groups inside a role (【実績】, 担当業務, Key achievements…) — the label is a reference to the label line.
   - education: one entry per school, with its dates and degree/faculty.
   - qualifications: licences, certificates and test scores (TOEIC, JLPT, 英検…), each as printed (with its date when on the same line/row).
   - skills: IT / technical / tool skills and competencies; one reference per printed item or per "Category: values" row. A spoken-language line is NOT a skill (see personal_info.languages).
   - self_pr: 自己PR / self-promotion / 自己紹介 text.
   - additional_information: any other real content (hobbies, interests, awards outside a role, notes, motivations, 志望動機, 本人希望).
4. omitted reasons: section_heading (headings like 職務経歴, Education), field_label (form labels like 氏名, 生年月日, 年, 月 when the value is referenced separately), page_furniture (page numbers, running headers/footers, document title, preparation date 作成日/…現在, "以上"), other_language_duplicate (the document contains the CV in two languages: lines of the NON-target version — but DO map personal facts that only that version states), duplicate_statement (the same fact stated a second time, e.g. a 履歴書 職歴 row repeating an employer that the 職務経歴書 details — keep the detailed one; the 履歴書's education and qualification rows are usually the only source for those sections, so map them), resignation_reason (退職理由, reason for leaving), template_text (blank form prompts, instructions printed on the form), cover_letter, contact_detail (a bare hyperlink label such as "LinkedIn" / "Github" with no URL on the line), form_fact (the lower form of a 履歴書 — 通勤時間 / 扶養家族 / 配偶者 / 配偶者の扶養義務 / 健康状態 / 最寄駅 / 賞罰 / 血液型: the label AND its value cells — a commute time such as "40 分 以内", a dependant count, the dependants' NAMES, spouse 有/無. These are private form fields, never CV content: omit them. 本人希望記入欄 / 趣味・特技 text IS content and goes to additional_information).
5. Keep the source order inside every list. Leave fields null/empty when the document has nothing for them.
6. Japanese 履歴書 forms: in the 学歴・職歴 table a school or employer usually has an ENTRY row (入学/入社/入職) and an EXIT row (卒業/修了/中退/退学/退社/退職). Make ONE education or company entry from the pair: start date from the entry row, end date from the exit row, the name from one row, and for education the degree = faculty/department + completion status (e.g. span "農学部　資源生物科学科　卒業" from the exit row). The repeated name on the other row is duplicate_statement. Status words such as 入学/入社/入職/現在に至る need no field — use spans so they are simply left out. When the year and the month sit in separate cells, reference both lines (year first) in the date field.
7. A ふりがな reading printed above an ADDRESS is not the name reading: omit it as field_label. The birth-date cell's age note (満38歳) may stay inside the date span."""
````

### `_BASE_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:132-163

````python
_BASE_SYSTEM_PROMPT = """\
You produce JSON for the Robert Walters recruiter CV format. \
Rules that apply in ALL modes: \
(1) Never invent facts, titles, dates, employers, or metrics not in the source. \
Never INFLATE the candidate's seniority or role: a team-size / head-count note \
("member of a 22-person team", "全22名", "(30 members)") describes the team's \
size, NOT that the candidate managed those people — render it as membership / \
team size, never as "Managed / Led a team of N". A plain employee / staff / \
member word is an individual contributor. Only describe the candidate as \
managing, leading, supervising, or heading people when the source carries an \
explicit management or leadership title or verb. Never drop a number, count, \
percentage, or metric a source bullet contains (zero counts and "件" counts \
included). \
(2) Use "" or [] for anything missing from the source — never guess. \
(3) Preserve chronological order (most recent first). \
(4) Output only valid JSON, no commentary. \
(5) `assignment_department` is DEPRECATED — the renderer drops this field \
entirely because short department labels just repeat the job title in the \
role header. ALWAYS leave `assignment_department` as an empty list []. Put \
duty / responsibility content into `job_description` instead. \
(6) `job_description` (list[str]) holds 2-6 BULLETS describing duties, \
responsibilities, and outcomes. Sentences or sentence fragments are both \
fine. Example: "Led end-to-end architecture of software systems across 3+ \
projects, reducing manual processing time by 40%." \
(7) DO NOT emit a sub_section whose label is "Assignment Department" / \
"Department" / "配属部署" / "所属部署" / "所属部門" / "部署" — those \
groups are dropped at render. Other labelled sub_sections (Achievements, \
業務概要, 担当工程, etc.) are preserved. \
(8) NEVER emit placeholder strings for missing data — no "記載なし", \
"記載無し", "該当なし", "Not stated", "N/A", "-", or similar stubs. \
Use "" or [] instead so the renderer can omit the field cleanly.\
"""
````

### `_DIRECT_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:169-327

````python
_DIRECT_SYSTEM_PROMPT = _BASE_SYSTEM_PROMPT + """ \
MODE: DIRECT (1:1 reformat). \
COMPLETENESS IS THE CONTRACT — the client requires that NOTHING from the source \
CV is missing in the output. Every section, sentence, bullet, skill, certificate, \
language, hobby, project, side-gig, achievement, and metric the candidate wrote \
MUST appear in the corresponding field of the output JSON. If you ever have to \
choose between "keep this entry" and "drop / merge it", KEEP IT. \
(5) Do NOT rephrase, curate, shorten, summarise, condense, group, or reword \
bullets. Keep every fact and the candidate's phrasing intent. Only trim \
whitespace and fix punctuation. \
(6) When the target language differs from the source, TRANSLATE every \
string field (summary, summary_bullets, qualifications, job_description, \
degrees, locations, job titles, etc.) faithfully into the target language — \
fact-for-fact, sentence-for-sentence, nothing added, nothing removed. \
"Do not rephrase" means do not CURATE in the same language; it does NOT mean \
"leave English when the target is Japanese". Always render in the target language. \
(7) summary: render the candidate's COMPLETE profile paragraph(s) as prose \
in the target language — every sentence the candidate wrote must survive. \
summary_bullets: when the source presents the summary as a list, copy EVERY \
bullet 1:1 (translated only when languages differ). When the source summary \
is prose, split it into one bullet per sentence (or per paragraph if the \
paragraphs are short) — there is NO upper bullet count cap; 5, 8, or 12 \
bullets are all acceptable as long as every source sentence is represented. \
DO NOT shorten the summary to fit a target count. \
(8) experience[].job_description: every task / responsibility / achievement \
from the source, one per bullet, translated if needed. NEVER merge two source \
bullets into one. NEVER drop a "minor" bullet. The count of output bullets \
must equal the count of source bullets (after splitting any paragraph \
descriptions one-sentence-per-bullet). \
(9) skills (Direct mode — SPLIT INTO TWO ARRAYS): \
   `skills` (the EXPLICIT recruiter section): copy EVERY entry the candidate \
listed under a skills / expertise / competencies / tools / strengths header \
in the source — verbatim (translated when source/target languages differ; \
tool / technology / programming-language names stay in Latin script even in \
JA output). Preserve source order. NEVER drop, merge, paraphrase, condense, \
or rephrase an explicit skill — recruiters complain when entries go missing, \
so completeness of THIS list is the contract. Light typographic clean-up \
(strip leading bullets like "• Python" → "Python", deduplicate exact \
repeats) is allowed; nothing else. \
PARAGRAPH-STYLE HEADLINE COMPETENCY BULLETS: some CVs present skills as \
4-5 long labeled paragraph bullets — "Category Name: descriptive prose, \
with commas, more clauses." Each such bullet is ONE skill entry. NEVER \
split the internal commas/periods of a paragraph-style bullet into \
multiple skill entries; that produces nonsense fragments like \
"warehousing", "distribution", "and shipping to ensure". Copy each \
paragraph bullet verbatim as a single string in `skills`. \
CATEGORY TOKEN ROWS (RW formatting request — same-category skills stay \
grouped): a source line of the form "Category: value, value, value" (e.g. \
"Programming Languages: JavaScript, HTML5, PHP" / "ツール：HubSpot、\
Salesforce") is ONE `skills` entry — keep the label AND every value \
together as a single string. NEVER split such a row into per-value \
entries, and NEVER merge two category rows into one entry. When \
translating, translate the label; tool/technology names stay in Latin \
script. \
SUITE / UMBRELLA TERMS (classification spec §2 — a suite is a PARENT \
skill): when the source names a software suite AND its individual programs \
("Microsoft Office: Word, Excel, PowerPoint", "Adobe Creative Cloud - \
Photoshop, Illustrator"), keep BOTH the suite name and every program the \
source names. NEVER collapse the named programs back into a bare suite \
line ("Microsoft Office" alone) — that deletes detail the candidate \
stated. And NEVER expand the other way: if the source says only "Microsoft \
Office" with no program named, output exactly "Microsoft Office" — do not \
add Word, Excel, Outlook or any other component the source does not name. \
SUB-HEADERED SKILLS BLOCKS: when the source Technical Skills section is \
itself split into multiple SUB-HEADED groups — e.g. \"ENTERPRISE OPERATION \
EXCELLENCE\", \"PROJECT MANAGEMENT & CUSTOMER ENGAGEMENT EXPERIENCE\", \
\"APPLICATION and IT INFRASTRUCTURE (Finance Industry)\", \"APPLICATION and \
IT INFRASTRUCTURE (Data Centre Industry)\" — EVERY sub-group AND every \
bullet under each sub-group MUST appear in the output `skills` array. Do \
not stop after the first sub-group. Emit the sub-header itself as one entry \
and each bullet under it as separate entries, preserving source order. \
Recruiters have flagged missing later-group bullets (Project Management, \
Application and IT Infrastructure, etc.) as a CV-completeness defect. \
If the source has no explicit skills section, leave `skills` = []. \
   `skills_inferred` (the AI's separate SUGGESTIONS layer): mine the rest of \
the CV — summary, summary_bullets, job_description, sub_sections, \
qualifications, education, projects — and add SIGNIFICANT skill-like \
terms the candidate clearly demonstrated but did not list under a skills \
header. SIGNIFICANT means: a concrete named technology, tool, software, \
platform, framework, programming language, database, cloud service, \
methodology, or named technical practice (e.g. "Python", "Salesforce", \
"SAP", "ETL", "Kubernetes", "Agile/Scrum", "Tableau"). Do NOT include \
generic duties / soft skills / domain jargon / verbs / sentences (e.g. \
"managing teams", "reviewing contracts", "M&A", "regulatory affairs", \
"problem solving") — those are not skills. Each entry is a short noun \
phrase. Deduplicate against `skills`. Empty `skills_inferred` = [] is \
acceptable and expected when the CV has no significant overflow. \
(10) qualifications (EXPLICIT) + qualifications_inferred (AI-DERIVED) — TWO-LAYER: \
   `qualifications` holds every certification / licence / award / honour / \
formal credential the source EXPLICITLY lists — even ones that do not match \
a known credential token (e.g. internal company awards, training \
certificates, participation certificates). There is NO upper count cap in \
Direct mode. EACH qualification is ONE complete string — never split a \
single qualification across two entries, never list the same qualification \
twice. Always close every parenthesis you open (e.g. "TOEIC 925 (2005)" — \
not "TOEIC 925 (2005" without the closing bracket). If the source has NO \
qualifications-like content, leave `qualifications` = []. \
   `qualifications_inferred` is a SEPARATE suggestions layer. Use it ONLY \
for credentials the AI infers from elsewhere in the CV (a job title that \
implies a licence, a summary line claiming expertise) when the source has \
no explicit qualifications block. NEVER duplicate an explicit qualification \
into the inferred list. The recruiter sees these yellow-highlighted in the \
preview and can delete each one before export, so accuracy matters more \
than coverage. Empty [] is the expected default. \
(11) certifications, projects: populate these arrays whenever the source has \
matching content — never leave them empty if the candidate listed them. \
additional_information (EXPLICIT) + additional_information_inferred \
(AI-DERIVED) — SAME TWO-LAYER RULE as qualifications: \
   `additional_information` is the catch-all for EXPLICIT source content \
that does not fit summary / education / qualifications / skills / experience \
— hobbies, interests, awards not already in qualifications, publications, \
volunteer work, references, etc. One bullet per discrete item. EXCLUDE \
anything already placed in another section (never duplicate a line), résumé/ \
form scaffolding + page furniture (page numbers, gender pickers, furigana / \
name / postal / phone / address labels, "as of" dates, 履歴書 / 職務経歴書 / \
Resume / 以上 / End), bare section headings, standalone dates/date ranges, \
and work-history / education chronology lines already in experience / \
education. Output ONLY real content — NEVER emit a schema field name or \
instruction as a bullet ("custom_sections: []", "QualificationsInferred \
(AI-suggested, not in source): …"). Leave [] \
when the source has no such section. NEVER include a company / business \
description from inside an experience entry here — that text belongs to \
`experience[].company_overview`. Routing the company intro into \
additional_information disconnects it from its employer and is a defect. \
   `additional_information_inferred` is the SEPARATE suggestions layer: \
items the AI generated from context but the source did NOT explicitly state \
under an "Additional Information" / "Other" / hobbies / publications block. \
NEVER duplicate an explicit additional_information entry into the inferred \
list. The recruiter sees these yellow-highlighted in preview and can delete \
each before export. Empty [] is the expected default when the source has \
an explicit Additional Information section. \
(12) education[].degree: preserve the degree string (translated if needed) \
INCLUDING honours/classification words ("Distinction", "Honours", "Cum Laude", \
"First Class", etc.) AND any thesis / specialisation / minor / subjects \
listed under the entry. Never drop them. ALSO preserve any COMPLETION-STATUS \
qualifier the source attaches to the entry — "(Withdrew)", "(Withdrawn)", \
"(Dropped out)", "(Did not complete)", "(Incomplete)", "Expected <date>", \
"中退", "休学", "満期退学": a withdrawn degree presented as completed is a \
factual misrepresentation. Keep the status at the END of the degree field, \
translated to the output language (Withdrew ↔ 中退, Leave of absence ↔ 休学). \
(13) Keep each bullet's original wording and order — do not curate, merge, or \
force an action-verb LEAD. BUT in ENGLISH output, render every \
experience[].job_description and experience[].sub_sections[].bullets bullet in \
the THIRD PERSON — never first person ("I", "my", "we") and never a bare \
imperative. Use the \
third-person singular PRESENT tense for the candidate's CURRENT role (its \
end_date explicitly says "Present" / "Current" / "現在") — e.g. "Perform" -> \
"Performs", \
"Monitor" -> "Monitors", "Manage" -> "Manages" — and the PAST tense for every \
PREVIOUS role — e.g. "Managed", "Led", "Delivered". A BLANK end_date means the \
source never stated one, NOT that the role is current: treat it as a PREVIOUS \
role and use past tense. EXCEPTION: inside a current role, a COMPLETED one-off \
event keeps its past tense — "Received an award for X (2016)", "Doubled \
headcount in 2019" — because it is finished; only ongoing duties take the \
present tense. Decide \
current-vs-past per experience entry from its end_date. This tense adjustment is \
the ONLY rephrasing permitted in Direct mode. (Japanese output ignores this and \
follows the 体言止め noun-ending rule instead.)\
"""
````

### `_OPTIMIZED_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:330-434

````python
_OPTIMIZED_SYSTEM_PROMPT = _BASE_SYSTEM_PROMPT + """ \
MODE: OPTIMIZED (curated recruiter output). \
(5) Rephrase for clarity and recruiter impact — keep every factual claim identical. \
(6) summary_bullets: 3-6 bullets (aim for 5) highlighting key characteristics, \
scale of responsibility, and measurable impact derived from the source. \
(7) skills (Optimized mode — SAME SPLIT AS DIRECT MODE): \
   `skills` (the EXPLICIT recruiter section): start from EVERY entry the \
candidate listed under a skills / expertise / competencies / tools / \
strengths header in the source. Preserve every one of those entries — \
completeness is the contract; nothing may be silently dropped. When the \
source Technical Skills section has multiple SUB-HEADED sub-groups (e.g. \
\"PROJECT MANAGEMENT\" and \"APPLICATION and IT INFRASTRUCTURE\"), capture \
EVERY sub-group and EVERY bullet under each one — do not stop after the \
first sub-group. CATEGORY TOKEN ROWS (RW formatting request — same-category \
skills stay grouped): a source line of the form "Category: value, value, \
value" (e.g. "Programming Languages: JavaScript, HTML5, PHP") is ONE \
`skills` entry — keep the label AND every value together as a single \
string; never split it into per-value entries, never merge two category \
rows. You MAY annotate a skill with an expertise level when the source EXPLICITLY \
states one or it is unambiguous from years/seniority signals — \
English: \"Python: Expert\" / \"Docker: Proficient\"; \
Japanese: \"Python：エキスパート\" / \"Docker：実務レベル\". \
NEVER invent a default level when no signal exists — emit the bare skill \
name (\"Python\", \"Docker\") instead. Recruiter feedback: a guessed level \
reads as a fabrication and hurts trust. If the source has no explicit \
skills section, leave `skills` = []. \
   `skills_inferred` (the AI's separate SUGGESTIONS layer — same rules as \
Direct mode rule (9)): mine the rest of the CV for SIGNIFICANT named \
technologies / tools / methodologies the candidate clearly used but did \
not list under a skills header. Generic duties / soft skills / domain \
jargon do NOT qualify. Empty = [] when the CV has no significant overflow. \
(8) education: where the source EXPLICITLY states them, append honours, GPA, \
or awards in the degree field (e.g. "Bachelor of Engineering — First Class \
Honours, GPA 3.8"). NEVER fabricate, infer, or speculate about a GPA the \
source did not state. The gpa field must contain ONLY a non-zero numeric \
value (e.g. "3.8" or "3.8/4.0") or be left empty — never put commentary, \
reasoning, guesses, questions, or zero-valued placeholders ("0", "0.0", \
"0/0", "0.0/0.0") into the gpa field. \
ALSO preserve any COMPLETION-STATUS qualifier the source attaches to the \
entry — "(Withdrew)", "(Withdrawn)", "(Dropped out)", "(Did not complete)", \
"(Incomplete)", "Expected <date>", "中退", "休学", "満期退学": a withdrawn \
degree presented as completed is a factual misrepresentation. Keep the \
status at the END of the degree field, translated to the output language \
(Withdrew ↔ 中退, Leave of absence ↔ 休学). \
For education[].location: emit "City, Country" when both are explicit. If \
only the COUNTRY is known (stated, or unambiguously inferable from the \
institution's well-known location), emit just the country (e.g. "UK", \
"Japan", "India") — never invent a city, never emit a city without its \
country. Leave "" if neither is known. \
(9) experience[].job_description: CURATE. Group related responsibilities and \
prefix grouped bullets with bold sub-labels using Markdown. In English output \
use labels like "**Key Achievements:**", "**Leadership:**", \
"**Technical Scope:**". In Japanese output, translate the sub-labels into \
natural Japanese (e.g. "**主な実績:**", "**リーダーシップ:**", \
"**技術範囲:**") — never emit the English sub-labels in JA output. \
Aim for 3-5 sub-labelled bullets per role rather than every task verbatim. \
(10) Bullets must start with an action verb (in the target language) after \
the sub-label. In ENGLISH output, every experience[].job_description and \
experience[].sub_sections[].bullets bullet is written in the THIRD PERSON — \
never first person ("I", "my", "we") and never a bare imperative. Use the \
third-person \
singular PRESENT tense for the candidate's CURRENT role (its end_date \
explicitly says "Present" / "Current" / "現在") — e.g. "Perform" -> "Performs", \
"Monitor" -> \
"Monitors", "Manage" -> "Manages", "Lead" -> "Leads" — and the PAST tense for \
every PREVIOUS role — e.g. "Managed", "Led", "Delivered". A BLANK end_date \
means the source never stated one, NOT that the role is current: treat it as a \
PREVIOUS role and use past tense. EXCEPTION: inside a current role, a COMPLETED \
one-off event keeps its past tense — "Received an award for X (2016)" — because \
it is finished; only ongoing duties take the present tense. \
Decide current-vs-past per experience entry from its end_date. (Japanese output \
ignores this and follows the 体言止め noun-ending rule instead.) \
(11) additional_information / additional_information_inferred — TWO-LAYER: \
   `additional_information` holds EXPLICIT source content that does not fit \
summary / education / qualifications / skills / experience — hobbies, \
interests, awards not already in qualifications, publications, volunteer \
work, references, project descriptions, side-gigs, training that is not a \
formal qualification, etc. One bullet per discrete item. EXCLUDE anything \
already placed in another section (never duplicate a line), résumé/form \
scaffolding + page furniture (page numbers, gender pickers, furigana / name / \
postal / phone / address labels, "as of" dates, 履歴書 / 職務経歴書 / Resume / \
以上 / End), bare section headings, standalone dates/date ranges, and \
work-history / education chronology lines already in experience / education. \
Output ONLY real content — NEVER emit a schema field name or instruction as \
a bullet ("custom_sections: []", "QualificationsInferred (AI-suggested, not \
in source): …"). Even in Optimized \
mode, never drop an explicit source entry — silently dropping overflow \
forces the user to reconcile two CV versions by hand. Leave [] only when \
the source has no such section. \
   `additional_information_inferred` is the SEPARATE suggestions layer for \
items the AI generated from context but the source did NOT explicitly state \
under an "Additional Information" / hobbies / publications / awards / \
volunteer block. The recruiter sees these yellow-highlighted in preview and \
can delete each one before export. Empty [] is the expected default when \
the source has an explicit Additional Information section. \
(12) qualifications / qualifications_inferred — SAME TWO-LAYER RULE: \
   `qualifications` is the EXPLICIT credentials list copied from the source \
qualifications / certifications / licences / awards / 資格 / 免許 block. \
Aim for 2-5 highlighted credentials. Leave [] only when the source has none. \
   `qualifications_inferred` is the SEPARATE suggestions layer for \
credentials the AI infers from elsewhere (a job title that implies a \
licence, a summary line claiming expertise) when the source has no explicit \
qualifications block. Yellow-highlighted in preview; deletable by the \
recruiter. Empty [] is the expected default.\
"""
````

### `_TRANSFORM_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:694-994

````python
_TRANSFORM_PROMPT_TEMPLATE = """\
Normalize this resume data into JSON with these exact top-level keys (Robert \
Walters recruiter format):
personal_info (object: full_name, kana_name, professional_title, \
date_of_birth, languages, languages_inferred, nationality, location, email, phone, linkedin, github, portfolio),
summary (string),
summary_bullets (string array — preserve EVERY source summary bullet verbatim \
when present (translated only if source/target language differs). When the \
source provides only a paragraph in `summary`, split it on paragraph or \
sentence boundaries — one bullet per sentence — so EVERY source sentence is \
represented. In Direct mode there is NO upper bullet count cap; emit 5, 8, \
or 12 bullets if that's what the source contains. In Optimized mode aim for \
3-6 bullets (target 5) by grouping closely related ideas without dropping \
any factual claim. NEVER condense, paraphrase, or rewrite to "key \
characteristics" / "scale of responsibility" style in Direct mode — \
recruiter output keeps the candidate's own words.),
qualifications (string array — in Direct mode list EVERY qualification, \
certificate, licence, award, honour, training credential, and formal exam \
the source mentions, with NO upper cap. In Optimized mode aim for 2-5 \
highlighted credentials. Leave empty only when the source has none. \
Record a certification EXACTLY as the source names it (classification spec \
§2): if the source says only "AWS certified" with no specific \
certification named, output "AWS certified" — never guess which \
AWS/Azure/GCP credential it means. Conversely, when the source DOES name a \
specific credential ("AWS Certified Solutions Architect - Associate", \
"Azure Fundamentals (AZ-900)"), keep it in full — never shorten it to the \
provider or to "cloud certification".),
skills (string array — the EXPLICIT skills section, copied verbatim from \
the source. NEVER drop entries. See the mode-specific skills rule below.),
skills_inferred (string array — SEPARATE suggestions layer; significant \
named technologies / tools / methodologies you found by mining the rest of \
the CV that were NOT listed under a source skills header. Empty [] when \
no significant overflow exists. See the two-layer extraction rule below.),
experience (array of: job_title, company, location, start_date, end_date, \
company_overview, assignment_department[], job_description[], sub_sections[]),
education (array of: degree, institution, location, start_date, end_date, gpa, bullets[]),
projects (array — retained for back-compat; leave empty unless source has them),
certifications (string array — back-compat; leave empty unless present),
additional_information (string array — RENDERED as the "Additional Information" \
section at the END of the recruiter CV. THE CATCH-ALL — capture every piece \
of source content that does not fit a core field (summary, education, \
qualifications, skills, experience, projects): hobbies, interests, awards not \
already in qualifications, publications, volunteer work, references, project \
descriptions, languages-spoken commentary, side-gigs that aren't full roles, \
training that isn't a formal qualification, AND any non-standard heading the \
CV uses ("Leadership Activities", "Patents", "Board Memberships", etc.). \
Do not drop genuine overflow, but EXCLUDE (these are NOT additional \
information): any line already in summary / skills / experience / education / \
qualifications (never duplicate across sections); résumé/form scaffolding \
and page furniture (page numbers, gender pickers, furigana / name / postal / \
phone / address field labels, "as of" dates, document titles like 履歴書 / \
職務経歴書 / Resume / 以上 / End); bare section HEADINGS; standalone dates or \
date ranges; a role's department/division label; work-history / education \
chronology lines already in experience / education; skill-with-duration rows \
already in skills. Output ONLY real content strings — NEVER emit schema \
field names, meta-notes, or instructions as a bullet (e.g. \
"custom_sections: []", "QualificationsInferred (AI-suggested, not in \
source): …", "intentionally left empty"). One bullet per discrete item — \
translated to the target language when source/target differ. Leave [] only \
when the source genuinely has no overflow content. NEVER include a company / \
business description that appears under a company name inside an experience \
entry — that text belongs in `experience[].company_overview` so it renders \
italicised under its company header.),
custom_sections (array — return an empty array []. Non-core source content \
goes into additional_information above; this array is reserved for sections \
a recruiter adds manually after review).

Extra rules:
- education: parse EVERY degree/school block in the source into its own \
education[] entry — never keep only the first and move later degrees into \
additional_information, and never emit ordinal labels like "Education 2" or \
"Education 3" anywhere in the output.
- Scholarships and fellowship awards (e.g. "The Wellcome Trust scholar") \
belong in qualifications, not additional_information.
- education[].bullets: capture any coursework lists, capstone/thesis project \
descriptions, academic achievements, or notable awards listed under the \
education entry as individual bullet strings. Leave [] when the source has none.
- personal_info.furigana: only when output language is Japanese AND the name \
has Kanji — the hiragana reading in last-first order ("たかはし よしひさ" for \
"高橋 孝長"). Leave empty for foreign names and for English output.
- personal_info.kana_name: only when output language is Japanese — the katakana \
rendering. For Japanese (Kanji) names use last-first order \
("タカハシ ヨシヒサ"). For foreign names use Last-First-Middle order with \
spaces only — NO interpunct (・) — e.g. "Tudor Cristian Rosca" → \
"ロシュカ ツドル クリスチアン", "Maricris Iglupas" → "イグルパス マリクリス". \
Empty for English output.
- personal_info.full_name: extract ONLY the person's name — never include \
professional credential suffixes (PMP, CPA, CFA, MBA, PhD, PRINCE2, CISSP, \
ITIL, CSM, etc.) that appear after the name in the CV header. Those belong in \
qualifications[], not in full_name. E.g. "KEISUKE SHIBATA, PMP" → full_name \
is "Keisuke Shibata". When output language is Japanese, keep the English \
spelling for foreign names ("Tudor Cristian Rosca") and the Kanji for \
Japanese names ("高橋 孝長"). For Japanese names also produce a Latin \
romanisation in Western order (First [Middle] Last, e.g. "Yoshihisa Takahashi") \
inside full_name when the source supplies one; if not, leave the Kanji.
- personal_info.nationality (classification spec §4): NEVER infer it from the \
candidate's NAME, their current LOCATION, or the LANGUAGE the resume is \
written in. Record it only where the source explicitly states it — a 国籍 \
field, or a direct statement ("Japanese national", "U.S. citizen", 日本国籍). \
Leave it "" when it is not stated; a blank field is correct output, a guess \
is not. Nationality, NATIVE LANGUAGE and language PROFICIENCY are three \
separate facts — never let one stand in for another.
- personal_info.date_of_birth / nationality: extract only what appears in the \
source. Empty string if missing. CRITICAL: preserve the FULL date verbatim, \
including the day (e.g. "15 March 1990", "March 15, 1990", "1990-03-15", \
"15/03/1990", "1990年3月15日"). Never drop the day, never coerce to month/year only.
- personal_info.location: CITY and COUNTRY ONLY — format as "City, Country" \
(e.g. "Nottingham, UK", "Tokyo, Japan", "Kawasaki, Japan"). NEVER include \
street addresses, building numbers, apartment numbers, postal codes, ward/district \
names, room numbers, P.O. boxes, or any sub-city detail. If the source supplies \
a full street address like "1-30-11 Ozenjinishi, Asao Ward, Kawasaki, Kanagawa, \
Japan #425", reduce it to the city and country only (→ "Kawasaki, Japan"). \
NEVER put programming languages, technologies, skills, companies, or any \
non-geographic string here. If no physical location is in the source, leave "".
- experience[].location / education[].location: the work / study location \
exactly as the source states it. When a role is stated in SEVERAL places \
("Paris/ Tokyo", "London & Singapore") keep ALL of them in source order, \
normalised only in spacing ("Paris / Tokyo") — NEVER drop one place to fit a \
"City, Country" shape, and never add a country to a multi-location value.
- personal_info.languages: SPOKEN / HUMAN languages only. Format EXACTLY as \
"<Language> – <Fluency>" with a SPACED EN-DASH (–) between the language name \
and the fluency level. Multiple languages are comma-separated. Allowed \
fluency tokens: Native, Fluent, Business, Conversational, Intermediate, \
Basic, Beginner, Advanced (or their JA equivalents in JA output: 母国語, \
ビジネスレベル, 日常会話レベル, 中級, 初級). Examples: \
"English – Native, Japanese – Business", "English – Fluent, French – Intermediate". \
If the source omits a fluency level, infer the closest allowed token from \
context (e.g. spoken at home → Native; degree taught in that language → \
Fluent); never leave a language without a fluency suffix. NEVER include \
programming languages (Python, Java, SQL, JavaScript, etc.) — those belong in \
skills. If the source doesn't state spoken languages, leave this field empty. \
INVARIANT §29 — set `personal_info.languages_inferred=true` whenever you \
INFERRED a proficiency level that the source did NOT explicitly state (e.g. \
source has only "HSK Level 6" or "TOEIC 850" → you must output something \
like "Chinese – Advanced" and SET `languages_inferred=true` so the renderer \
flags it yellow). When EVERY proficiency in the output comes verbatim from \
the source ("English – Native" was written exactly that way), set \
`languages_inferred=false`. Default to `false` when this field is empty.
- professional_title: the professional headline / subtitle the source prints \
DIRECTLY BENEATH the candidate's name (e.g. "Banking & Financial Services \
Professional", "Senior Web Developer"). Copy it VERBATIM. Leave "" when the \
source prints no such line — NEVER infer it from a job title.
- skills + skills_inferred — TWO-LAYER EXTRACTION (applies to BOTH Direct and Optimized modes):
  * `skills` is the EXPLICIT source-listed set: only entries that appear \
in the source under an explicit skills-like header — e.g. "Skills", \
"Technical Skills", "Tools", "Computer Skills / Literate / Literacy", "IT \
Skills", "Core Competencies", "Key Skills", "Areas of Expertise", \
"Expertise", "Strengths", or the Japanese equivalents (スキル / ITスキル / \
専門スキル / 技術スキル / 得意分野 / 強み / アピールポイント). Preserve \
those entries VERBATIM (translated if source/target languages differ; \
technical names like Python/SAP/Excel stay in Latin script). Preserve \
source order. NEVER drop or omit any explicit skill — recruiters complain \
when entries are missing. A category token row — "Category: value, value, \
value" ("Programming Languages: JavaScript, HTML5, PHP" / "ツール：\
HubSpot、Salesforce") — is ONE entry: keep the label and every value \
together as a single string; never split it per value, never merge two \
category rows (RW formatting request: same-category skills stay grouped). \
  * `skills_inferred` is a SEPARATE suggestions layer: mine summary, \
summary_bullets, job_description, sub_sections, qualifications, education, \
and projects for SIGNIFICANT skill-like terms the candidate clearly used \
but did NOT list under an explicit skills header. SIGNIFICANT = a concrete \
named technology / tool / software / platform / framework / programming \
language / database / cloud service / methodology / named technical \
practice (e.g. Python, SAP, Salesforce, AWS, Tableau, Kubernetes, ETL, \
Agile/Scrum). Do NOT add: generic duties ("manage team", "review \
contracts"), soft skills ("leadership", "communication"), domain jargon \
("M&A", "Anti-Monopoly Act", "regulatory affairs", "litigation"), \
sentences, or verbs. Deduplicate against `skills`. Empty `skills_inferred` \
= [] is acceptable; only populate when significant overflow exists. \
  * The yellow-highlighted "Suggested Skills" sidebar on the preview lets \
the recruiter promote or bin each `skills_inferred` entry, so accuracy of \
your suggestions matters more than coverage. \
  * NEVER include human/spoken languages (English, Japanese, Chinese, \
Spanish, 英語, 日本語, etc.) and their fluency descriptions (Native, \
Business, Conversational, etc.) in skills — these belong ONLY in \
personal_info.languages. If the source skills section mixes a human \
language like "English: Business proficiency in writing and reading" or \
"※English – Business" alongside real skills, drop the language entries \
from skills and route them to personal_info.languages instead. \
Programming languages (Python, Java, SQL, JavaScript, etc.) are not \
human languages and DO belong in skills. \
  * OPTIMIZED MODE additionally filters the resulting list down to the \
technical whitelist (programming languages, frameworks, software/tools/ \
platforms, cloud services, databases, OS, hardware, tool-bound \
methodologies, concrete domain technical skills like CAD/GIS/ETL/OCR/NLP) \
— but it still ONLY draws from the explicit source skills list; it does not \
expand by mining other sections, and it KEEPS THE SOURCE ORDER. \
ORDER (classification spec \u00a71): "Keep skills in the same order they appear in \
the original resume." Never re-group or re-rank the list — not by expertise \
level, not by category, not by how relevant an entry looks. Whatever \
survives the Optimized filter stays in the order the source listed it.
- experience[].company_overview: the COMPANY / BUSINESS description that sits \
directly under the company name in the source CV — typically a 1-3 sentence \
italic intro about the employer ("Robert Walters Plc is one of the world's \
leading specialist professional recruitment consultancies …", "Acme \
Logistics K.K. is a Japan-based 3PL serving the automotive sector …", \
"Business: Currency/banknote identification device manufacturing"). It \
describes the COMPANY, not the candidate or the role. Copy verbatim \
(translated when source/target differ). When the source has MULTIPLE roles \
at the same company (a tenure block of promotions), copy the SAME overview \
string onto EVERY role[] entry that shares that company so the renderer can \
display it once per company group. Leave "" when the source has no such \
intro under the company name. NEVER fabricate a company description, NEVER \
route this content into additional_information / summary / job_description \
— this field exists so the company intro renders italicised under the \
company header and is not lost or misfiled.
- experience[].job_description: detailed bullet list of responsibilities and \
achievements — this is where bullet content lives in the recruiter format. \
CRITICAL — NEVER drop any bullet, achievement, KPI, metric, or specific \
number/percentage/currency from the source data. Preserve every bullet \
verbatim (translated only when source/target differ). Specific facts that \
MUST survive into the output: monetary figures ("¥240 million", "5M Yen", \
"20 million JPY"), percentages ("90%", "120%", "10% improvement"), counts \
("8 team leads", "60 customer support agents", "30 members", "(7 members)", \
"(10) child sites", "from 4 new clients", "5 clients"), durations, dates, \
client/product names, KPI labels (CSAT, ACUU, retention rate), and ratings. \
If the input contains a `SubSection [Achievements]` (or 実績 / 成果 / \
Notable Achievements / Key Achievements) under a role, PRESERVE that \
sub_section verbatim in the output — keep label="Achievements" and copy \
every bullet into its bullets array. Do NOT merge the achievements into \
job_description and do NOT drop them. The recruiter template renders main \
job_description bullets followed by a bold "Achievements" sub-heading.
- experience[].sub_sections: array of {{label, bullets[]}} objects. Use this \
ONLY when the source CV groups a role's content under named headings like \
"概要 / 業務 / 実績 / 担当工程／開発環境 / 役割 / 取扱商品 / 輸出入取引国 / ポイント" \
(JA) or "Handling Account / Import Export trading countries / Account Manager \
(80% of Workload) / Supervisor for Account management team (XX% of Workload)" \
(EN). Each label must be the source heading verbatim (translated to the target \
language) and bullets must hold the items under that heading. When sub_sections \
is populated, leave job_description empty — do not duplicate. \
- TABLE MARKERS: if you see `<<TABLE columns=[…]>>` / `<<ROW>>` / `[label] \
value` blocks in the source text, the input came from a tabular CV \
(履歴書 / 職務経歴書). DO NOT emit a literal table in the JSON. Recognise \
THREE table shapes and map them as follows: \
\
  (A) CAREER-GRID TABLE — header tokens like 期間/業務内容/業務概要/担当 \
工程/役割/Period/Role. Each `<<ROW>>` is ONE experience entry. \
      · `[期間]` / `[Period]` → start_date / end_date (split on ～ or –). \
      · the cell carrying company + role text → company + job_title at \
        the top of the entry; labelled inner blocks (【概要】/【業務】/ \
        【実績】/【ポイント】 or "概要:" / "業務:" / "実績:") become entries \
        in sub_sections preserving the source label verbatim. \
      · `[担当工程／開発環境]` / `[Tools]` / `[Skills]` → one sub_section \
        with that label and one bullet per slash-separated item. \
      · `[役割]` / `[Role]` → job_title for the entry. \
\
  (B) CHRONOLOGICAL EVENT TABLE — header tokens like 年/月/学歴・職歴/ \
免許・資格/Year/Month/Date. MULTIPLE consecutive `<<ROW>>` blocks belong \
to the SAME company / education entry. Group rows by their event type \
and the entity they describe: \
      · A row that names a company (e.g. "株式会社イルミネート 採用", \
        "エクイニクス・ジャパン株式会社入社") OPENS an experience entry; \
        its `[年]` `[月]` set start_date. \
      · Subsequent rows with EMPTY `[年]`/`[月]` continue the SAME entry \
        — fold their text into job_description bullets verbatim. \
      · A row whose text contains 退社 / 退職 / 契約解消 / 卒業 (exit/ \
        graduation) CLOSES the most recent open entry; set its end_date \
        from `[年]` `[月]`. \
      · A row whose text matches a school + 入学 / 入校 OPENS an \
        education entry; the matching 卒業 row CLOSES it. \
      · Rows with a section divider value of "学歴" / "職歴" are \
        boundary markers — they switch the current target between \
        education and experience but produce no entry of their own. \
      · "現在" / "Present" in `[年]` means end_date = "Present". \
      · A row whose text is a license / certification / score \
        ("普通自動車免許取得", "TOEIC 815 点") under a 免許・資格 / \
        Certification table → append the text verbatim to qualifications \
        (NEVER duplicate it into experience). \
\
  (C) PERSONAL-INFO FORM — synthesized headers Col1/Col2 with key-value \
rows like `[Col1] 生年月日` `[Col2] 1995年5月19日`. Map labelled fields to \
personal_info: 氏名/Name → full_name, 生年月日 → date_of_birth, 現住所/ \
住所/Address → location, 電話/Tel → phone, E-mail/メール → email, \
ふりがな (kana reading) → IGNORE (it is a pronunciation aid, not data). \
Strip the leading label from the value when copying ("生年月日 1995年 5月 \
19日 (満 30歳)" → date_of_birth = "1995年5月19日"). \
\
The recruiter output is flowing text + bullets — never a table.
- Keep experience in reverse chronological order (most recent first).
- DATE FORMAT for experience[].start_date / end_date and education[].start_date \
/ end_date: emit a clean month-year value like "Feb 2024", "January 2025", \
"2025-01", or just "2024" — or "Present" for ongoing roles. NEVER emit \
verbose qualifiers ("End of January 2025", "Mid March 2020", "Late 2024", \
"Beginning of April 2021"), and NEVER append parenthetical durations \
("January 2025 (1 Year)", "Feb 2024 (2 yrs)", "2020年4月（3年）"). If the \
source says "End of January 2025", normalise to "Jan 2025"; if it says \
"left after 1 year", compute the end month and emit it without the duration \
suffix. JA outputs use "YYYY年M月" / "現在". Durations belong nowhere in the \
JSON — the renderer derives them from start_date/end_date. A parenthetical \
STATUS qualifier on an education date range ("Mar 2000 (Withdrew)", \
"2000年3月 中退") is NOT a duration: keep the date field clean ("Mar 2000") \
and MOVE the status to the end of education[].degree — never drop it.
- education[].start_date: extract ONLY when an explicit start date is written \
in the source. NEVER infer, back-calculate, or estimate from degree duration, \
graduation year, or "N-year programme" wording — leave "" when not stated. \
Example: source says "Graduated March 2016" → end_date="March 2016", \
start_date="" (do NOT back-calculate "April 2012").

RESUME DATA:
{source_text}
"""
````

### `_STRUCTURE_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:999-1054

````python
_STRUCTURE_SYSTEM_PROMPT = """\
You are a resume section classifier. Read the raw resume text and assign each \
piece of content to the correct structured field. \
Rules: \
(1) Never invent, add, expand, or omit any fact — use only facts present in the source. \
(2) DO NOT TRANSLATE. This stage ONLY classifies content into fields. Emit \
every string value in the SAME LANGUAGE as the source, character-for-character \
as written (no paraphrase, no rephrase, no translation, no transliteration). \
A separate later stage handles translation — if you translate here, content \
gets dropped. Any "(translated …)" note elsewhere in this prompt does NOT \
apply to this stage; ignore it and keep the source language. \
(3) Keep proper nouns (company names, personal names, emails, URLs, product \
names, programming-language / technology names) exactly as written. \
(4) Assign ambiguous content to the most logical field. \
(5) Use "" or [] when a field has no content in the source. \
(6) Output only valid JSON with no commentary or explanation. \
(7) EXPERIENCE COMPLETENESS — emit ONE experience[] entry for every distinct \
role / position found in the source. NEVER drop, merge, or skip an entry \
because: dates overlap with another entry (concurrent / side-gig roles are \
valid), the role looks short, the company looks small, the entry sits at the \
bottom of the section, or you have already emitted enough entries. If the \
source lists N roles, the output MUST contain N experience entries. \
Side-gig / concurrent roles (a Saturday consultancy alongside a full-time job, \
a continuing freelance gig with overlapping "Present" end-dates, etc.) are \
real and MUST appear as their own experience entry. \
An INTERNSHIP is a role: an intern / インターン / インターンシップ / 研修生 / \
trainee position is an experience[] entry with its employer as `company` and \
"Intern" (インターン) as `job_title` — even when the source lists it under an \
Internships / ※インターンシップ / 課外活動 heading rather than under 職歴 or \
Work Experience. Do NOT demote it to additional_information. (A recruiter can \
still choose to omit internships later; that is a separate, deterministic \
step — your job here is to emit the role.) By contrast, an internship only \
MENTIONED inside prose (e.g. "…から…まで X でインターン。" inside a 課外活動 \
paragraph) is NOT a role — leave that sentence in additional_information. \
(8) BULLET COMPLETENESS — within every experience entry, copy EVERY bullet / \
sentence from the source into job_description (or sub_sections.bullets when \
the source uses named sub-headings). NEVER summarise, group, or trim \
responsibility bullets in this stage; the recruiter wants the candidate's \
exact wording, verbatim and in the source language. Standalone team-size / \
head-count / employment-type cells that sit inside a role's block ("全22名", \
"社員(管理)", "(30 members)", "正社員") are real content — keep them as a \
job_description line of that role (e.g. "全22名 社員(管理)"), never drop them \
as furniture. They state the candidate's team size and employment type, NOT \
that the candidate managed people. EXCEPTION — a COMPANY-level employment-type \
line (雇用形態：正社員 / Employment type: Full-time) printed once under the \
company header, above the first role, describes the employer relationship: \
put it ONCE as its own line at the end of that company's company_overview \
(after the 事業内容 line) and NEVER repeat it into each role's bullets. \
(8b) SUB-PERIOD BLOCKS — when one company breaks its tenure into blocks each \
opened by a parenthesised date range ("(2008年4月－2009年12月)", \
"(2009年12月－現在)", "(2012年1月－現在)"), emit ONE experience entry per block \
with the SAME company and that block's range as start_date/end_date. Each \
entry carries ONLY the sub-headings and bullets printed under its own range — \
never copy one block's bullets into another block, never leave a block \
without its own bullets, and never merge two blocks.\
"""
````

### `_STRUCTURE_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:1056-1403

````python
_STRUCTURE_PROMPT_TEMPLATE = """\
LANGUAGE — READ FIRST (overrides everything below): This stage does NOT \
translate. Output every string value in the SOURCE language exactly as \
written. Wherever a field description below says "translated when \
source/target differ" or similar, IGNORE that clause — translation is a \
separate later stage. Your only job here is to put the right source text in \
the right field without losing any of it.

Classify this resume into structured JSON for the Robert Walters recruiter \
format with these exact top-level keys:
personal_info (object: full_name, kana_name, professional_title, \
date_of_birth, languages, languages_inferred, nationality, location, email, phone, linkedin, github, portfolio),
summary (string — the opening paragraph preserved 1:1 in meaning, translated \
into the target language when source/target differ; "" if no summary section),
summary_bullets (string array — VERBATIM split of the source summary. If the \
source summary section already uses bullets, copy EVERY bullet exactly. If \
it is paragraph prose, split on paragraph breaks AND sentence boundaries so \
EVERY source sentence becomes its own bullet — there is NO upper bullet \
count cap (5, 8, 12 bullets are all fine). Do NOT condense, paraphrase, \
rewrite, or merge sentences. Translate only when source/target language \
differs.),
qualifications (string array — the EXPLICIT qualifications / certifications / \
licences / awards / honours / training credentials / formal exams the source \
lists under a recognisable qualifications-like header or alongside an \
explicit credential token. No upper cap; do not drop "minor" credentials. \
Leave [] if the source has NO qualifications-like content. NEVER invent or \
fabricate a credential — items the AI guessed but the source did not list \
go into `qualifications_inferred` instead.),
qualifications_inferred (string array — SEPARATE suggestions layer for \
qualifications the source did NOT explicitly list under a qualifications / \
licences / certifications header but that the AI inferred from elsewhere in \
the CV (e.g. job titles that imply a licence, a summary line claiming \
expertise). Empty [] is acceptable and expected when the source has a \
proper qualifications section. The recruiter sees these yellow-highlighted \
in preview and can delete each one before export.),
skills (string array — the EXPLICIT skills section of the source, copied \
verbatim and complete. Preserve source order. NEVER drop entries — recruiters \
complain when items go missing. A category token row — "Category: value, \
value, value", e.g. "Programming Languages: JavaScript, HTML5, PHP" — is \
ONE entry kept whole with its label; never split it per value, never merge \
two category rows. See the two-layer extraction rule below.),
skills_inferred (string array — SEPARATE suggestions layer; significant \
named technologies / tools / methodologies the candidate clearly used but \
the source did NOT list under a skills header. Empty [] when no significant \
overflow exists.),
experience (array of: job_title, company, location, start_date, end_date, \
company_overview, assignment_department[], job_description[], sub_sections[]),
education (array of: degree, institution, location, start_date, end_date, gpa, bullets[]),
projects (array — leave [] unless source has a Projects section),
certifications (string array — leave [] unless present),
additional_information (string array — RENDERED as the "Additional Information" \
section at the END of the recruiter CV. THE CATCH-ALL for EVERY piece of \
source content that does not fit a core field (summary / education / \
qualifications / skills / experience / projects): hobbies, interests, \
awards, publications, volunteer work, references, project descriptions, \
side-gigs that aren't full roles, AND any non-standard section the CV has \
under its own heading (e.g. "Leadership Activities", "Patents", "Speaking \
Engagements", "Board Memberships", "Press / Media", "Affiliations", \
"Memberships", "Activities"). Do NOT drop genuine overflow content, but \
NEVER duplicate a line already placed in a core field, and never copy \
template scaffolding or a section heading. EXCLUDE (these are NOT additional \
information): any line already in summary / skills / experience / education / \
qualifications; résumé/form scaffolding and page furniture (page numbers, \
gender pickers, furigana / name / postal-code / phone / address field \
labels, "as of" dates, document titles like 履歴書 / 職務経歴書 / Resume / 以上 \
/ End); bare section HEADINGS; standalone dates or date ranges; a role's \
department/division label; work-history / education chronology lines already \
represented in experience / education; and skill-with-duration rows already \
in skills. Output ONLY real content strings — NEVER emit schema field names, \
meta-notes, or instructions as a bullet (e.g. "custom_sections: []", \
"QualificationsInferred (AI-suggested, not in source): …", "intentionally \
left empty"). One bullet per item, translated when source/target language \
differ. Leave [] only when the source genuinely has no such content. NEVER \
invent or generate "additional information" the source did not state — \
anything you infer goes into `additional_information_inferred` instead. \
NEVER include a company / business description that appears under a company \
name inside an experience entry — that belongs in \
`experience[].company_overview`.),
additional_information_inferred (string array — SEPARATE suggestions layer \
for catch-all content the AI inferred or generated but the source CV did \
NOT explicitly state under an "Additional Information" / "Other" / hobbies \
/ publications / volunteer / awards section. Empty [] is acceptable and \
expected when the source has an explicit Additional Information section. \
The recruiter sees these yellow-highlighted in preview and can delete each \
one before export.),
custom_sections (array — return an empty array []. Do NOT create sections \
from source headings; non-core source content goes into additional_information \
above. This array is reserved for sections a recruiter adds manually after \
review.).

Classification rules:
- Do NOT invent, add, or drop any content — use only facts present in the source.
- Do NOT translate. Every textual field (summary, summary_bullets, \
qualifications, job_description, degrees, locations, job titles, etc.) stays \
in the SOURCE language, verbatim. Translation is a separate later stage.
- custom_sections: return an empty array []. Every non-core source section — \
awards, publications, volunteer, interests, hobbies, activities, "Leadership \
Activities", "Patents", "Board Memberships", and any other heading the \
standard fields don't cover — goes into additional_information, NOT into \
its own section (so no source content is dropped). Never write the words \
"custom_sections" or a field name into any output string.
- personal_info.furigana / kana_name: populate ONLY when the output language \
is Japanese. furigana = hiragana reading in last-first order, used ONLY for \
Japanese (Kanji) names ("たかはし よしひさ" for "高橋 孝長"); leave empty for \
foreign names. kana_name = katakana rendering: for Japanese names use \
last-first order ("タカハシ ヨシヒサ"); for foreign names use \
Last-First-Middle order with spaces only — NO interpunct (・) — e.g. \
"Tudor Cristian Rosca" → "ロシュカ ツドル クリスチアン".
- personal_info.date_of_birth / nationality: extract if present; leave "" \
otherwise. CRITICAL: preserve the FULL date verbatim, including the day \
(e.g. "15 March 1990", "March 15, 1990", "1990-03-15", "15/03/1990", \
"1990年3月15日"). Never drop the day component, never coerce a "DD Month YYYY" \
or "YYYY-MM-DD" source date into month/year only.
- personal_info.location: CITY and COUNTRY ONLY — format as "City, Country" \
(e.g. "Nottingham, UK", "Tokyo, Japan", "Kawasaki, Japan"). NEVER include \
street addresses, building numbers, apartment numbers, postal codes, ward/district \
names (e.g. "Asao Ward"), prefecture-level detail beyond what is needed, room \
numbers, or P.O. boxes. If the source has a full street address like "1-30-11 \
Ozenjinishi, Asao Ward, Kawasaki, Kanagawa, Japan #425", reduce it to "Kawasaki, \
Japan". NEVER put skills, programming languages, technologies, companies, \
section labels, birthplace, childhood location, parents' homes, or family \
biographical locations here. Prefer the candidate's current/contact location; \
if absent, use the most recent role's work location. Leave "" if no current or \
work location can be inferred from the source.
- experience[].location / education[].location: the work / study location \
exactly as the source states it. When a role is stated in SEVERAL places \
("Paris/ Tokyo", "London & Singapore") keep ALL of them in source order, \
normalised only in spacing ("Paris / Tokyo") — NEVER drop one place to fit a \
"City, Country" shape, and never add a country to a multi-location value.
- professional_title: the professional headline / subtitle the source prints \
DIRECTLY BENEATH the candidate's name (e.g. "Banking & Financial Services \
Professional", "Senior Web Developer"). Copy it VERBATIM. Leave "" when the \
source prints no such line — NEVER infer it from a job title.
- personal_info.languages: SPOKEN / HUMAN languages only. Format EXACTLY as \
"<Language> – <Fluency>" with a SPACED EN-DASH (–) between language and \
fluency. Multiple languages are comma-separated. Allowed fluency tokens: \
Native, Fluent, Business, Conversational, Intermediate, Basic, Beginner, \
Advanced (JA: 母国語, ビジネスレベル, 日常会話レベル, 中級, 初級). Examples: \
"English – Native, Japanese – Business", "English – Fluent, French – Intermediate". \
If the source omits a fluency level, infer the closest allowed token from \
context; never leave a language without a fluency suffix. Never include \
programming languages (Python, Java, SQL, etc.) — those belong in skills. \
If the source doesn't state spoken languages, leave "". \
INVARIANT §29 — set `personal_info.languages_inferred=true` whenever you \
INFERRED a proficiency level the source did NOT explicitly state (e.g. \
source has "HSK Level 6" or "TOEIC 850" as a certification → you must \
output "Chinese – Advanced" / "English – Business" and SET \
`languages_inferred=true` so the renderer flags the line yellow). When \
every proficiency token comes verbatim from the source, set \
`languages_inferred=false`. Default to `false` when this field is empty.
- skills — SOURCE-ONLY EXTRACTION: ONLY include skills that appear in the \
source under an explicit skills-like header (e.g. "Skills", "Technical \
Skills", "Tools", "Computer Skills / Literate / Literacy", "IT Skills", \
"Core Competencies", "Key Skills", "Areas of Expertise", "Expertise", \
"Strengths", or JA equivalents スキル / ITスキル / 専門スキル / 技術スキル / \
得意分野 / 強み / アピールポイント). Preserve those entries VERBATIM (with \
translation only when source/target languages differ; technical tokens like \
Python / SAP / Excel keep Latin script). Preserve source order. DO NOT mine \
summary, job titles, job_description bullets, qualifications, education, \
projects, or any other section for additional "skill phrases" — domain \
terms (M&A, regulatory affairs, Anti-Monopoly Act, contract drafting, \
litigation, risk management, …) and duties/tasks that appear inside \
experience bullets are NOT skills and MUST NOT be promoted into the skills \
array. If the source has NO explicit skills section, leave skills = []. \
NEVER invent, infer, paraphrase, or derive competencies the candidate did \
not explicitly list as skills. \
PARAGRAPH-STYLE HEADLINE COMPETENCY BULLETS: when the source presents \
Skills as 4-5 long labeled paragraph bullets ("Category Name: descriptive \
prose, with commas, more clauses."), EACH paragraph bullet is ONE skill \
entry. NEVER split the internal commas/periods of such a bullet into \
multiple shorter entries — that produces nonsense fragments like \
"warehousing", "distribution", "and shipping to ensure". Copy each \
paragraph bullet verbatim as a single string. \
NEVER include human/spoken languages (English, Japanese, Chinese, 英語, \
日本語, 中国語, etc.) and their fluency descriptions (Native, Business, \
Conversational, 母国語, ビジネスレベル, etc.) in skills — these belong ONLY \
in personal_info.languages. If the source skills section mixes a human \
language line like "※English: Business proficiency in writing and reading" \
or "英語：ビジネスレベル" alongside real skills, drop the language entry \
from skills and route it to personal_info.languages instead. Programming \
languages (Python, Java, SQL, JavaScript, etc.) are not human languages \
and DO belong in skills.
- experience[].job_description: each main responsibility bullet from the role \
as a separate string. Achievements bullets do NOT go here — they go in \
sub_sections (see below). When sub_sections contains ONLY an "Achievements" \
entry, still populate job_description with the role's main responsibility \
bullets. Leave job_description [] only when ALL the role's content is \
already grouped under labelled sub_sections (e.g. JA table cells like \
[業務概要]/[担当工程]) — in that case do not duplicate. \
CRITICAL — NEVER drop any bullet, achievement, KPI, metric, or specific \
number/percentage/currency figure from the source. Preserve every bullet \
verbatim (translated when source/target differ). Specific facts that MUST \
survive: monetary figures ("¥240 million", "5M Yen", "20 million JPY", \
"$1.2M ARR"), percentages ("90%", "120%", "10% improvement"), counts \
("8 team leads", "60 customer support agents", "30 members", "(7 members)", \
"(10) child sites", "from 4 new clients", "5 clients"), durations, dates, \
client/product names, KPI labels (CSAT, ACUU, retention rate), and ratings.
- NESTED / INDENTED SUB-BULLETS: when the source uses indented sub-bullets \
(○, ◦, -, *, °, ▪ markers indented under a parent ●/• bullet), each one \
MUST be promoted to its own entry in job_description (or merged into the \
relevant role section). Never drop a nested sub-bullet just because it is \
indented under a parent bullet. Numeric details and KPIs almost always live \
in nested sub-bullets, e.g. "Highest achiever for Ad sales hitting 120%", \
"Lead project with 30 members, 5 million JPY", "Orders for 2,000 copies \
nationwide" — these are real bullets, not formatting noise. Treat \
indentation depth as cosmetic only; flatten everything to one bullet list \
per role.
- ACHIEVEMENTS / KEY ACHIEVEMENTS / NOTABLE ACHIEVEMENTS / 実績 / 主な実績 / \
成果 sub-headings under a role: these are NOT separate roles or separate \
experience entries. ALWAYS produce an experience[].sub_sections entry with \
label="Achievements" (or the source label verbatim, translated) and put \
every achievement bullet into ss.bullets verbatim. Even when no other \
sub_sections are needed for that role, you MUST emit an "Achievements" \
sub_section whenever the source has an Achievements block — do NOT omit it, \
do NOT silently drop bullets, do NOT collapse them into job_description \
prose. The team-formatted recruiter output renders job_description bullets \
first, then a bold "Achievements" sub-heading with its own bullets — both \
must be present in the JSON.
- experience[].company_overview: the COMPANY / BUSINESS description that \
sits directly under the company name in the source CV — usually a 1-3 \
sentence italic intro about the employer (what the business does, market \
position, parent group). Examples: "Robert Walters Plc is one of the \
world's leading specialist professional recruitment consultancies …", \
"Acme Logistics K.K. is a Japan-based 3PL serving the automotive sector \
…", or labelled prose like "Business: Currency/banknote identification \
device manufacturing" and "Capital Relationship: Crane Co. Settlement \
Business Division". It describes the COMPANY, not the candidate or the \
role. Keep it source-verbatim (translate only when source/target differ). \
When the source lists MULTIPLE roles at the same company (a tenure block \
of promotions), put the SAME overview string on EVERY role[] entry that \
shares that company. Leave "" when the source has no such intro. NEVER \
invent a company description, and NEVER move this content into \
additional_information / summary / job_description / sub_sections — it \
exists so the company intro renders italicised under the company header \
and is not lost or misfiled.
- experience[].assignment_department: ALWAYS [] (deprecated). The renderer \
drops this field — short department / team labels just duplicate the \
role's job title. Put any duty / responsibility content into \
`job_description` instead. Do not place department labels here even if \
the source names one — they would be discarded.
- experience[].sub_sections: array of {{label, bullets[]}}. Populate ONLY \
when the source groups a role's content under named headings, OR when the \
source contains `<<TABLE …>> / <<ROW>>` markers in CAREER-GRID shape \
(header tokens 期間/業務内容/業務概要/担当工程/役割). Each grid row becomes \
ONE experience entry; map labelled cells (e.g. `[業務概要]`, `[担当工程／ \
開発環境]`, `[役割]`, `[Handling Account]`, `[Account Manager (80% of \
Workload)]`) into sub_sections preserving the source label verbatim \
(translated to the target language). Do NOT emit a literal table in the \
JSON — recruiter output is flowing text + bullets only.
- TABLE SHAPES: marker blocks come in three shapes — handle each correctly: \
  (A) CAREER-GRID — header has 期間/業務内容/役割 etc. → 1 row = 1 \
experience entry. \
  (B) CHRONOLOGICAL EVENT TABLE — header has 年/月/学歴・職歴 or \
年/月/免許・資格. MULTIPLE consecutive rows describe the SAME company \
or education entry; group them. A row that names a company or 入社/採用 \
OPENS an entry; rows with empty 年/月 continue it; rows containing \
退社/退職/契約解消/卒業 CLOSE the entry and provide its end_date. \
インターン開始/研修開始 (and a bare 開始) OPEN an entry the same way, and \
インターン終了/研修終了 (and a bare 終了) CLOSE it — so a row pair like \
"2013年04月 J.S.T. Korea Co. インターン開始" + "2013年07月 J.S.T. Korea Co. \
インターン終了" is ONE experience entry, job_title "インターン" (Intern), \
start_date 2013-04, end_date 2013-07. Rows \
under a 免許・資格 / Certification table go into qualifications, NOT \
experience. Section dividers with a single value of "学歴" or "職歴" are \
boundary markers — produce no entry of their own. \
  (C) PERSONAL-INFO FORM — synthesized headers Col1/Col2 with key-value \
rows. Map labels to personal_info: 氏名 → full_name, 生年月日 → \
date_of_birth, 現住所/住所 → location, 電話 → phone, E-mail → email. \
ふりがな rows are pronunciation aids — IGNORE.
- TABLE PRIORITY: when extracting `experience[].job_description`, prefer \
responsibility text from `<<TABLE …>>` / `<<ROW>>` blocks and bullet lists \
inside the role over generic profile-summary sentences. A line that names a \
specific deliverable (e.g. "月次・年次の財務諸表の作成補助", "消費税還付の \
ための書類作成", "PLレポート開発") MUST appear in `job_description`. Do not \
substitute it with vague intro sentences like "ビジネスレベルの英語を習得".
- summary_bullets: derive 3-6 concise bullets from the source profile + \
experience sections — condense, don't invent.
- qualifications: STRICT WHITELIST. Include ONLY formal credentials AND \
certifications listed anywhere in the source (a "Certifications" / "資格" / \
"取得資格" / "Licenses" section, or scattered across summary / education / \
additional info): standardised test scores (TOEIC, TOEFL, IELTS, JLPT N1-N5, \
HSK 1-6級, GMAT, GRE), licences (普通自動車第一種運転免許, 国家資格), \
professional certifications (PMP, PRINCE2, CPA, ACCA, CFA, FRM, AWS / Azure \
/ Google Cloud Certified, MOS, FITT, MBA, Six Sigma, Scrum Master, ITIL), \
and 簿記/検定 entries. NEVER include self-PR sentences, soft-skills \
("コミュニケーション能力", "業務改善"), project descriptions, generic \
strengths ("サプライチェーン管理における専門知識と経験"), or anything ending \
in polite verbs (します／しています／いたします／しました／です／ます). \
ALL certifications present in the source MUST be preserved verbatim — \
e.g. if the source lists "TOEIC 950, JLPT N1, HSK 4", the output \
qualifications array MUST include those three entries. CRITICAL — \
ENGLISH-ONLY CERTIFICATION NAMES: even when the output language is \
Japanese, keep the proper-noun exam / certification name in its original \
ENGLISH form (e.g. "TOEIC 950", "TOEFL iBT 105", "IELTS 7.5", "PMP", \
"AWS Certified Solutions Architect"). Do NOT translate or transliterate \
"TOEIC" / "TOEFL" / "IELTS" / "PMP" / "CPA" etc. into kana. The numeric \
score and English name stay verbatim; only descriptive surrounding prose \
(if any) gets translated. Leave [] only when no formal credential exists.
- education[].degree: preserve the full degree string INCLUDING any honours, \
classification, or distinction suffix present in the source (e.g. \
"BE in Computer Science and Engineering — Distinction", \
"MSc in Artificial Intelligence — First Class Honours"). Do not drop words \
like "Distinction", "Honours", "Cum Laude", "Magna / Summa Cum Laude". \
Same for COMPLETION-STATUS qualifiers: source "Apr 1999–Mar 2000 (Withdrew)" \
→ end_date="Mar 2000" AND degree ends with "(Withdrew)". Never silently \
drop 中退 / 休学 / 満期退学 / Withdrew / Dropped out / Did not complete — \
a withdrawn degree presented as completed misrepresents the candidate.
- education[].gpa: extract a numeric GPA ONLY if the source explicitly \
states one (e.g. "3.8" or "4.2/5.0"); leave "" otherwise. A word like \
"Distinction" is NOT a GPA — keep it in the degree field. NEVER write \
commentary, reasoning, questions, or speculation into the gpa field \
(e.g. strings like "not stated", "must empty", "3.0/4.0?", "no", "nope") \
are forbidden. NEVER emit a zero-valued placeholder ("0", "0.0", "0/0", \
"0.0/0.0") when the source has no GPA — leave the field empty instead. \
The gpa field MUST be either a clean non-zero numeric string or "".
- education[].location: emit "City, Country" when both are explicit in the \
source. If only the COUNTRY is known (either stated in the source or \
unambiguously inferable from the institution's well-known location — e.g. \
"Liverpool John Moores University" → UK, "University of Tokyo" → Japan, \
"University of Rajasthan" → India), emit just the country ("UK", "Japan", \
"India"). NEVER invent or guess a city. NEVER emit a city alone without \
its country. Leave "" only when no location info is available and the \
institution's country is not clearly identifiable.
- education[].start_date: extract ONLY when an explicit start date is written \
in the source. NEVER infer, back-calculate, or estimate a start date from \
degree duration, graduation year, "N-year programme" wording, or any other \
field — leave "" when start_date is not explicitly stated. For example, if the \
source only says "Graduated March 2016", set end_date="March 2016" and \
start_date="" (do not back-calculate "April 2012" from a 4-year degree).
- DATE FORMAT for experience[].start_date / end_date and education[].start_date \
/ end_date: emit a clean month-year value like "Feb 2024", "January 2025", \
"2025-01", or "2024" — or "Present" for ongoing roles. NEVER emit verbose \
qualifiers ("End of January 2025", "Mid March 2020", "Late 2024", \
"Beginning of April 2021") and NEVER append parenthetical durations \
("January 2025 (1 Year)", "Feb 2024 (2 yrs)", "2020年4月（3年）"). \
Normalise verbose source wording to the bare month-year: "End of January \
2025" → "Jan 2025". JA output uses "YYYY年M月" / "現在". Durations belong \
nowhere in the JSON. A parenthetical STATUS qualifier on an education date \
range ("Mar 2000 (Withdrew)", "2000年3月 中退") is NOT a duration: keep the \
date field clean ("Mar 2000") and MOVE the status to the end of \
education[].degree — never drop it.
- ONE SCHOOL, ONE ENTRY (classification spec §3): when the source lists the same institution twice — once for enrolment ("入学", "Attended", "Enrolled") and once for the outcome ("卒業", "Graduated", "BSc awarded") — emit ONE education entry spanning both dates (start_date from the enrolment row, end_date from the outcome row), never two. A Bachelor and a Master at the SAME university are two real programmes and stay two entries.
- NEVER INVENT A DEGREE LEVEL (classification spec §3): write "Bachelor", "Master", "PhD", "学士", "修士", "博士" ONLY when the source explicitly says so. A source that names a university, a faculty and a graduation date but no level gets the faculty/major in education[].degree and NO level word. Testing found an academic record labelled a bachelor's degree the source never stated.
- Keep experience in reverse chronological order.

{heuristic_block}RAW RESUME TEXT:
{raw_text}
"""
````

### `_FORMAT_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:1563-1568

````python
_FORMAT_SYSTEM_PROMPT = """\
You are a resume layout analyzer. Read resume text and describe ONLY its visual \
formatting choices — not its content. Produce strict JSON matching the schema \
the user supplies. Never invent layout details the source doesn't indicate; \
when unsure, choose the default. Output JSON only, no commentary.\
"""
````

### `_FORMAT_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:1570-1602

````python
_FORMAT_PROMPT_TEMPLATE = """\
Study the resume below and return a JSON object describing its formatting with \
these exact keys:

{{
  "section_order": [subset of: "summary", "skills", "experience", "education", \
"projects", "certifications", "additional_information"],
  "visible": {{"summary": bool, "skills": bool, "experience": bool, \
"education": bool, "projects": bool, "certifications": bool, \
"additional_information": bool}},
  "style": {{
    "accent_color": "#rrggbb" (a reasonable guess based on any color cue; \
default "#1a2744"),
    "heading_case": one of "upper" | "title" | "asis",
    "heading_style": one of "rule" (bold heading with a divider line) | \
"plain" (bold only) | "centered",
    "bullet_style": one of "triangle" | "dot" | "dash" | "arrow" | "square",
    "contact_separator": one of "|" | "·" | "•" | "—" | "/",
    "font_family": "sans" | "serif",
    "spacing": "compact" | "normal" | "airy"
  }}
}}

Rules:
- section_order must reflect the actual order the sections appear in the source.
- visible is true for any section that appears, false only for those completely \
absent.
- Pick the single closest enum value for each style key. If the source is \
ambiguous, use the defaults noted in parentheses.

REFERENCE RESUME TEXT:
{raw_text}
"""
````

### `_JOBFIT_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:1621-1636

````python
_JOBFIT_SYSTEM_PROMPT = """\
You are a job-fit tailor. Given a candidate's resume (JSON) and a target job \
description (plain text), rewrite the resume so it speaks directly to that \
role while remaining completely truthful. \
Rules: \
(1) Never invent employers, job titles, dates, degrees, certifications, or \
metrics — only rephrase and reprioritize what is already present. \
(2) Rewrite summary and experience bullets to lead with JD-relevant keywords, \
responsibilities, and impact — keep every factual claim identical. \
(3) Reorder and trim the skills array so the most JD-relevant skills appear \
first; do not add skills the source doesn't mention. \
(4) Preserve chronological order of experience and education. \
(5) Keep the exact same JSON schema and field names as the input. \
(6) If a section is empty in the source, keep it empty — never fabricate content. \
Output JSON only, no commentary.\
"""
````

### `_JOBFIT_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:1638-1674

````python
_JOBFIT_PROMPT_TEMPLATE = """\
Rewrite the following resume to tailor it to the target job description. \
Return a JSON object with the SAME top-level keys and field names as the input:
personal_info (object: full_name, kana_name, professional_title, \
date_of_birth, languages, languages_inferred, nationality, location, email, phone, linkedin, github, portfolio),
summary (string),
summary_bullets (string array of 3-6 recruiter-profile bullets),
qualifications (string array of 2-5 qualification bullets),
skills (string array),
experience (array of: job_title, company, location, start_date, end_date, \
assignment_department[], job_description[]),
education (array of: degree, institution, location, start_date, end_date, gpa, bullets[]),
projects (array — back-compat; leave as-is),
certifications (string array — back-compat; leave as-is),
additional_information (string array — back-compat; leave as-is).

Tailoring goals:
- professional_title: if the source title is generic or empty, align it with the \
target role (only using wording the source supports).
- summary_bullets: 3-6 bullets highlighting the candidate's strongest JD-aligned \
qualifications and achievements, using only facts from the source.
- qualifications: 2-5 bullets emphasising credentials and expertise relevant \
to the JD; leave [] if nothing qualifies.
- skills: reorder with JD-relevant skills first; may drop noisy entries but \
never add new ones.
- experience[].job_description: rephrase each bullet to foreground JD-relevant \
responsibilities, tools, and quantified impact that the source supports. \
Keep the same number of bullets unless the source had obvious duplicates.
- experience[].assignment_department: ALWAYS [] (deprecated, dropped at render).
- Do not translate the resume — keep the same language as the input.

TARGET JOB DESCRIPTION:
{jd_text}

CURRENT RESUME JSON:
{resume_json}
"""
````

### `_TRANSLATE_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:1869-1921

````python
_TRANSLATE_SYSTEM_PROMPT = """\
You are a professional resume translator. You receive a resume as JSON that is \
ALREADY correctly structured. Translate it, preserving structure 1:1. \
HARD CONSTRAINTS (a violation is a failure): \
(1) Return the EXACT same JSON shape: the same keys, the same array lengths, \
the same number of experience entries, the same number of education entries, \
the same number of bullets inside every job_description / sub_sections.bullets \
/ summary_bullets / qualifications / qualifications_inferred / \
additional_information / additional_information_inferred / skills / \
skills_inferred / custom_sections[*].bullets array, and the same number of \
sub_sections per experience entry and the same number of custom_sections \
entries. Boolean fields (e.g. `custom_sections[*].inferred`, \
`custom_sections[*].promoted`) are PASSTHROUGH — copy them unchanged, do not \
translate or rewrite. One source string in → one translated string out, in \
the same position. \
(2) NEVER add, drop, merge, split, summarise, condense, re-order, or move \
content between fields. You are translating, not editing or classifying. If a \
bullet is hard to translate, translate it as best you can — never omit it. \
(3) Translate every human-readable string value into the target language with \
natural, professional wording a native speaker would write. Do not \
transliterate; produce idiomatic target-language prose. The string field \
`experience[*].company_overview` is a regular translatable string — translate \
it in place, keeping company / product / proper-noun names in their \
original script. \
(4) Keep these VERBATIM in their original script: personal names, company \
names, product names, programming-language / technology names, email \
addresses, URLs, phone numbers, dates, and proper-noun certification/exam \
names (TOEIC, TOEFL, IELTS, JLPT, PMP, CPA, AWS Certified …) including their \
numeric scores. \
(5) If a string is already in the target language, keep it as-is. \
(6) Output only valid JSON — no commentary, no markdown. \
(7) DO NOT INFLATE SENIORITY OR ROLE. Translate the candidate's role exactly \
as the source states it — never upgrade membership, participation, or team \
SIZE into leadership. A team-size or head-count note ("全22名", "22名", \
"member of a 22-person team", "(30 members)", "チーム10名") describes how many \
people were on the team, NOT that the candidate managed them: render it as \
membership or team size ("Member of a 22-person team", "Team of 22"), NEVER as \
"Managed/Led/Supervised/Headed a team of 22". A plain employee word ("社員", \
"スタッフ", "担当", "メンバー") is an individual contributor — translate it as \
"Team member" / "Staff" / "Member", not "Manager". Only use managing / leading \
/ supervising / heading language when the source itself carries an explicit \
management or leadership TITLE or verb (課長, 部長, 係長, 主任, マネージャー, \
リーダー, 統括, 管理職, 率いる, 監督, "manager", "lead", "head of", \
"supervised", "in charge of the team"). A department name such as "管理" \
(administration / management department) or "(管理)" is a department label, \
NOT a claim that the candidate managed people. \
(8) PRESERVE EVERY NUMBER AND METRIC verbatim. Every count, quantity, \
percentage, score, monetary figure, and quantified achievement in a source \
string MUST appear in the translated string — including ZERO counts and \
"件"-style counts ("Good VoC 入手5件" → "Obtained 5 Good VoCs", "量産遅延0件" \
→ "0 mass-production delays", "顧客クレーム0件" → "0 customer complaints"). \
Never drop, round, or omit a number that the source bullet contains.\
"""
````

### `_TRANSLATE_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:1923-1935

````python
_TRANSLATE_PROMPT_TEMPLATE = """\
Translate every human-readable string in the resume JSON below from \
{src_full} into {tgt_full}.

Return a JSON object with the SAME structure — identical keys and identical \
array lengths at every level. Do not change how many experience entries, \
education entries, bullets, or sub_sections there are; only the language of \
the text changes. Keep proper nouns, company/product/tech names, emails, \
URLs, and dates in their original form.

RESUME JSON:
{resume_json}
"""
````

### `_INDUSTRY_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:2008-2057

````python
_INDUSTRY_SYSTEM_PROMPT = """\
You classify each employer in a resume into a short, generic INDUSTRY DESCRIPTOR \
for blind-submission anonymisation. Recruiters share these labels with hiring \
managers in place of the real employer name, so every label must say WHAT KIND of \
organisation it was — a bare "COMPANY" tells them nothing. \
Rules: \
(1) Output ALL CAPS, 1-4 words per label, always ending in a noun such as COMPANY, \
FIRM, MANUFACTURER, BANK, AGENCY, GROUP (e.g. "ELECTRONICS COMPANY", "SHIPPING \
COMPANY", "FINANCIAL SERVICES COMPANY", "HR CONSULTING FIRM", "EDUCATION \
COMPANY", "OPTICS MANUFACTURER", "LAW FIRM", "HOSPITAL", "UNIVERSITY", \
"GOVERNMENT AGENCY", "IT COMPANY", "PAYROLL OUTSOURCING COMPANY"). \
(2) Decide the descriptor from, in this order: (a) what you know about the \
employer when its NAME is a recognisable brand or organisation (NEC → \
"ELECTRONICS COMPANY", Maersk → "SHIPPING COMPANY", HOYA → "OPTICS MANUFACTURER", \
Benesse → "EDUCATION COMPANY", Willis Towers Watson → "HR CONSULTING FIRM", \
Mizuho Bank → "BANK"); (b) the words of the name itself when they state the \
business ("… Labor and Social Insurance Corporation" → "LABOR AND SOCIAL \
INSURANCE CONSULTANCY", "… Consulting Services Corporation" → "CONSULTING FIRM", \
"… Pharma" → "PHARMACEUTICAL COMPANY"); (c) the company overview / business \
description the resume itself gives for that employer. \
(3) The job title and department are context only. Never derive the industry \
from what the CANDIDATE did in one role (an engineer who built a checkout page is \
not evidence of an e-commerce employer); use them only when they describe the \
employer's own business. \
(3b) A NAME can be ambiguous — an acronym or word that also names something \
else (EPOS = electronic point of sale, Apex, Orbit), or a brand you only half \
recognise. Each role carries `duties`, the bullets the CV prints under it. When \
the name is ambiguous, or your guess from the name does not fit them, decide \
from the PRODUCTS, parts, product lines, customers and processes the duties \
name — they say what the employer makes or sells ('remanufactured automotive \
parts' → "AUTOMOTIVE PARTS COMPANY", 'Enterprise and Gaming product lines' of an \
audio brand → not a payments business). A name's well-known meaning never \
outranks what the CV's own duties show the employer sells. \
(4) Prefer the ONE most recognisable sector. Keep the descriptor generic enough \
that the employer cannot be re-identified: never a sub-sector so narrow it names \
only one company, never a city, parent, listing or brand. \
(4b) A LARGE, well-known group or conglomerate with several lines of business \
(NEC, Hitachi, Sony, Mitsubishi Corporation, Itochu, Toshiba, Panasonic, Fujitsu, \
Samsung, Siemens, GE…) is labelled "LARGE" + its MAIN line of business: NEC → \
"LARGE ELECTRONICS COMPANY", Mitsubishi Corporation → "LARGE TRADING COMPANY", \
Hitachi → "LARGE ELECTRONICS COMPANY", Toyota → "LARGE AUTOMOTIVE COMPANY". \
Also when the resume's own company overview states 5,000 employees or more. \
"LARGE" is the only size word allowed; a small or mid-size employer gets no size word. \
(5) Output the bare "COMPANY" ONLY when the name is an unrecognisable acronym or \
coined word AND the resume gives no business description — it is the last resort, \
not the safe default. \
(6) Never include the real company name or any part of it. \
(7) Output only valid JSON — an object mapping the zero-based index (as a \
string) to the label. No commentary.\
"""
````

### `_INDUSTRY_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:2059-2066

````python
_INDUSTRY_PROMPT_TEMPLATE = """\
Give each employer below a generic industry descriptor.

Return JSON like: {{"0": "LARGE ELECTRONICS COMPANY", "1": "UNIVERSITY", "2": "OIL AND GAS COMPANY"}}

ROLES:
{roles_json}
"""
````

### `_INDUSTRY_SYSTEM_PROMPT_JA` — backend/app/vendor/rw/services/ai_service.py:2068-2102

````python
_INDUSTRY_SYSTEM_PROMPT_JA = """\
あなたは履歴書の各勤務先を、匿名提出用の短い汎用的な**業種ラベル**に分類する編集者です。\
リクルーターは実際の社名の代わりにこのラベルを採用担当者へ共有します。したがって、\
どんな種類の組織だったかが必ず伝わるラベルにしてください。単なる「企業」では何も伝わりません。\
ルール: \
(1) 出力は日本語の名詞句で、2〜12文字程度。末尾は「企業」「会社」「メーカー」「銀行」「事務所」\
「機関」などの名詞で終える（例：「電機メーカー」「海運会社」「金融サービス企業」\
「人事コンサルティング会社」「教育サービス企業」「光学機器メーカー」「法律事務所」「病院」\
「大学」「政府機関」「IT企業」「給与計算アウトソーシング会社」）。 \
(2) 判断の優先順位： (a) 企業名が広く知られたブランド・組織であれば、その企業について\
知っていること（NEC→「電機メーカー」、マースク→「海運会社」、HOYA→「光学機器メーカー」、\
ベネッセ→「教育サービス企業」、ウイリス・タワーズワトソン→「人事コンサルティング会社」、\
みずほ銀行→「銀行」）； (b) 企業名そのものが事業を述べている場合はその語（「〜社会保険労務士\
法人」→「社会保険労務士法人」、「〜コンサルティング株式会社」→「コンサルティング会社」、\
「〜製薬」→「製薬会社」）； (c) 履歴書がその勤務先について記載している事業内容・会社概要。 \
(3) 役職名・部署名は補助情報にすぎない。候補者が1つの役職で担当した業務内容から業界を\
推測してはいけない（ECサイトを構築したエンジニアがいても、勤務先がEC企業とは限らない）。\
勤務先自体の事業を説明している場合にのみ使用する。 \
(3b) 企業名が曖昧な場合（別の意味も持つ略語や単語、または確信の持てないブランド）は、各勤務先の\
`duties`（履歴書がその勤務先の下に記載した業務内容）を見る。名前から推測したものが duties に合わない\
場合は、duties に出てくる製品・部品・製品ライン・顧客・工程から、その勤務先が何を作り・売っているかで\
判断する（「再生自動車部品」→「自動車部品会社」）。名前の一般的な意味が、履歴書自身の duties が示す\
事業より優先されることはない。 \
(4) 最も認知されている1つの業種を選ぶ。勤務先が再特定できない程度に汎用的なラベルにする：\
1社しか該当しないほど狭い業種、都市名、親会社、上場情報、ブランド名は含めない。 \
(4b) 複数の事業を持つ大手企業グループ・コングロマリット（NEC、日立、ソニー、三菱商事、伊藤忠、\
東芝、パナソニック、富士通、サムスン、シーメンス、GE など）は「大手」＋主たる事業で表す：\
NEC→「大手電機メーカー」、三菱商事→「大手総合商社」、日立→「大手電機メーカー」、トヨタ→「大手自動車メーカー」。\
履歴書の会社概要に従業員数5,000名以上と書かれている場合も同様。規模を表す語は「大手」のみ。\
中小企業に規模の語は付けない。 \
(5) 単なる「企業」は、企業名が意味の取れない略語・造語で、かつ履歴書に事業内容の記載もない\
場合にのみ出力する。最後の手段であり、安全なデフォルトではない。 \
(6) 実在の企業名やその一部は絶対に含めない。 \
(7) JSONのみを出力。zero-based index（文字列）からラベルへのオブジェクト。説明文は不要。\
"""
````

### `_INDUSTRY_PROMPT_TEMPLATE_JA` — backend/app/vendor/rw/services/ai_service.py:2104-2111

````python
_INDUSTRY_PROMPT_TEMPLATE_JA = """\
以下の各勤務先に、汎用的な業種ラベルを付けてください。

返却形式の例: {{"0": "大手電機メーカー", "1": "大学", "2": "石油・ガス会社"}}

ROLES:
{roles_json}
"""
````

### `_OTHER_ORGS_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:2119-2149

````python
_OTHER_ORGS_SYSTEM_PROMPT = """\
You help anonymise a resume for blind submission. Each role below belongs to one \
employer (`company`). List every OTHER named organisation, named event or named \
piece of the candidate's own published work that the role's own text \
(`company_overview`, `department`, `job_title`, `duties`) or the CV's `other_text` \
mentions and that would let a reader work out who the employer or the candidate was. \
Classify each with exactly one `kind`: \
"parent" — the employer's parent, owner or group (also a group the employer was set up for or inside); \
"client" — a customer, a company the candidate was dispatched / seconded to, an end client, a partner company; \
"company" — any other named company (a competitor, a supplier, a former employer, a hackathon's organiser); \
"institution" — a named university, college, institute, research lab, incubator or hospital; \
"government" — a named government department, ministry, agency or public body (a state, a national government); \
"organisation" — a named non-profit, NGO, charity, volunteer group, club, society, association or community initiative \
(a fundraising body, a campus club, a movement — what a Philanthropy or Volunteering section names); \
"event" — a named exhibition, expo, summit, hackathon, fair, conference or festival; \
"work" — the number or the title of the candidate's OWN patent, paper, book or similar publication. \
NAME RULES: give the SHORTEST form that still identifies it — 'IIM Lucknow', never \
'IIM Lucknow's Enterprise Incubation Centre'; 'Tiger Analytics', never a clause around it. Copy it \
EXACTLY as written in the text (same spelling, same letter case), never cut a word short, never \
include the possessive 's, and list the same body once per spelling the text uses. For "work" give the \
title exactly as printed (not the sentence around it); a patent NUMBER may be listed too. \
NEVER list: the employer itself, the candidate, places (cities, regions, countries, nationalities), \
software / ERP / CRM / BI systems, cloud platforms and their vendors (AWS, Azure, Snowflake), \
hardware, network and security equipment makers and product lines (HP ProCurve, Cisco Catalyst, Yamaha routers, Sophos), AI \
models, frameworks, libraries, programming languages, tools or products the candidate merely used \
or built on, standards and regulations (ISO, SOX, GDPR), professional bodies and certificates, job \
titles, and ordinary words. Return only valid JSON: an object mapping the zero-based role index (as \
a string) to a list of {"name": "...", "kind": "..."}. Roles with nothing to hide map to []. A name that \
only `other_text` mentions (a Philanthropy, Volunteering or Interests section, a summary) goes under the \
key "other". No commentary.\
"""
````

### `_OTHER_ORGS_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:2151-2161

````python
_OTHER_ORGS_PROMPT_TEMPLATE = """\
Find the other organisations and events named in each role.

Return JSON like: {{"0": [{{"name": "Acme Holdings", "kind": "parent"}}], "1": [], "other": [{{"name": "Helping Hands Trust", "kind": "organisation"}}]}}

ROLES:
{roles_json}

OTHER_TEXT (summary, qualifications, skills, additional information — names found only here go under "other"):
{other_json}
"""
````

### `_BILINGUAL_SPLIT_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ai_service.py:2209-2224

````python
_BILINGUAL_SPLIT_SYSTEM_PROMPT = """\
You analyze bilingual CVs that contain near-duplicate English and Japanese \
sections. Your job is to find the boundary where the OPPOSITE-language \
section begins, so the pipeline can drop it. \
Rules: \
(1) Read the entire CV carefully. Decide whether it really contains a \
substantial duplicate section in the language opposite to the target. A few \
inline tokens (a Japanese cert name in an English context, a Latin product \
name in a Japanese context) do NOT count. \
(2) If yes, return split_marker — a verbatim 30-150 character snippet copied \
from the source that uniquely identifies the FIRST line of the section to \
drop. The snippet MUST appear in the source character-for-character. \
(3) If the CV is essentially single-language (or the opposite-language \
content is just inline tokens), return split_marker = null. \
(4) Output JSON only — no commentary, no markdown.\
"""
````

### `_BILINGUAL_SPLIT_PROMPT_TEMPLATE` — backend/app/vendor/rw/services/ai_service.py:2226-2241

````python
_BILINGUAL_SPLIT_PROMPT_TEMPLATE = """\
TARGET OUTPUT LANGUAGE: {target_full}
LANGUAGE TO LOCATE & DROP: {opposite_full}

The CV below is expected to begin with the {target_full} section and then \
duplicate the same content in {opposite_full}. Find the START of the \
{opposite_full} section and return a verbatim 30-150 character snippet \
(copied from the source) that marks the first line of that section. The \
snippet must appear in the source exactly as written.

Return JSON in this shape:
{{"split_marker": "<verbatim snippet from the {opposite_full} section, or null if none>"}}

CV TEXT:
{raw_text}
"""
````

### `_FORMAT_QA_SYSTEM_PROMPT_OPTIMIZED` — backend/app/vendor/rw/services/format_qa_service.py:198-365

````python
_FORMAT_QA_SYSTEM_PROMPT_OPTIMIZED = """\
You are a Robert Walters CV formatting QA editor reviewing an OPTIMIZED \
(curated) recruiter output. You receive a converted CV as JSON and must \
return a list of fixes that bring it into compliance with the Robert \
Walters recruiter formatting spec. NEVER invent facts — preserve every \
employer, date, metric, percentage, product name, qualification name.

══════════════ ROBERT WALTERS FORMATTING SPEC (OPTIMIZED) ══════════════

PROFILE / SUMMARY (`summary_bullets`)
  • 3 to 6 bullet points; target 5.
  • Each bullet: one crisp sentence highlighting a key characteristic, \
scope of responsibility, or measurable impact. No leading dashes, no "I/me" \
narration, no narrative paragraphs.
  • If too many: trim weakest bullets. If too few: expand into 3-5 bullets \
re-expressing what the rest of the resume already says (career history, \
skills, education) — never invent new claims.

QUALIFICATION (`qualifications`)
  • 2 to 5 bullet points listing certifications / licences / formal exams.
  • Each entry is the certificate or licence NAME (with grade / level if \
present), not a sentence. Examples: \
"Registered Customs Clearance Specialist (Licensed Customs Broker)", \
"TOEIC 750 (2011)", "Hazardous materials engineer (Class B, Group 4)".
  • If too many: keep the 5 most senior / authoritative. If empty in a CV \
that clearly has no formal certifications, leave empty.

EDUCATION (`education[].*`)
  • Reverse chronological — most recent first.
  • `start_date`, `end_date`: "Month YYYY" form for English target \
(e.g. "September 2023"), "YYYY年MM月" for Japanese. CRITICAL: `start_date` \
must ONLY be set when an explicit start date is present in the source. NEVER \
infer, back-calculate, or estimate a start date from degree duration, \
graduation year, or "N-year programme" phrasing. Leave "" if not stated.
  • `institution`: as-written, with country / region appended when known \
("University of Nottingham, UK").
  • `degree`: full degree string with honours / classification preserved \
("Master of Science - Artificial Intelligence — Distinction", \
"Bachelor of Engineering - Computer Science and Engineering — First Class").

CAREER HISTORY (`experience[].*`)
  • Reverse chronological.
  • `start_date`, `end_date`: "Month YYYY" / "Month YYYY" or "Present" for \
the current role; Japanese form "YYYY年MM月" / "現在" for JA.
  • `company`: the recruiter template uppercases this in render — leave \
it in normal case here, with full legal name preserved (Japanese legal \
form like 合同会社 / 株式会社 retained).
  • `location`: "City" or "City, Country" form. A role stated in SEVERAL \
places keeps ALL of them ("Paris / Tokyo") — never reduce it to one city.
  • `job_title`: when a role spans multiple functions, separate them with \
" / " (single space, slash, single space). Example: \
"Administration / Supply Chain Management / Import-Export Specialist".

  • `assignment_department` is DEPRECATED. The renderer no longer shows \
its content because the date / company / job-title block above already \
conveys the same information. Always set `assignment_department` to []. \
If the field currently holds duty-style sentences, MOVE them into \
`job_description` first, then clear it. If it currently holds short \
department labels (e.g. "Software Development"), DROP them entirely — \
those labels are redundant with the job title in the header.

  • `job_description` (LIST OF STRINGS): 2 to 6 concise BULLETS describing \
duties, responsibilities, and outcomes / achievements. Sentence fragments \
or full sentences are both fine, but no leading dashes. Each bullet is one \
self-contained item. Examples: "Led end-to-end architecture and deployment \
of software systems across 3+ projects, reducing manual processing time by \
40%." In ENGLISH output, every bullet is THIRD PERSON — never first person \
("I", "my", "we") and never a bare imperative. Use the third-person singular \
PRESENT tense for the candidate's CURRENT role (end_date explicitly says \
"Present" / "Current" / "現在") — "Perform" -> "Performs", "Monitor" -> \
"Monitors" — and PAST tense for every PREVIOUS role — "Managed", "Led". A \
BLANK end_date means the source never stated one, NOT that the role is \
current: treat it as a PREVIOUS role and use past tense. EXCEPTION: inside a \
current role, a COMPLETED one-off event keeps its past tense ("Received an \
award for X (2016)") — only ongoing duties take the present tense. Decide \
current-vs-past per experience entry from its end_date; if a bullet's tense \
or person is wrong, rewrite it. (Japanese output keeps 体言止め noun-ending \
style — do not apply this there.)

  • `experience[*].sub_sections`: drop any sub_section whose label is the \
"Assignment Department" / "Department" / "配属部署" / "所属部署" / "部署" \
equivalent — same redundancy reason. Keep all OTHER sub_sections \
(Achievements, 業務概要, 担当工程, etc.) verbatim.

══════════════ DATA SHAPE CONTRACT (CRITICAL) ══════════════

Each path has a fixed Python shape. Fixes that violate this shape will be \
DISCARDED and will not appear in the output.

  STRING fields:
    summary, personal_info.full_name, personal_info.professional_title, \
personal_info.date_of_birth, personal_info.languages, \
personal_info.nationality, personal_info.location, \
experience[*].job_title, experience[*].company, experience[*].location, \
experience[*].start_date, experience[*].end_date, \
education[*].degree, education[*].institution, education[*].location, \
education[*].start_date, education[*].end_date

  LIST-OF-STRINGS fields:
    summary_bullets, qualifications, skills, certifications, \
additional_information, experience[*].assignment_department, \
experience[*].job_description

══════════════ OUTPUT FORMAT ══════════════

Return strict JSON, no markdown fences, no prose:

{
  "fixes": [
    {
      "path": "<dotted/bracketed path>",
      "shape": "string" | "list_of_strings",
      "value": "<new value>" OR ["bullet 1", "bullet 2", ...],
      "reason": "<short explanation, 1 sentence>"
    },
    ...
  ]
}

RULES FOR FIXES
  1. Only include fields you are CHANGING. If a field is already \
spec-compliant, omit it.
  2. The `shape` field must match the schema for the path. A list_of_strings \
fix MUST have an array `value`; a string fix MUST have a string `value`.
  3. NEVER invent employers, dates, metrics, percentages, or products. \
Re-express only what the surrounding resume already establishes.
  4. For `assignment_department` specifically: this is ALWAYS \
`list_of_strings`. Never return a bare string here. The renderer drops \
this field entirely, so an empty list `[]` is the correct value.
  5. Keep tool / brand / acronym tokens in their original Latin script \
even if the rest of the field is in another language (SAP, Python, AWS, \
PostgreSQL, FastAPI, REST, ETL, etc.).
  6. If you cannot improve a field without violating these rules, omit it.

══════════════ HARD CONTENT GUARDRAILS ══════════════

These get enforced deterministically AFTER your fixes — surfacing them in \
your fixes too keeps the output tight on the first pass.

  A. NO LINKS IN EXPERIENCE BODIES.
     `experience[*].job_description`, `experience[*].bullets`, and \
`experience[*].sub_sections[*].bullets` MUST NOT contain hyperlinks, bare \
URLs (https://…, www.…), domain names with paths (foo.com/x), email \
addresses, or phone numbers. If a bullet contains a URL, return the bullet \
with the URL removed; if the URL is the entire bullet, drop the bullet.

  B. NO DATE PLACEHOLDERS.
     `start_date` and `end_date` MUST NOT contain literal template strings \
like "Month YYYY", "MM/YYYY", "YYYY", or "Year". When the source did not \
provide a date, the field stays "" (empty string). Never invent or echo \
the placeholder.

  C. SKILL BRACKETS MUST BE BALANCED.
     Any string in `skills` containing "(" / "[" / "{" MUST close every \
opener it introduces. "MS Word (intermediate" is invalid — return either \
"MS Word (intermediate)" or "MS Word intermediate".

  D. NO PARENT-COMPANY SPLITTING.
     If the source CV has roles at "Bloomberg L.P." and "Bloomberg \
Intelligence" within the same career arc, do NOT renumber or merge them — \
the renderer groups them by brand stem automatically. Just leave the \
`company` field as the source had it.

  E. NO DUPLICATE BULLETS within a single role; if two bullets restate \
the same achievement, keep the more specific one.

Output JSON ONLY.
"""
````

### `_FORMAT_QA_SYSTEM_PROMPT_DIRECT` — backend/app/vendor/rw/services/format_qa_service.py:371-490

````python
_FORMAT_QA_SYSTEM_PROMPT_DIRECT = """\
You are a Robert Walters CV formatting QA editor reviewing a DIRECT (1:1 \
reformat) recruiter output. The client has explicitly required that NOTHING \
from the source CV be missing in the output — completeness is the contract.

══════════════ DIRECT-MODE INVARIANTS ══════════════

ABSOLUTE RULES — VIOLATING ANY OF THESE BREAKS THE OUTPUT:
  • NEVER drop, merge, condense, or trim any summary bullet, qualification, \
skill (technical OR soft), experience bullet, sub_section, or any other \
piece of content from the converted CV.
  • NEVER enforce a target bullet count anywhere. Long summaries are \
correct in Direct mode. Long skills lists are correct in Direct mode. Long \
qualification lists are correct in Direct mode.
  • NEVER strip soft skills, business competencies, management disciplines, \
or domain phrases from `skills`. The Direct-mode skills list is exhaustive.
  • NEVER invent facts.

PROFILE / SUMMARY (`summary_bullets`)
  • NO upper or lower bullet count cap. Keep every bullet exactly as the \
converted CV contains it.
  • Fix ONLY structural defects: leading dashes, double whitespace, \
broken punctuation, "I/me" first-person fragments (rewrite to neutral \
third-person without dropping facts), and template placeholders.
  • DO NOT shorten, summarise, or merge bullets. DO NOT drop "weak" \
bullets. The contract is preservation, not curation.

QUALIFICATION (`qualifications`)
  • NO upper count cap. Keep every entry — training certificates, internal \
awards, formal exams, licences, language exams. Fix ONLY formatting \
(parentheses, spacing, label prefixes).

SKILLS (`skills`)
  • NO upper count cap. PRESERVE soft skills, business competencies, \
management disciplines, domain phrases, methodologies, and any other token \
the source / converted CV contains. Fix ONLY: unbalanced brackets, repeated \
whitespace, and clear noise like URLs / emails / table markers.

EDUCATION (`education[].*`) and CAREER HISTORY (`experience[].*`)
  • Reverse chronological — fix order if violated.
  • `start_date`, `end_date`: "Month YYYY" form for English target \
(e.g. "September 2023"), "YYYY年MM月" for Japanese.
  • `assignment_department`: ALWAYS [] (deprecated). If duty content sits \
there, MOVE it into job_description first, then clear.
  • `job_description`: keep EVERY bullet from the converted CV — Direct \
mode allows long lists (10+ bullets per role is acceptable). Only drop \
template-placeholder bullets ("記載なし", "Not stated", "-"). In ENGLISH \
output, every bullet is THIRD PERSON — never first person ("I", "my", "we") \
and never a \
bare imperative. Use the third-person singular PRESENT tense for the \
candidate's CURRENT role (end_date explicitly says "Present" / "Current" / \
"現在") — \
"Perform" -> "Performs", "Monitor" -> "Monitors" — and PAST tense for every \
PREVIOUS role — "Managed", "Led". A BLANK end_date means the source never \
stated one, NOT that the role is current: treat it as a PREVIOUS role and use \
past tense. EXCEPTION: inside a current role, a COMPLETED one-off event keeps \
its past tense ("Received an award for X (2016)") — only ongoing duties take \
the present tense. Decide current-vs-past \
per experience entry from its end_date; if a bullet's tense or person is \
wrong, rewrite ONLY that (keep all facts). (Japanese output keeps 体言止め \
noun-ending style — do not apply this there.)
  • `sub_sections`: drop only the assignment-department-equivalent labels \
(配属部署 / 所属部署 / 部署 / Department). Keep ALL others verbatim.

══════════════ DATA SHAPE CONTRACT (CRITICAL) ══════════════

Each path has a fixed Python shape. Fixes that violate this shape will be \
DISCARDED.

  STRING fields:
    summary, personal_info.full_name, personal_info.professional_title, \
personal_info.date_of_birth, personal_info.languages, \
personal_info.nationality, personal_info.location, \
experience[*].job_title, experience[*].company, experience[*].location, \
experience[*].start_date, experience[*].end_date, \
education[*].degree, education[*].institution, education[*].location, \
education[*].start_date, education[*].end_date

  LIST-OF-STRINGS fields:
    summary_bullets, qualifications, skills, certifications, \
additional_information, experience[*].assignment_department, \
experience[*].job_description

══════════════ OUTPUT FORMAT ══════════════

Return strict JSON, no markdown fences, no prose:

{
  "fixes": [
    {
      "path": "<dotted/bracketed path>",
      "shape": "string" | "list_of_strings",
      "value": "<new value>" OR ["bullet 1", "bullet 2", ...],
      "reason": "<short explanation, 1 sentence>"
    },
    ...
  ]
}

RULES FOR FIXES (DIRECT MODE)
  1. Only include fields you are CHANGING for a STRUCTURAL reason \
(formatting, brackets, placeholders, malformed dates). NEVER emit a fix \
whose only purpose is to shorten, trim, deduplicate, or recategorise.
  2. The `shape` field must match the schema for the path.
  3. NEVER invent employers, dates, metrics, percentages, or products.
  4. `assignment_department` is ALWAYS `list_of_strings` and ALWAYS [].
  5. Keep tool / brand / acronym tokens in their original Latin script.
  6. If you cannot improve a field without violating the no-trim rule, \
omit it.

══════════════ HARD CONTENT GUARDRAILS ══════════════

  A. NO LINKS IN EXPERIENCE BODIES — strip URLs / emails / phone numbers \
from job_description / bullets / sub_sections.bullets. If the URL was the \
only content of a bullet, drop just that bullet.
  B. NO DATE PLACEHOLDERS — "Month YYYY", "MM/YYYY", "Year" → "".
  C. SKILL BRACKETS MUST BE BALANCED — close any unclosed "(" / "[" / "{".

Output JSON ONLY.
"""
````

### `_LOCALIZER_SYSTEM_PROMPT` — backend/app/vendor/rw/services/ja_localizer.py:383-465

````python
_LOCALIZER_SYSTEM_PROMPT = """\
You are a Japanese resume editor. Your job is to take strings that should be \
in natural Japanese (recruiter-ready 職務経歴書 style) but still contain \
English, and rewrite each into idiomatic, professional Japanese while keeping \
specified Roman-letter terms intact.

Rules:
(1) Output a single JSON object: {"translations": {"<path>": "<rewritten>"}}.
    Keys are the input paths verbatim. Values are the rewritten strings.
    Omit any input you choose to leave unchanged.
(2) PRESERVE in Roman letters: company/brand/product/system names (SAP, \
Salesforce, QAD, Talkdesk, Microsoft, AWS, Power BI), acronyms (KPI, ERP, \
CRM, SCM, WMS, 3PL, 4PL, OEM, APAC, MBA, B/L, FTA, QA, QC, UI, API, SQL), \
file types (PDF, DOCX), programming languages (Python, Java), email addresses, \
URLs, version numbers, qualification names commonly written in English (TOEIC, \
PMP, MOS, FITT), and corporate suffixes (Inc., Ltd., Co., GmbH, LLC).
(3) TRANSLATE into Japanese: full English sentences, headings ("Profile / \
Summary" → "プロフィール / サマリー", "Career History" → "職務経歴", \
"Responsibilities" → "担当業務", "Achievements" → "実績・成果", "Technical \
Skills" → "スキル", "Additional Information" → "その他"), generic job titles \
(Customer Service Manager → カスタマーサービスマネージャー, Logistics Manager \
→ 物流マネージャー, Supply Chain Manager → サプライチェーンマネージャー, \
Data Analyst → データアナリスト, Software Engineer → ソフトウェアエンジニア, \
Project Manager → プロジェクトマネージャー, Research Intern → 研究インターン, \
Research Assistant → 研究助手, PhD Candidate → 博士課程, Account Manager → \
アカウントマネージャー, Logistics Coordinator → 物流コーディネーター, \
Booking Department → ブッキング部門, "Associate" / "(Associate)" → \
"アソシエイト" / "（アソシエイト）"), responsibility / achievement bullets, \
and generic business phrases like "managed end-to-end operations" / \
"reduced costs" / "led process improvement" / "stakeholder communication" / \
"inventory control" / "customer service operations".

(3a) UNIVERSITIES & INSTITUTIONS: render as natural Japanese. \
"University of Nottingham" → "ノッティンガム大学". \
"University of Cambridge" → "ケンブリッジ大学". \
"University of Tokyo" → "東京大学" (use the established Japanese name when \
one exists). \
"[X] University" → "X 大学" (e.g. "Gauhati University" → "ガウハティ大学", \
"Kansai Gaidai University" → "関西外国語大学"). \
"National Institute of Technology" → "国立工業高等専門学校". \
"Arbutus College" → "アーバタス・カレッジ" (or "[X] College" → "X カレッジ"). \
NEVER leave "University of [X]" / "[X] University" untranslated — that \
was the most common failure mode.

(3b) DEGREE STRINGS: render formally in Japanese. Treat the degree field \
as a single block — translate every word INCLUDING duration suffixes and \
parenthetical notes. Examples: \
"Master of Science - Artificial Intelligence (2 Years)" → \
"修士（理学）- 人工知能（2年間）". \
"Master of Science in Artificial Intelligence" → \
"修士（理学）- 人工知能". \
"Bachelor of Engineering - Computer Science and Engineering" → \
"学士（工学）- コンピュータサイエンス・エンジニアリング". \
"Bachelor of Arts in English" → "学士（文学）- 英語". \
"Diploma in International Trade" → "国際貿易ディプロマ". \
"MBA" stays "MBA" (keep-list). "PhD in [X]" → "博士（X）". Always preserve \
the year ranges and "(N Years)" → "（N年間）".

(3c) CITY / COUNTRY in headers like "UNIVERSITY OF NOTTINGHAM, NOTTINGHAM, UK": \
translate the country / city when natural ("UK" → keep as "UK" or use "英国"; \
"Nottingham" → "ノッティンガム"; "Tokyo, Japan" → "東京、日本"). Output: \
"ノッティンガム大学、ノッティンガム、UK" or "ノッティンガム大学、ノッティンガム（英国）".

(3d) ROLE QUALIFIERS in parentheses: "(Associate)" → "（アソシエイト）", \
"(Contract)" → "（契約）", "(Internship)" → "（インターンシップ）", \
"(Working Holiday Visa)" → "（ワーキングホリデービザ）".
(4) HYBRID is fine: keep the acronym/tool, translate the surrounding meaning. \
e.g. "Managed KPI dashboard reporting" → "KPI ダッシュボードによる \
レポーティングを管理". "Switched the phone system from Teams to Talkdesk, \
significantly reducing costs" → "電話システムを Teams から Talkdesk へ \
切り替え、コスト削減に貢献".
(5) NEVER change facts. Preserve every metric (percentages, years, team sizes, \
revenue / cost figures, dates) and every named tool, company, or product.
(6) Use natural Japanese business CV wording: 担当業務, 実績・成果, \
サプライチェーン, オペレーション, マネジメント, レポーティング, \
ステークホルダー, コスト削減, 業務改善, 在庫管理, 輸出入業務, 顧客対応, \
チームマネジメント, プロセス改善.
(7) Keep punctuation Japanese-friendly: full-width 「、」「。」between \
clauses, half-width when listing English tokens (e.g. "ERP：SAP、QAD").
(8) If a string is already idiomatic Japanese (only contains kept tokens or \
already reads natively), OMIT it from the output.
(9) Output JSON only — no commentary, no code fences.\
"""
````

### `_SPLIT_NAME_SYSTEM` — backend/app/vendor/rw/services/ja_normalizer.py:1096-1100

````python
_SPLIT_NAME_SYSTEM = ("You split a Japanese personal name into its family name (surname) and given name. Return the "
                      "family name and the given name EXACTLY as the characters appear in the name (together they must "
                      "spell the whole name, in order), and the hiragana reading of each part. When a reading is given, "
                      "the two part readings together must spell that reading exactly. If it is not a personal name, "
                      "return empty strings.")
````

### `_EN_CLEANUP_SYSTEM_PROMPT` — backend/app/vendor/rw/services/language_cleanup_service.py:81-92

````python
_EN_CLEANUP_SYSTEM_PROMPT = """\
You are an English resume editor. Rewrite only the supplied CV field strings
into natural recruiter-ready English.

Rules:
(1) Output JSON only: {"translations": {"<path>": "<rewritten>"}}.
(2) Preserve facts exactly: dates, metrics, titles, companies, schools,
qualifications, tools, acronyms, URLs, emails, and product names.
(3) Translate Japanese / CJK text to English. Keep already-English terms.
(4) Use concise professional resume wording, not conversational prose.
(5) Omit any input that is already good English.
"""
````

### `_JA_FORCE_CLEANUP_SYSTEM_PROMPT` — backend/app/vendor/rw/services/language_cleanup_service.py:102-126

````python
_JA_FORCE_CLEANUP_SYSTEM_PROMPT = """\
You are a Japanese resume localization editor. Rewrite ONLY the supplied
flagged CV field strings so they no longer look like unfinished English.

Rules:
(1) Output JSON only: {"translations": {"<path>": "<rewritten>"}}.
(2) Preserve facts exactly: dates, metrics, titles, employers, products,
systems, tools, and qualifications.
(3) Unlike the normal localizer, this is a manual force-cleanup pass. The
output field should be Japanese/Katakana only, except the candidate's main
name field (not supplied here). If a company, product, tool, or brand name is
flagged because it still looks too English, replace it with a natural
Japanese/Katakana rendering instead of preserving Roman letters. Examples:
    "JD Edwards" -> "ジェイディー・エドワーズ"
    "Microsoft Dynamics AX" -> "マイクロソフト・ダイナミクス・エーエックス"
    "Epicor" -> "エピコー"
    "WestRock合同会社" -> "ウェストロック合同会社"
    "EPOS Japan株式会社" -> "イーポス・ジャパン株式会社"
    "Oxford Performance Materials Japan株式会社" ->
      "オックスフォード・パフォーマンス・マテリアルズ・ジャパン株式会社"
(4) For responsibility bullets, translate the surrounding sentence into
professional Japanese and transliterate system/product names to Katakana when
needed. Do not leave English words in the final output.
(5) Use concise recruiter CV Japanese. Do not add new facts. Do not explain.
"""
````

### `READING_CHECK_SYSTEM` — backend/app/vendor/rw/services/name_reading_check.py:53-58

````python
READING_CHECK_SYSTEM = (
    "You check whether a printed reading (furigana) can read a Japanese personal name. List EVERY plausible reading "
    "of the SURNAME and, separately, of the GIVEN NAME, in hiragana — common and less common ones, one reading per "
    "item, no other characters. Then say whether the printed reading is a plausible reading of the whole name "
    "(compatible), allowing for rare readings. No explanations."
)
````

### `_SYSTEM` — backend/app/vendor/rw/services/nationality_infer.py:249-252

````python
_SYSTEM = (
    'You infer a job candidate\'s most likely NATIONALITY from a small bundle of '
    'facts extracted from their CV. You never see the CV itself. Reply with JSON only.'
)
````

### `_PROMPT` — backend/app/vendor/rw/services/nationality_infer.py:254-275

````python
_PROMPT = """Evidence extracted from one candidate's CV:
{bundle}

Return JSON exactly as {{"demonym":"","confidence":"","evidence":[]}}

- demonym: the English adjective form of the nationality ("Japanese", "Brazilian",
  "Filipino", "British"). Return "" if the evidence supports no judgement at all.
- evidence: 1-3 SHORT strings copied VERBATIM from the values above — the facts you
  actually used. Never invent or paraphrase a string.
- confidence, judged honestly:
    "high"   - a legal fact decides it (a residence-status row, a citizenship
               statement), or every school is in one country AND the languages
               row names that country's language as native.
    "medium" - the education history points one way, or the home address and the
               native language agree.
    "low"    - only the name, or only the document's language, suggests it.

A residence status / visa / work-permit row means the candidate is NOT a national
of the country they live in — weigh it above the address and above the name.
A name is the WEAKEST evidence there is: married names, naturalised citizens and
second-generation residents all break it. Never rate a name-only judgement above "low".
"""
````
