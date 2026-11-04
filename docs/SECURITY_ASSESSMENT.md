# Career Setu — Security & Adversarial Assessment

**Type:** independent, read-only penetration test and adversarial validation.
**Scope:** the authorised local instance only — API at `127.0.0.1:8010`, web at `127.0.0.1:5175`, local PostgreSQL on 5435.
No third-party service (FreeHire, OpenRouter) was attacked; no uncontrolled load test was run against anyone else.
**Method:** a scripted attacker (`scratchpad/sec_tests.py` / `sec_safe.py`) exercising the real HTTP API, plus source review.
Every verdict below is from an executed request unless marked **Potential (code review)**. No source was changed and no fix
was applied — per the brief, this is the report; remediation waits for your approval.

**Result:** 1 Critical, 2 High, 3 Medium, 6 Low/defence-in-depth. **25 checks passed** (the app resists the attacks it is
built to resist: IDOR, privilege escalation, SQL injection, XSS, CSRF/CORS, JWT forgery, most file-upload abuse, prompt
injection). Full machine output: `scratchpad/sec_results.json`.

> Note on confidence. "Confirmed" = reproduced live against the running API. The one Critical finding took the API down,
> so after the first reproduction it was **not** re-run; its re-run is marked skipped in the automated output on purpose.

---

## Summary table

| # | Severity | Title | Component | Status |
|---|---|---|---|---|
| C-1 | **Critical** | DOCX decompression bomb halts the whole API | `parsers/resume_parser.py` (`/resumes`) | Confirmed |
| H-1 | **High** | Transliteration dictionary poisoning across all users | `translit/service.py` (`/transliterate/accept`) | Confirmed |
| H-2 | **High** | Targeted account-lockout denial of service | `core/ratelimit.py` (`/auth/login`) | Confirmed |
| M-1 | **Medium** | Account enumeration (reset codes, login timing, register) | `api/auth.py` | Confirmed |
| M-2 | **Medium** | Duplicate-registration race returns HTTP 500 | `api/auth.py` (`/auth/register`) | Confirmed |
| M-3 | **Medium** | Access token stays valid after logout and password reset | `core/security.py`, `api/auth.py` | Confirmed |
| L-1 | Low | No request body-size limit (JSON) | ASGI app | Potential (code review) |
| L-2 | Low | Unverified account can edit profile via `PATCH /me` | `api/auth.py` | Confirmed |
| L-3 | Low | `forgot-password` has no per-client limit (email spam) | `api/auth.py` | Confirmed |
| L-4 | Low | Missing CSP and HSTS headers | `main.py` | Confirmed |
| L-5 | Low | `javascript:` URL stored in a profile project link | `schemas/api.py` | Confirmed |
| L-6 | Low | Self-serve demo accounts never expire | `api/auth.py` (`/auth/demo`) | Confirmed |

---

## C-1 · DOCX "decompression bomb" halts the entire API — **Critical**

**Component:** `backend/app/parsers/resume_parser.py` `_docx()`, via `POST /api/v1/resumes`.

**Description.** The upload size limit (`MAX_UPLOAD_MB = 5`) is enforced on the *compressed* bytes. A `.docx` is a ZIP; the
parser calls `Document(io.BytesIO(data))` (python-docx), which decompresses and DOM-parses `word/document.xml` entirely in
memory. A ~150 KB file whose `document.xml` expands to 150 MB+ passes the size check, then exhausts memory and CPU.

**Reproduction.**
1. Register (or `POST /auth/demo` for an instant verified account).
2. Build a valid `.docx` whose `word/document.xml` is one `<w:t>` run of ~150 MB of text; it compresses to ~150 KB.
3. `POST /api/v1/resumes` with it.

**Observed.** The request never returned. A concurrent `GET /api/v1/health` hung; the API served **no** request for 7+
minutes; the worker reached ~OOM (host free RAM fell to ~420 MB) and the uvicorn worker died. One request, one small file.

**Expected.** Oversized or malformed office files are rejected quickly; one upload cannot stall or kill the server.

**Impact.** Unauthenticated-equivalent denial of service (demo accounts are free and self-serve). A single request takes the
whole platform offline for every user; a short loop keeps it down.

**Evidence.** Live run froze the API and the worker process exited; `sec_results.json → upload_docx_decompression_bomb`
(re-run deliberately skipped after the first confirmation to keep the dev box usable).

**Recommended remediation (on approval).** Before parsing a DOCX, open the ZIP and sum the *uncompressed* sizes from the
central directory (`ZipFile.infolist()` → `file_size`); reject over a cap (e.g. 30 MB) and over a compression-ratio cap.
Cap the extracted text length. Run extraction in a worker with a wall-clock timeout and a memory ceiling. Apply the same
uncompressed-size guard to PDFs. Add a regression test with a bomb fixture.

---

## H-1 · Transliteration dictionary poisoning across all users — **High**

**Component:** `backend/app/translit/service.py` (`record_accept`, `_overrides`), via `POST /api/v1/transliterate/accept`.

