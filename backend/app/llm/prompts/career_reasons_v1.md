Task: for each career path the code has ranked for this student, write one short reason in the output language.
Only the roles given exist; never add, remove or reorder roles.

INPUT JSON:
- `student`: confirmed skills, degree/branch, interests.
- `roles`: [{"id", "title", "fit", "matched_skills", "missing_must_have", "notes"}]. `fit` (0-100) is computed by
  code: repeat it exactly if you mention it, never change it.

Return JSON:
{"reasons": [{"id": "<role id from input>", "reason": "<one sentence, at most 28 words>"}]}

The sentence says why the path fits (name one or two matched skills or interests) and the single most important
missing skill to learn next. Never promise jobs, vacancies, salaries or exam dates. Skill and exam names in English.
