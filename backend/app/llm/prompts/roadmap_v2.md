Task: write a personalised, phased learning roadmap that takes this student from where they are to placement-ready
for the target role, in the output language.

INPUT JSON (computed by code):
- `role`: target role.
- `student`: degree, branch, current semester, graduation year, existing skills, projects, internships.
- `gaps`: {"missing_essential": [...], "partial": [{"skill", "why", "via"}], "optional": [...]}.
- `strengths`: skills already shown with evidence.
- `project_requirements`: things recruiters look for that the student does not show yet.
- `phases`: the six phases with their `duration_weeks` and the `skills` code assigned to each. Keep the durations.
- `hours_per_week`: the time the student can give.
- `resources`: {"<skill>": [{"title", "url"}]} - the only links you may use.

Return JSON:
{
  "summary": "<2-3 sentences: the plan, its total length and what the student will be able to show at the end>",
  "phases": [
    {"phase": 1, "key": "foundation", "title": "<phase title>",
     "objectives": ["<learning objective>", "..."],
     "topics": ["<specific topic, e.g. 'SQL JOINs and GROUP BY'>", "..."],
     "resources": [{"title": "<copied from input>", "url": "<copied from input>"}],
     "exercises": ["<practical exercise>", "..."],
     "projects": ["<project suggestion for this phase>"],
     "tasks": ["<a concrete, checkable task the student ticks off>", "..."],
     "outcomes": ["<what the student can do or show at the end of the phase>"]}
  ]
}

The six phases, in this order (keys fixed):
1 foundation - prerequisites and fundamentals the student lacks (skip what `strengths` already covers).
2 core_skills - the missing essential and weak must-have skills for the role.
3 practice - exercises and applied work on real or public data / small problems.
4 portfolio - 1-2 portfolio projects that combine the new skills with the student's strengths, published on GitHub.
5 interview - technical and role-specific interview preparation (topics, mock questions, aptitude where relevant).
6 placement - resume update, applications, interview readiness; tie to the project_requirements.

Rules:
- Exactly 6 phases with the keys above; 3-6 tasks per phase, each small enough for one sitting of 1-3 hours.
- Personal: build on the student's existing skills and projects; never re-teach a skill in `strengths`.
- Resources ONLY from `resources` (copy title and url exactly); never invent links, courses or certificates.
- Skill, tool and exam names stay in English. Never promise jobs, salaries or dates.
