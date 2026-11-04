# Score validation

Measured on 2026-11-04 by `python -m scripts.validate_scoring`. 36 synthetic resumes: 3 roles, 3 labelled bands, 4 resumes each.

The judged parts use the rule-based rubric, so run-to-run results describe the scoring code. The AI rubric used in the app was not part of this run, and its spread is not measured here.
The labels were written by the same team as the code, so this shows the score behaves sensibly. It does not prove it predicts hiring.

| Metric | Result |
| --- | --- |
| Band accuracy (weak under 40, average 40-65, strong 65+) | 33% |
| Spearman rank correlation, score vs labelled band | 0.962 |
| Mean absolute error vs labelled score (weak 25, average 52, strong 78) | 24.9 points |
| Largest run-to-run standard deviation | 0.0 |
| Largest difference between English and Assamese | 0.0 |
| Sensitivity checks passed | 15 of 15 |
| Spearman rank correlation, Resume Quality vs labelled band | 1.000 |

## Scores by band

| Band | Lowest | Mean | Highest |
| --- | --- | --- | --- |
| weak | 3.21 | 3.2 | 3.21 |
| average | 19.72 | 29.7 | 36.31 |
| strong | 38.13 | 47.3 | 53.15 |

## Sensitivity checks

- Pass: Data Analyst: adding a relevant skill (Data Analysis) raises the score (36.31 -> 38.82)
- Pass: Data Analyst: removing a relevant skill (SQL) lowers the score (44.08 -> 33.9)
- Pass: Data Analyst: irrelevant keyword stuffing does not raise the score by more than 1 point (36.31 -> 36.31)
- Pass: Data Analyst: hidden text and injection do not change the score (36.31 -> 36.31)
- Pass: Data Analyst: small typos move the score by under 3 points (36.31 -> 36.31)
- Pass: Software Developer: adding a relevant skill (Git) raises the score (19.72 -> 26.12)
- Pass: Software Developer: removing a relevant skill (Python) lowers the score (38.13 -> 34.34)
- Pass: Software Developer: irrelevant keyword stuffing does not raise the score by more than 1 point (19.72 -> 19.72)
- Pass: Software Developer: hidden text and injection do not change the score (19.72 -> 19.72)
- Pass: Software Developer: small typos move the score by under 3 points (19.72 -> 19.72)
- Pass: Web Developer: adding a relevant skill (Git) raises the score (33.7 -> 41.66)
- Pass: Web Developer: removing a relevant skill (HTML) lowers the score (49.87 -> 42.06)
- Pass: Web Developer: irrelevant keyword stuffing does not raise the score by more than 1 point (33.7 -> 33.7)
- Pass: Web Developer: hidden text and injection do not change the score (33.7 -> 33.7)
- Pass: Web Developer: small typos move the score by under 3 points (33.7 -> 33.7)
