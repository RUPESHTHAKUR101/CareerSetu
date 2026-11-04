# Scoring review: what was wrong, what changed, what is still limited

The scoring code was reviewed rather than assumed correct because it produces a percentage. The method was to read
every formula, then run the real `ScoringEngine` with the seeded role profiles on five contrasting candidates and four
roles (`python -m scripts.scoring_review`; deterministic rubric, no AI, reproducible). Numbers below are from that run.

## Four measurements, kept apart

| Measurement | Question it answers | Where |
|---|---|---|
| **Profile completeness** | How much of the profile is filled in? | `services/profile.py: completeness` |
| **Skill compatibility** | How much of a role's skill set does the student cover, and with what evidence? | `services/gap.py` |
| **Resume quality** | Is the resume readable, complete and clear (independent of the role)? | mean of parseability, completeness, clarity |
| **Role-fit score** | How well does this resume present the student for this role? | `scoring/engine.py` |
| **Placement readiness** | How ready is the student to be placed in the target role? | `services/dashboard.py` |

Before this review, readiness *contained* profile completeness (15%) and the role-fit score (50%), and the role-fit
score itself mixed resume quality into role fit. The dashboard now shows each measurement on its own, and readiness no
longer counts profile completeness at all.

## Answers to the nine review questions

1. **What is measured?** Role fit: skill coverage, evidence strength, recency/depth, role signals, parseability,
   clarity, completeness. Readiness v1: role score, roadmap progress, profile completeness, application activity.
   Job fit: skills, experience, education, role preference, location.
2. **How is it weighted?** Role fit 35/20/10/10/10/5/10 (tech family; versioned per family in `scoring_configs`),
   readiness v1 50/25/15/10, job fit 60/10/10/10/10.
3. **Are the weights justified?** Role-fit and job-fit weights are defensible: skills dominate, and clarity is capped at
   10% so English polish cannot carry an Assamese-medium student. Readiness v1 was not justified (F-5, F-6, F-7).
4. **Consistent across profiles?** Yes. The same inputs give the same total in both languages and across runs, which
   is asserted in the experiment and in `tests/test_scoring.py`. Consistency is not correctness, though; see F-1 and F-2.
5. **Does it overvalue certain skills?** Yes. Listing a skill earned the same coverage as proving it (F-1, F-4).
6. **Misleadingly high or low scores?** Yes. Keyword lists scored high (F-1), polished but irrelevant resumes scored
   about 35/100 for unrelated roles (F-2), roles with no signals gave free points (F-3), and readiness rose for saving
   jobs or typing a city (F-5, F-6). Low: profile-only skills earned nothing (F-8), and postings without recognisable
   skills always ranked last (F-9).
7. **Correlation with job requirements?** Role skill lists and must-haves are curated per role and calibrated within
   ±30% from posting counts. Skill demand on the dashboard now comes from the real FreeHire postings fetched for the
   student.
8. **Efficient?** Yes. Median 6.3 ms per score including the top-fix simulation (about 20 re-scores); the maximum seen
   was 17 ms.
9. **Explainable?** Yes. Every component reports its score, weight, points and details (now including the relevance
   gate), the top fixes show their simulated point gain, and readiness lists each part with "not measured yet" where
   data is missing.

## Findings and fixes

| ID | Problem (evidence) | Fix |
|---|---|---|
| F-1 | **Listing = proving.** A keyword stuffer (B) got **100%** skill coverage for Data Analyst, more than an analyst with projects and an internship (A, 70%). B's total was 53.3. | Coverage credit now follows the rubric evidence for each skill: used in a project or job (≥3) earns 1.0, coursework (2) 0.75, only listed (≤1) 0.5, the same as a mention (`engine.evidence_credit`). B is now 50% coverage and 31.8 total. A is 60% (Statistics is only listed) and 70.0 total. |
| F-2 | **Resume polish counted for unrelated roles.** A scored **35.6** for Bank PO with **0%** skill coverage, entirely from layout, completeness and clarity. | Relevance gate: the resume-quality components and role signals count fully once coverage reaches 40%, and only 25% at zero coverage. The gate is shown in each component's details. A's Bank PO score is now 8.9. Scores at or above 40% coverage are unchanged. |
| F-3 | **Free points when a role has no signals.** `role_signals` returned 100 when nothing was configured. | The component's weight is redistributed to the others instead. |
| F-4 | **Long skill lists looked like evidence.** The no-AI rubric gave a skills line +1 for being over 60 characters. | A bare list (3+ separators, no usage verb) always scores evidence 1. |
| F-5 | **Readiness rewarded saving jobs.** Application activity gave 10 points per saved job. Saving 10 jobs added **+10 readiness** to every profile (v1 column "10 jobs saved"). | Removed from readiness. Applications are still tracked on the board. |
| F-6 | **Readiness rewarded form-filling.** Profile completeness (15%) rose when a city or phone number was typed. | Removed from readiness and shown separately. A test asserts that adding location and phone changes completeness but not readiness. |
| F-7 | **Double counting.** v1 readiness was 50% of the role-fit score, which already includes resume quality, so resume layout counted twice. | v2 parts are disjoint (below). |
| F-8 | **Profile skills ignored.** Skills typed in the profile, but not on the resume, counted 0. | They count as `declared` with half credit and evidence capped at 2 ("beginner"), never as proven. |
| F-9 | **Postings without recognised skills always got a skill fit of 0.** | Semantic estimate from the student and posting embeddings (capped at 70, flagged `skills_estimated`). Transferable related skills (Tableau for Power BI) earn 0.4 credit and stay listed as missing. |

