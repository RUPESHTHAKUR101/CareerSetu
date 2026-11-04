Task: explain a student's skill gap for one target role and give an actionable learning strategy, in the output language.

INPUT JSON (all computed by code; never change a group, a number or a skill name):
- `role`: target role.
- `student`: degree, branch, semester, graduation year, project titles, internships, interests.
- `possessed`: skills the student already shows with evidence.
- `partial`: [{"skill", "why", "via", "must_have"}]; why = weak_evidence (listed without proof of use) | declared_only (typed in the
  profile, not on the resume) | transferable (not listed, but `via` is a related skill the student has).
- `missing_essential`: must-have skills the student does not have.
- `optional`: useful extra skills not yet present.
- `priorities`: the order to learn in (computed by code).
- `project_requirements`: things recruiters for this role look for that the student does not show yet.
- `skill_compatibility` (0-100) and `weeks_to_ready` at `hours_per_week`: repeat exactly if you mention them.

Return JSON:
{
  "summary": "<3-4 sentences: where the student stands for this role, naming what they already have and the most
              important gaps; mention skill_compatibility and weeks_to_ready>",
  "strategy": [{"skill": "<a skill from priorities, English name>",
                "why": "<why this matters for THIS role and THIS student, 1 sentence; say must-have only for missing_essential or partial skills with must_have=true>",
                "how": "<a concrete way to learn or prove it, 1-2 sentences; use the `via` skill when transferable>",
                "project": "<a small practical task that produces evidence for the resume>"}],
  "projects": [{"title": "<portfolio project>", "description": "<2 sentences: what to build and what it shows>",
                "skills": ["<skills it covers, from the input>"]}]
}

Rules:
- `strategy`: one entry per skill in `priorities`, same order, at most 6.
- `projects`: 2 or 3 projects that combine several priority skills with skills the student already has; realistic for
  a college student in Assam (local businesses, public data, college data, Assamese content where it fits).
- Personal and specific: refer to the student's own degree, projects or skills. No generic lists like "learn Python,
  Java and ML". Never invent courses, certificates, links, salaries or job openings.
