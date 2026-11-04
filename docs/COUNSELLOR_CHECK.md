# Counsellor answer check

Measured on 2026-11-04 by `python -m scripts.counsellor_check`, with the screen set to English for every question, one synthetic student and the configured AI.

- Questions asked: 10. Answered by the AI service: 7. The rest got the labelled offline summary.
- Words per answer: lowest 7, highest 344.
- AI answers of 100 words or more: 7 of 7.
- AI answers that use the student's own data: 7 of 7.
- Assamese questions answered in Assamese: 5 of 5.

| Language | Words | Assamese share | Own data | Source | Question |
| --- | --- | --- | --- | --- | --- |
| en | 343 | 0.00 | yes | live | What should I focus on this week to get a data analyst job? |
| en | 344 | 0.00 | yes | live | Is my resume good enough to apply now? |
| en | 302 | 0.00 | yes | live | Should I learn Power BI or Tableau first? |
| en | 280 | 0.00 | yes | live | I have only 5 hours a week. What is realistic for me? |
| en | 321 | 0.00 | yes | live | Why am I missing out on data analyst jobs? |
| as | 173 | 0.98 | yes | live | ডেটা এনালিষ্টৰ চাকৰিৰ বাবে এই সপ্তাহত মই কি কৰিম? |
| as | 194 | 0.87 | yes | live | মোৰ ৰিজিউম এতিয়া আবেদন কৰিবলৈ যথেষ্ট ভাল নে? |
| as | 7 | 1.00 | no | fallback | Power BI নে Tableau, মই কোনটো আগতে শিকিম? |
| as | 7 | 1.00 | no | fallback | মোৰ সপ্তাহত মাত্ৰ পাঁচ ঘণ্টা সময় আছে। মোৰ বাবে কি সম্ভৱ? |
| as | 7 | 1.00 | no | fallback | মই ডেটা এনালিষ্টৰ চাকৰি কিয় পোৱা নাই? |
