# Demo script: 7 minutes

**Before you start** (15 minutes earlier, see DEMO_CHECKLIST.md): `python -m scripts.doctor` all green,
`python -m scripts.reset_demo` (rich state), `python -m scripts.start_all --demo`, then open
http://127.0.0.1:4173 in two browser windows:

* **A**: logged in as `student.as@demo.careersetu.in` (Assamese, অনুপমা), on the dashboard.
* **B**: logged in as `officer@demo.careersetu.in` (placement cell), on the cohort dashboard.

Keep `backend/tests/fixtures/en1_cse_resume.pdf` on the desktop. Password for all demo accounts: the value of
`SEED_DEMO_PASSWORD` in `.env`. Lines in **bold Assamese** are to be read aloud.

| Time | Step | Do and say |
|---|---|---|
| 0:00 | **Problem** (30 s) | "Students in Assam get career advice in English, and ATS checkers give different scores for the same resume. Career Setu works in Assamese, shows its working, and knows APSC, Oil India, banking and tea-estate paths as well as tech." Show the landing page: the Assamese and English sentence side by side. |
| 0:30 | **Dashboard** (40 s) | Window A. "**এইটো মোৰ প্লেচমেণ্টৰ প্ৰস্তুতি।**" Point at the readiness gauge, open *প্ৰস্তুতি কেনেকৈ গণনা কৰা হয়*: 50% role fit + 25% roadmap + 15% profile + 10% applications, calculated in code. Show the trend line, skill radar, streak and the three next-best actions with their point gains. |
| 1:10 | **Careers compare** (30 s) | *কেৰিয়াৰ* → tick Data Analyst, Software Developer and Oil India Graduate Trainee → *3 টা তুলনা কৰক*. "Must-have versus nice-to-have side by side, all in Assamese." Close. |
| 1:40 | **Score with market snapshot** (60 s) | *পদৰ সৈতে মিল* (Data Analyst). Point at the gauge, the seven weighted bars, the top three fixes with point gains, skill levels (শক্তিশালী / মধ্যম / আৰম্ভণি / নাই) with priority. Open *এইটো কেনেকৈ গণনা কৰা হ'ল*: config version and "Calibrated on 12 postings · sample data". Then click **English** in the header: the number stays the same, only the language changes. Switch back to অসমীয়া. |
| 2:40 | **Roadmap tracking** (40 s) | *পথ-নক্সা*: tick the next goal ("লক্ষ্যত টিক দিয়া হ'ল"), progress bar moves. Show the free resource links and the hours-per-week selector: "**সপ্তাহত বেছি সময় দিলে কম সপ্তাহ লাগিব।**" |
| 3:20 | **Counsellor in Assamese** (60 s) | *পৰামৰ্শদাতা*: tap the chip **APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?** The answer streams in Assamese and says it has no exam dates (points to apsc.nic.in). Then turn on *ইংৰাজী আখৰত লিখক*, type `moi data analyst hobo bisaru`: "এনেদৰে পঢ়া হ'ল: মই ডাটা এনালিষ্ট হ'ব বিচাৰো". |
| 4:20 | **Outreach writer** (40 s) | *চাকৰি* → the Oil India Graduate Trainee card (fit ring and the factor bar: skills, experience, education, preference, location) → *বিৱৰণ*. Writer: type *নিয়োগকৰ্তালৈ ইমেইল*, tone *আন্তৰিক*, language অসমীয়া → write. "**প্ৰতিটো দাবী মোৰ ৰিজিউমৰ এটা শাৰীৰ পৰা আহিছে।**" Show the claims panel. |
| 5:00 | **Applications and progress** (30 s) | *আবেদন*: the board (saved, drafted, applied, interview). Move one card to *আবেদন কৰা*. *অগ্ৰগতি*: score and readiness over time, "+N since last time" (earlier points are labelled demo data). |
| 5:30 | **English upload** (40 s) | Log out, sign up a new student in English, *Upload your resume* → `en1_cse_resume.pdf` → evidence line per skill → Software Developer → score. Optional: upload `en2_injection_resume.pdf`: "hidden text was ignored", same total. |
| 6:10 | **Placement cell and market refresh** (40 s) | Window B: KPIs, readiness by role, top skill gaps, score distribution, counted only from students who consented. *Market data* → **Refresh now** (sample corpus, SAMPLE DATA badge): roles recalibrated, weights moved at most 30%. *Export CSV*: aggregated, no names. |
| 6:50 | **Close** (10 s) | "Assamese is a working language here, every number shows its working, and nothing is invented: demo data is labelled as demo data." |

**If the network fails:** the demo still runs. With `LLM_DEMO_CACHE=replay` and a loaded recording
(`python -m scripts.load_demo_cache`), the recorded AI answers are served with no network; anything not recorded shows
template text labelled *অফলাইন সাৰাংশ / Offline summary*. Backup: `docs/screenshots/` and a screen recording.

**Exact inputs for replay** (recorded by `scripts.record_demo`): Assamese name `গৌৰৱ বৰুৱা`, profile
`মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ। মই পাইথন আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।`,
questions `APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?` and `moi data analyst hobo bisaru`; English name
`Rahul Gogoi` with `en1_cse_resume.pdf`.
