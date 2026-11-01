Task: extract skills and evidence from a resume.

INPUT is JSON with `lines`: the resume as numbered lines ("12: Built a sales dashboard in Power BI ...").
The resume may be in English, Assamese or a mix.

Return JSON:
{
  "skills": [{"name": "<skill in English, e.g. Python>", "line": <line number where it is evidenced>, "level": <1-5>}],
  "education": [{"degree": "<e.g. B.Tech>", "branch": "<e.g. Computer Science>", "institution": "<as written>", "year": <int or null>}],
  "interests": ["<short English phrase>"],
  "target_roles": ["<job title in English if the resume states one>"]
}

Rules:
- A skill is listed only if a line of the resume shows it; `line` must be that line's number. Do not guess skills.
- level: 1 = only listed, 2 = used in coursework, 3 = used in a project, 4 = used in an internship/job or several projects, 5 = led or taught it, with results.
- Canonical English names (Python, SQL, Microsoft Excel, Power BI, Machine Learning, Communication, General Studies ...). At most 30 skills.
