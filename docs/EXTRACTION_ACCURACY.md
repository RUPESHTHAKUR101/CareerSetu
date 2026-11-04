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
| branch | 100% | 67% | 2 / 2 / 3 |
| institution | 100% | 100% | 4 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 4 / 4 / 4 |
| skills | 93% | 100% | 14 / 15 / 14 |

## as (4 resumes)

| Field | Precision | Recall | Correct / predicted / expected |
| --- | --- | --- | --- |
| email | 100% | 100% | 4 / 4 / 4 |
| phone | 100% | 100% | 3 / 3 / 3 |
| degree | 0% | 0% | 0 / 4 / 4 |
| branch | 0% | 0% | 0 / 3 / 3 |
| institution | 0% | 0% | 0 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 1 / 1 / 1 |
| skills | 100% | 100% | 7 / 7 / 7 |

## mixed (4 resumes)

| Field | Precision | Recall | Correct / predicted / expected |
| --- | --- | --- | --- |
| email | 100% | 100% | 4 / 4 / 4 |
| phone | 100% | 100% | 3 / 3 / 3 |
| degree | 100% | 100% | 4 / 4 / 4 |
| branch | 100% | 67% | 2 / 2 / 3 |
| institution | 25% | 25% | 1 / 4 / 4 |
| year | 100% | 100% | 4 / 4 / 4 |
| cgpa | 100% | 100% | 1 / 1 / 1 |
| skills | 100% | 100% | 9 / 9 / 9 |

## What it missed

- en_03.txt: branch: expected Commerce, got None
- as_01.txt: degree: expected B.Tech, got বি.টেক
- as_01.txt: branch: expected Computer Science, got কম্পিউটাৰ বিজ্ঞান
- as_01.txt: institution: expected Dibrugarh University, got ডিব্ৰুগড় বিশ্ববিদ্যালয়
- as_02.txt: degree: expected B.Sc, got বি.এছচি
- as_02.txt: institution: expected Gauhati University, got গুৱাহাটী বিশ্ববিদ্যালয়
- as_03.txt: degree: expected B.Com, got বি.কম
- as_03.txt: branch: expected Commerce, got বাণিজ্য
- as_03.txt: institution: expected Cotton University, got কটন বিশ্ববিদ্যালয়
- as_04.txt: degree: expected B.Tech, got বি.টেক
- as_04.txt: branch: expected Information Technology, got তথ্য প্ৰযুক্তি
- as_04.txt: institution: expected Tezpur University, got তেজপুৰ বিশ্ববিদ্যালয়
- mixed_01.txt: institution: expected Dibrugarh University, got ডিব্ৰুগড় বিশ্ববিদ্যালয়
- mixed_03.txt: branch: expected Commerce, got None
- mixed_03.txt: institution: expected Cotton University, got কটন বিশ্ববিদ্যালয়
- mixed_04.txt: institution: expected Tezpur University, got τεζপুৰ বিশ্ববিদ্যালয়
