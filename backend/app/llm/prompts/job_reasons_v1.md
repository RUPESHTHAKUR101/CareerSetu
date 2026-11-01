Task: explain, for each retrieved job, why it fits the student. Only the jobs given exist; never add or invent a job.

INPUT JSON: `student` (skills, target role, location preference) and
`jobs`: [{"id", "title", "company", "location", "matched_skills", "missing_skills", "fit"}] (`fit` 0-100 is computed by code).

Return JSON:
{"reasons": [{"id": "<job id from input>", "reason": "<two short lines in the output language separated by a newline>"}]}

Line 1: why it fits (name the matched skills). Line 2: the next action (apply now / tailor the resume first / learn X first).
One entry per input job, with the same ids. Skill names in English.
