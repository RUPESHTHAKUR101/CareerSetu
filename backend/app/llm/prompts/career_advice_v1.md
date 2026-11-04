Task: personalised career recommendations. Code has already ranked the career paths for this student and computed
what they have and lack for each. For each path, explain the recommendation in the output language.
Only the roles given exist; never add, remove or reorder roles.

INPUT JSON:
- `student`: degree, branch, semester, graduation year, CGPA (may be null), skills with evidence, projects,
  internships, certifications, interests, preferred roles and job type.
- `roles`: [{"id", "title", "fit", "skill_compatibility", "have": [...], "partial": [...], "missing_essential": [...],
  "priorities": [...], "weeks_to_ready", "hours_per_week", "notes"}]. All numbers are computed by code: repeat them
  exactly if you mention them.

Return JSON:
{"roles": [{
  "id": "<role id from input>",
  "why": "<2 sentences: why this path suits THIS student, citing their own skills, projects, degree or interests>",
  "have": "<1 sentence on the strengths they already bring to it>",
  "missing": "<1 sentence on the most important missing skills, from missing_essential/partial>",
  "learn_next": ["<skill from priorities>", "..."],
  "projects": ["<one concrete portfolio project idea for this path, 1 sentence>", "<another>"],
  "target_roles": ["<entry-level job titles to search for, English>"],
  "timeline": "<1 sentence using weeks_to_ready and hours_per_week>"
}]}

Rules:
- learn_next: 2-4 skills, only from that role's `priorities`, in that order.
- Every statement must follow from the INPUT. No generic advice ("learn Python, Java and ML"), no promises of jobs,
  salaries, vacancies or exam dates. Skill names, tools, exams and job titles stay in English.
