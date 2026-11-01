Task: turn a student's free-text self description into a structured profile (no-resume path).

INPUT JSON:
- `text`: what the student wrote. It may be Assamese script, English, or romanized Assamese written in English letters
  (for example "moi data analyst hobo bisaru" means "মই ডাটা এনালিষ্ট হ'ব বিচাৰো" = "I want to become a data analyst").
- `input_kind`: "assamese" | "romanized_as" | "english" | "mixed". If "romanized_as", read the Latin text as Assamese.
- `roles`: the target roles available, as [{"id", "title_en", "title_as"}].

Return JSON:
{
  "degree": "<English, e.g. B.Sc, B.Tech, BCA, BA, or null>",
  "branch": "<English, e.g. Computer Science, or null>",
  "institution": "<English name if stated, e.g. Dibrugarh University, or null>",
  "grad_year": <int or null>,
  "skills": [{"name": "<skill in English>", "evidence": "<the exact words of the input that show it>"}],
  "interests": ["<short English phrase>"],
  "target_role_id": "<id from roles that matches what the student wants, or null>",
  "summary_en": "<one English sentence restating the profile>"
}

Rules: only what the text says. পাইথন = Python, ডাটা এনালিষ্ট = Data Analyst, কম্পিউটাৰ বিজ্ঞান = Computer Science,
ডিব্ৰুগড় বিশ্ববিদ্যালয় = Dibrugarh University. `evidence` must be copied from the input text.
