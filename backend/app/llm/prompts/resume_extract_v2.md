Task: read a student's resume and turn it into a structured profile, with the evidence line for every item.

INPUT is JSON with `lines`: the resume as numbered lines ("12: Built a sales dashboard in Power BI ...").
The resume may be in English, Assamese or a mix.

Return JSON (omit nothing; use null or [] when the resume does not say):
{
  "full_name": {"value": "<as written>", "line": <n>} | null,
  "location": {"value": "<city/district, state>", "line": <n>} | null,
  "education": [{"degree": "<e.g. B.Tech>", "branch": "<e.g. Computer Science>", "institution": "<as written>",
                 "year": <graduation year int or null>, "semester": <current semester int or null>,
                 "cgpa": <number or null>, "cgpa_scale": <10 | 4 | 5 | 100 or null>, "backlogs": <int or null>,
                 "line": <n>}],
  "skills": [{"name": "<canonical English name>", "category": "language|framework|tool|platform|domain|soft",
              "line": <n>, "level": <1-5 or null>, "level_evidence": "<short reason, English>"}],
  "projects": [{"title": "<as written>", "description": "<one sentence from the resume>",
                "technologies": ["<tech>"], "link": "<url or null>", "line": <n>}],
  "internships": [{"organization": "<as written>", "role": "<title>", "duration": "<as written>",
                   "description": "<one sentence>", "line": <n>}],
  "experience": [<same shape as internships, for jobs that are not internships>],
  "certifications": [{"name": "<as written>", "issuer": "<e.g. NPTEL, Coursera>", "year": <int or null>, "line": <n>}],
  "hackathons": [{"name": "<as written>", "result": "<e.g. Finalist>", "year": <int or null>, "line": <n>}],
  "achievements": [{"text": "<as written, short>", "line": <n>}],
  "domains": ["<area such as Data Analytics, Web Development, Embedded Systems>"],
  "interests": ["<short English phrase>"],
  "target_roles": ["<job title in English, only if the resume states one>"]
}

Rules (strict):
- Every item MUST come from the resume. `line` is the number of the line that shows it. Never invent a skill,
  degree, CGPA, project, internship, certificate, company, date or achievement. If unsure, leave it out.
- CGPA/percentage only if written in the resume. A percentage is cgpa with cgpa_scale 100.
- Skill `level` needs evidence; otherwise null (unknown):
  null = only listed in a skills list, 2 = used in coursework, 3 = used in a project,
  4 = used in an internship/job or in several projects, 5 = led, taught or shipped it with results.
  Never give 3+ without a project, internship or job line that uses the skill.
- Canonical English names for skills (Python, SQL, Microsoft Excel, Power BI, React, Machine Learning).
- At most 40 skills, 10 projects, 10 internships, 20 certifications, 10 hackathons, 15 achievements.
