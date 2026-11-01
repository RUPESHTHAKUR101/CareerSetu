# Porting log (ResumeDOG → Career Setu)

Source: ResumeDOG at `Downloads/ResumeDOG-main (1)/ResumeDOG-main` (read only). Nothing was copied wholesale:
every item below was re-typed or rewritten into Career Setu's module layout, with ResumeDOG branding removed.
Not copied: `.env`, `Resume Dog.env file.txt`, any secret, `node_modules`, `.venv*`, `.next`, build output,
`.git`, uploads (`backend/var`), the vendored third-party `app/vendor/rw/**` tree.

| # | ResumeDOG source | Career Setu file | Kind | What changed |
|---|---|---|---|---|
| 1 | `backend/app/vendor/rw/services/parser_service.py:40` `_INVISIBLE_CHARS_RE` | `backend/app/parsers/text_clean.py` | KEEP | identical character set (ZWNJ/ZWJ kept for Assamese) |
| 2 | `parser_service.py:1793` `_clean_text` | `backend/app/parsers/text_clean.py` `clean_text` | ADAPT | generic rules kept (dashes, quotes, PUA bullets, control chars, decorative lines, de-dupe); Japanese rules dropped; NFC added |
| 3 | `parser_service.py:54` `extract_text` dispatch, `:1738` `_extract_txt` | `backend/app/parsers/resume_parser.py` `ResumeParser.parse`, `_txt` | ADAPT | bytes in memory instead of a file path; `.doc/.xls/.xlsx` dropped |
| 4 | `parser_service.py:587-750` `_extract_pdf`, `_extract_page_columnaware` | `resume_parser.py` `_pdf`, `_column_split` | ADAPT | PyMuPDF (AGPL) replaced by pdfplumber; column split re-implemented on pdfplumber words; NEW hidden-text filter |
| 5 | `parser_service.py:820-850` python-docx fallback | `resume_parser.py` `_docx` | ADAPT | no LibreOffice companion; NEW hidden / white / tiny run filter |
| 6 | `backend/app/services/textlayer.py:23-129` `unreadable_reasons` | `resume_parser.py` (cid/tofu counters) + `scoring/checks.py` `text_layer` item | ADAPT | thresholds kept (3 cid per 1000 chars, 2% tofu); CJK broken-font rules dropped |
| 7 | `vendor/rw/services/section_detector.py:22` `SECTION_PATTERNS` | `backend/app/parsers/sections.py` | ADAPT | English patterns trimmed; Japanese removed; Assamese headings added; contact regexes (`:870-875`) adapted for Indian phone numbers |
| 8 | `backend/app/services/finder/search.py:40-60` `tag_test` | `backend/app/scoring/match.py` | KEEP | same boundary rule; casefold + NFKC |
| 9 | `backend/app/security.py:46-71` argon2 + token hashing | `backend/app/core/security.py` | KEEP | Redis cookie sessions dropped; JWT access + refresh added |
| 10 | `backend/app/services/llm.py:50-111` `sampling_kwargs`, `usage_tokens`, `json_call` | `backend/app/llm/gateway.py` | ADAPT | OpenAI replaced by Gemini/Claude providers; Pydantic validation, one retry, cache, fallback added |
| 11 | `backend/app/services/cover_letter.py:37-47` grounding rules | `backend/app/llm/prompts/draft_v1.md` | ADAPT | rewritten for Assamese/English, claims list with resume line numbers |
| 12 | `backend/app/services/jobfit.py:131-136` "never add a skill the source lacks" | `backend/app/services/skills.py` (evidence-line check) | ADAPT | an extracted skill is kept only when its evidence line exists in the resume text |
| 13 | `vendor/rw/rw/place.py:67` line-reference idea | `backend/app/services/drafts.py` claims → line numbers | ADAPT (idea) | no code copied |
| 14 | `backend/app/services/ratelimit.py` fixed window | `backend/app/core/ratelimit.py` | ADAPT | per-user AI limit; Redis with in-memory fallback; IP walking logic dropped |
| 15 | `src/components/ui/dropzone.tsx` accept / size reasons | `frontend/src/components/FileDrop.jsx` | ADAPT | React 18, no react-dropzone; 5 MB, PDF/DOCX |
