# Resume extraction accuracy

Measured on 2026-11-04 by `python -m scripts.extraction_accuracy --ai`.
Resumes: 12, all synthetic, in `backend/tests/fixtures/assamese_resumes/`. Mode: parsing engine plus AI. The AI answered on 12 of 12 resumes.

This is a small hand-written test set, so these figures show how the reader behaves on these samples. They are not a claim about all real resumes.

## en (4 resumes)

| Field | Precision | Recall | Correct / predicted / expected |
| --- | --- | --- | --- |
| email | 100% | 100% | 4 / 4 / 4 |
| phone | 100% | 100% | 4 / 4 / 4 |
| degree | 100% | 100% | 4 / 4 / 4 |
| branch | 100% | 100% | 3 / 3 / 3 |
| institution | 100% | 100% | 4 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 4 / 4 / 4 |
| skills | 93% | 100% | 14 / 15 / 14 |

## as (4 resumes)

| Field | Precision | Recall | Correct / predicted / expected |
| --- | --- | --- | --- |
| email | 100% | 100% | 4 / 4 / 4 |
| phone | 100% | 100% | 3 / 3 / 3 |
| degree | 100% | 100% | 4 / 4 / 4 |
| branch | 100% | 100% | 3 / 3 / 3 |
| institution | 100% | 100% | 4 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 1 / 1 / 1 |
| skills | 100% | 100% | 7 / 7 / 7 |

## mixed (4 resumes)

| Field | Precision | Recall | Correct / predicted / expected |
| --- | --- | --- | --- |
| email | 100% | 100% | 4 / 4 / 4 |
| phone | 100% | 100% | 3 / 3 / 3 |
| degree | 100% | 100% | 4 / 4 / 4 |
| branch | 100% | 100% | 3 / 3 / 3 |
| institution | 100% | 100% | 4 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 1 / 1 / 1 |
| skills | 100% | 100% | 9 / 9 / 9 |

## What it missed

Nothing in this set.
