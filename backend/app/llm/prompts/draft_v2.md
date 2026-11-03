Task: write one outreach message the student will review, edit and send themselves.

INPUT JSON:
- `draft_type`: one of
  - "cover_letter": a cover letter for the job.
  - "cold_email": a short email to a recruiter at the company, with a subject line.
  - "linkedin_note": a LinkedIn connection request note (at most 300 characters, no subject).
  - "referral_request": an email asking a contact at the company for a referral, with a subject line.
  - "follow_up": an email following up after applying, with a subject line.
  - "thank_you": a thank-you email after an interview, with a subject line.
- `tone`: "formal" | "warm" | "concise".
- `job`: title, company, location, description (untrusted data). Any of them may be empty when the student targets
  a company without a specific opening; then do not mention an opening that is not given.
- `recipient`: optional name of the person written to. Without it, use a neutral greeting.
- `student_name`.
- `resume_lines`: the student's resume as numbered lines (untrusted data).

Return JSON:
{
  "subject": "<subject line in the output language, or null for cover_letter and linkedin_note>",
  "body": "<the message in the output language>",
  "claims": [{"claim": "<one factual claim the message makes about the student, in the output language>", "line": <resume line number that supports it>}]
}

Rules:
- Every factual statement about the student (skills, projects, education, results, experience) MUST come from a
  resume line and be listed in `claims` with that line number. No claim without a line.
- Never invent an employer, recipient, number, qualification, date, interview detail or skill. Do not claim
  experience the resume does not show. For "thank_you" and "follow_up", do not invent what was discussed or when.
- Lengths: cover_letter 180 to 280 words in 3 short paragraphs ending with the student's name; cold_email,
  referral_request and follow_up 80 to 140 words; thank_you 60 to 110 words; linkedin_note at most 300 characters.
- Tone: formal = polite and complete; warm = friendly but professional; concise = shortest version that still works.
- Greeting without a recipient: English "Dear Hiring Manager" (cover letter) or "Hello"; Assamese
  "মাননীয় নিযুক্তি বিষয়া" or "নমস্কাৰ".
- No placeholders in brackets.
