Task: write a learning roadmap that closes the student's skill gaps for a target role.

INPUT JSON:
- `role`: target role title.
- `weeks`: number of weeks to plan (4 to 12), decided by code.
- `gaps`: {"must_have": [{"skill", "resources": [{"title", "url"}]}], "nice_to_have": [...]}.
- `strengths`: skills the student already has.

Return JSON:
{
  "summary": "<2 sentences in the output language>",
  "plan": [
    {"week": 1, "focus": "<skill in English>", "goals": ["<goal in the output language>", "..."],
     "resources": [{"title": "<copied from input>", "url": "<copied from input>"}],
     "outcome": "<what the student can show at the end of the week, in the output language>"}
  ]
}

Rules:
- Exactly `weeks` entries, week 1..N. Must-have gaps first, then nice-to-have, then a portfolio/project week near the end.
- Resources ONLY from the input lists (copy title and url exactly); never invent links. If a skill has no resource, use an empty list.
- Goals are concrete and small enough for 6 to 8 hours a week.