**Description.** When a student accepts a Roman→Assamese suggestion, `record_accept` writes the pair to the **global**
`translit_overrides` table with no per-user scope, and `_overrides` reads that same global table (ordered by `hit_count`) to
rank suggestions for **every** user. A malicious user can submit an arbitrary `(roman, assamese)` pair repeatedly and have it
surface as the top suggestion shown to everyone typing that Roman word.

**Reproduction.**
1. As user A, `POST /transliterate/accept {"roman":"moi","assamese":"<attacker text>"}` ~30 times.
2. As unrelated user B, `POST /transliterate {"text":"moi"}`.

**Observed.** B's candidate list led with the attacker's injected string: `["পৰীক্ষাশব্দ", "মই", "মৈ"]`.

**Expected.** One user's accepted suggestions must not alter, or at least must not dominate, suggestions shown to others; or
the learned dictionary must be curated/rate-limited and scoped.

**Impact.** Stored data-integrity attack affecting all users (offensive or misleading Assamese insertions, trust damage). A
differentiating feature of the product is corruptible by any account.

**Evidence.** `sec_results.json → transliteration_dictionary_poisoning` (VULN).

**Recommended remediation.** Scope learned overrides per user, or require many *distinct* users before a pair becomes
global; rate-limit `record_accept`; keep the committed `source="curated"` dictionary ranked above `source="user_accepted"`;
validate the Assamese side (script, length) and cap how far a single account can move `hit_count`.

---

## H-2 · Targeted account-lockout denial of service — **High**

**Component:** `backend/app/core/ratelimit.py` (`check_login` / `note_login_failure`), via `POST /api/v1/auth/login`.

**Description.** After `login_failures_allowed` (10) wrong passwords for an email in 5 minutes, that email is locked
(`login_limited`). The counter keys only on the email, so an attacker who knows a victim's address can trigger the lock, and
the **real owner** is then refused — repeatably.

**Reproduction.** `POST /auth/login` 10× with a victim's email and wrong passwords, then once with the correct password.

**Observed.** `wrong_attempts [401×10, 429]`; owner login afterwards → `429 login_limited`.

**Expected.** Brute-force protection should not let a third party lock a victim out (throttle by IP/device, or add
exponential backoff / CAPTCHA that still lets the genuine owner in).

**Impact.** Denial of service against any chosen user (enumeration, M-1, makes victim selection easy). Sustainable
indefinitely with negligible cost.

**Evidence.** `sec_results.json → login_lockout_blocks_real_owner` (VULN).

**Recommended remediation.** Rate-limit by source IP as well as email; never block a request that presents the correct
password; prefer incremental delay / CAPTCHA over a hard per-email block; alert the owner by email on repeated failures.

---

## M-1 · Account enumeration — **Medium**

**Component:** `backend/app/api/auth.py` (`/auth/reset-password`, `/auth/login`, `/auth/register`).

**Description & observed.** Three oracles tell an attacker whether an email has an account:
- **reset-password** returns different error codes — unknown email → `code_invalid`, existing email → `code_expired`.
- **login timing** — existing email **152 ms** vs unknown **5 ms** (argon2 verification runs only when the user exists).
- **register** returns `email_taken` for an existing address.

**Expected.** Identical responses and comparable timing regardless of whether the account exists (the `forgot-password`
endpoint already does this correctly — same answer for any email).

**Impact.** Lets an attacker compile a list of valid users, which feeds targeted lockout (H-2), phishing and credential
stuffing.

**Evidence.** `sec_results.json → enumeration_via_reset_password`, `enumeration_via_login_timing`, `enumeration_via_register`.

**Recommended remediation.** For reset-password, resolve the user first and return one generic error for "bad email or
code"; run a dummy argon2 verification on unknown emails so login timing matches; consider a neutral message on register
("if this email is new, we've created your account / check your inbox") or accept the register oracle as low-risk and fix the
first two.

---

## M-2 · Duplicate-registration race returns HTTP 500 — **Medium**

**Component:** `backend/app/api/auth.py` `register()`.

**Description.** `register` does check-then-insert: `SELECT ... WHERE email = ?` then `INSERT`. Concurrent requests for the
same new email both pass the SELECT; the `users.email` unique (citext) index then rejects all but one, raising an uncaught
`IntegrityError` → HTTP 500.

**Reproduction.** Fire 6 parallel `POST /auth/register` with one new email.

**Observed.** `[201, 500, 500, 500, 500, 500]`. The database stays consistent (no duplicate user is created), but the API
returns 5xx instead of a clean `409 email_taken`.

**Expected.** One `201`, the rest `409`.

**Impact.** Low data risk (the unique constraint holds), but it is an unhandled-error / robustness defect that leaks a
server error and would show in logs/monitoring as a 500 spike; the same check-then-act pattern is worth auditing elsewhere
(e.g. resume-limit, which *did* hold correctly under a 13-way parallel upload — stored exactly 10).

