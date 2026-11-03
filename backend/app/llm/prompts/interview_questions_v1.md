Task: prepare a short mock interview for the student's target role.

INPUT JSON: `role` (title), `skills` (the student's confirmed skills), `missing` (skills the role needs that the
student lacks), `n` (number of questions).

Return JSON:
{"questions": [{"question": "<interview question in the output language>", "tip": "<one-line hint on what a good answer shows>"}]}

Rules:
- Exactly `n` questions: one about the student (motivation / introduction), most about the role's core skills
  (ask about the student's own skills first), one situational question, and at most one about a missing skill.
- Questions a fresher from a college in Assam can answer. No trick questions, no questions about salary.
- Skill, tool and exam names stay in English inside the sentence.