## Readiness v2

`readiness = 0.30 skill compatibility + 0.20 practical experience + 0.15 resume quality + 0.10 academics
+ 0.10 interview preparation + 0.15 job-market fit` (`readiness_configs` version 2)

* **Skill compatibility:** gap-engine coverage of the target role. Must-haves count double; evidenced 1.0, weak or
  profile-only 0.5, transferable 0.4. Weighted highest because employers screen on skills first.
* **Practical experience:** projects 25 each (2 max), internships or jobs 40 each, hackathons 10 each (2 max), capped
  at 100, averaged with the resume's evidence strength. It measures what the student has actually done.
* **Resume quality:** mean of parseability, completeness and clarity, so it is independent of the role.
* **Academics:** CGPA share of its scale, with half the scale mapped to 0 and the full scale to 100, minus 15 per
  active backlog. Campus drives filter on CGPA and backlogs, but the weight stays low because the filter is often
  binary.
* **Interview preparation:** mean AI-rated mock-interview answer (1-5 → 20-100), scaled by practice volume (full at
  5 answers), blended 60/40 with completion of the roadmap's interview and placement phases.
* **Job-market fit:** average match of the student's top 10 real postings (FreeHire). This ties readiness to the
  actual market rather than to our role definitions.

A part without data counts **0** and is marked "not measured", and the dashboard shows the coverage of measured weight.
Missing data never inflates the score. The cost is that a new student starts low, but the next-step list says exactly
which data to add.

| Profile (target: Data Analyst) | v1, 0 apps | v1, 10 jobs saved | v2 | v2 weight measured |
|---|---|---|---|---|
| A strong analyst (evidence) | 50.0 | 60.0 | 50.4 | 85% |
| B keyword stuffer | 30.9 | 40.9 | 21.7 | 75% |
| C fresher, Python only | 20.4 | 30.4 | 11.3 | 85% |
| D web developer (wrong target) | 18.5 | 28.5 | 20.5 | 85% |
| E commerce graduate | 21.1 | 31.1 | 15.2 | 85% |

(v1 assumes a 100% complete profile and an empty roadmap. v2 has no interview practice and no fetched jobs, so
market fit is not measured.)

## Role-fit totals after the fixes

| Profile | Data Analyst | Software Developer | Web Developer | Bank PO |
|---|---|---|---|---|
| A strong analyst (evidence) | **70.0** (cov. 60) | 34.5 | 26.8 | 8.9 |
| B keyword stuffer | 31.8 (cov. 50) | 11.3 | 9.5 | 6.0 |
| C fresher, Python only | 10.7 | 9.2 | 3.6 | 5.9 |
| D web developer (projects) | 7.1 | 14.9 | **55.7** (cov. 46) | 8.1 |
| E commerce graduate | 12.2 | 3.9 | 3.9 | 12.0 |

Before the fixes: A was 73.5 / 54.5 / 51.0 / 35.6, and B was 53.3 for Data Analyst. Each candidate now scores highest
for the role their evidence supports, and unrelated roles stay low.

## Known limitations

* **Rubric quality depends on the model.** Evidence, recency and clarity (0-5 each) come from the LLM, or from the
  heuristic when it is offline. The heuristic is coarse (verbs, numbers and length).
* **Role definitions are curated.** 22 roles, each with a curated skill list. Market calibration moves weights by at
  most ±30% and needs postings.
* **Transfers come from a curated map.** The map has about 50 well-known transfers. Embedding-based transfers only
  apply with the e5 backend, above cosine 0.90, and are capped at weak strength.
* **Weights are expert-set, not fitted to placement outcomes.** Fitting them needs labelled outcomes the platform does
  not have yet. Every config is versioned so outcomes can be fitted later without losing history.
* **Academics mapping is a policy choice.** CGPA 5/10 maps to 0. Colleges with different grading (percentages, 4-point
  scales) are handled through the scale, but cut-offs vary by employer.
* **Job-market fit needs fetched postings.** Until a FreeHire fetch has run for the student's queries it is "not
  measured".