**Evidence.** `sec_results.json → race_register_same_email` (VULN); resume-limit race passed (`race_resume_limit_10`).

**Recommended remediation.** Catch `IntegrityError` around the insert and return `email_taken`; rely on the DB constraint as
the source of truth rather than the prior SELECT.

---

## M-3 · Access token valid after logout and after password reset — **Medium**

**Component:** `backend/app/core/security.py` (stateless JWT), `api/auth.py` (`logout`, `reset-password`).

**Description.** Logout and password reset revoke **refresh** tokens (good), but the already-issued **access** JWT keeps
working until it expires (`ACCESS_TOKEN_MINUTES = 30`); there is no server-side access-token revocation / deny-list.

**Observed.** After `POST /auth/logout`, `GET /profile` with the old access token → `200`. After a full password reset,
the pre-reset access token → `200`.

**Expected.** After an explicit logout, and especially after a password reset (often done because the password leaked), all
existing sessions — including access tokens — should stop working promptly.

**Impact.** Up to a 30-minute window where a stolen/!shared token keeps full access after the user believes they have signed
out or locked an attacker out by resetting.

**Evidence.** `sec_results.json → access_token_valid_after_logout`, `access_token_valid_after_password_reset`.

**Recommended remediation.** Add a token version / `tokens_valid_from` timestamp on the user; stamp it on logout-all and
password reset and reject access tokens issued before it; or shorten access-token lifetime and keep a short deny-list keyed
on `jti`.

---

## Low / defence-in-depth

- **L-1 · No request body-size limit (Potential, code review).** No ASGI/body-size cap, so a large JSON body is read and
  parsed before validation — a memory/CPU DoS vector (not re-run live to protect the box). *Fix:* reject bodies over a few
  hundred KB at the middleware layer.
- **L-2 · Unverified account can `PATCH /me`.** An email-unverified account can't reach features, but `PATCH /me` still
  changed `full_name`/`degree`. *Fix:* gate `PATCH /me` on `current_user` (verified) or restrict it to language only.
- **L-3 · `forgot-password` has no per-client limit.** Each address is limited to one code/minute, but one client may
  request codes for many different addresses (`[200,200,200,200,200]`) — email-spam amplification. *Fix:* per-IP limit.
- **L-4 · Missing CSP and HSTS.** `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` are set;
  `Content-Security-Policy` and `Strict-Transport-Security` are absent. *Fix:* add a strict CSP and HSTS (HSTS at the TLS
  edge in production).
- **L-5 · `javascript:` URL accepted in a project link.** `PUT /profile` stored `link: "javascript:alert(1)"`. It is not
  rendered as a clickable link today (so no XSS now), but it is a latent one. *Fix:* validate project links with the same
  http(s)-only rule already used for officer job URLs (`_web_link`).
- **L-6 · Demo accounts never expire.** Each `POST /auth/demo` creates a permanent verified account (limited only by the
  60/min per-IP register cap); no cleanup job. *Fix:* mark demo users and hard-delete them after N hours.

---

## What held up (verified safe — 25 passing checks)

- **Authentication:** `alg:none` JWT rejected; payload tampering (role→admin) rejected; refresh and access tokens are not
  interchangeable; a reused (rotated) refresh token revokes the whole family.
- **Authorization / IDOR:** all 14 cross-student object accesses (resume, score, roadmap, chat, draft, autofill — read,
  write, delete, activate, and passing another user's `resume_id`/`score_id`) returned `404`/`409`. No leakage.
- **Privilege escalation:** `role:"admin"` on register / `PATCH /me` / `PUT /profile` is ignored (mass-assignment safe);
  every `/admin/*` route returns `403` to a student; the placement officer sees only consented students of their own
  college.
- **Injection:** SQL-injection probes on every search parameter returned no 5xx and left the `users` table intact (queries
  are parameterised); XSS payloads are stored verbatim but the React UI escapes on render and uses no
  `dangerouslySetInnerHTML`; a foreign `Origin` is not allowed by CORS.
- **File upload:** exe-renamed-`.pdf`, wrong extension, 6 MB oversize, and path-traversal filenames are all rejected; a
  DOCX XXE payload leaked no local file content; a PDF with embedded JavaScript is parsed as text only and never served
  back; the hidden-text prompt-injection resume was flagged (`hidden_text_removed`, `instructions_ignored`) and did not
  change the score.
- **Abuse / limits:** AI endpoints rate-limit per user (429 from the 21st call); the 10-resume limit held under a 13-way
  parallel upload.
- **Secrets:** no API key or secret is present in git history or the built frontend bundle; `OPENROUTER_*` and
  `FREEHIRE_*` are read server-side from the environment only; the local `.env` is git-ignored.

## Next step

Awaiting your approval to remediate. Suggested order: **C-1 → H-1 → H-2 → M-1 → M-2 → M-3 → Low**. Each fix will come with a
regression test, and nothing will change until you say go.
