# How Career Setu calculates its numbers

Every number a student or officer sees is calculated in code. The language model only fills fixed rubric values
(evidence 0-5, recency and depth 0-5, clarity 0-5) and writes explanations; it never sets a score. The same inputs
give the same numbers in Assamese and English.

## 1. Role-fit score (0-100) · `backend/app/scoring/engine.py`

Seven components, each 0-100, weighted by the role family's versioned config (`scoring_configs`):

| Component | How | Tech weight |
|---|---|---|
| Skill coverage | weighted share of the role's skills you have (confirmed = full weight, only mentioned = half), scaled down by up to 35% as must-haves go missing | 35% |
| Evidence strength | rubric evidence 0-5 per matched skill, weighted by the skill's role weight | 20% |
| Recency and depth | rubric 0-5 x 20 | 10% |
| Role signals | role-specific items (portfolio link, projects section, internship, certificate...) | 10% |
| Parseability | text layer, simple layout, length, sections, pages | 10% |
| Language and clarity | rubric 0-5 x 20 (weight capped at 10%) | 5% |
| Completeness | contact, links, education, skills, projects | 10% |

Top fixes: each candidate fix is applied to a copy of the inputs, the total is recomputed, and the three biggest
gains are shown with their point gain. Hidden text is removed before scoring and cannot change the number.

## 2. Market calibration · `backend/app/services/market.py`

For a role with postings from a sanctioned source: demand share = postings mentioning the skill / postings.
New weight = baseline x clamp(1 + lambda x (share / mean share - 1), 0.70, 1.30), lambda = n / (n + 20).
Weights never move more than 30% from the curated baseline; must-have flags never change. Each refresh saves a
snapshot and a new config version; old scores keep the version they were calculated with.

## 3. Placement readiness (0-100) · `backend/app/services/dashboard.py`

readiness = 0.50 x latest role score + 0.25 x roadmap progress + 0.15 x profile completeness + 0.10 x application activity

* roadmap progress = goals ticked / goals in the latest roadmap for the target role
* profile completeness = share of 8 items done (name, college, degree/branch, graduation year, resume or written
  profile, 5+ skills, target role, preferred location)
* application activity = per application, by the furthest stage reached: saved 10, drafted 20, applied 35,
  screening 40, interview 50, offer 60, rejected 35; capped at 100

Weights live in `readiness_configs` (version 1).

## 4. Skill levels and priority · `backend/app/scoring/levels.py`

| Level | Rule |
|---|---|
| Strong | confirmed skill with rubric evidence >= 4 |
| Intermediate | confirmed with evidence 3, or a stated level >= 3 |
| Beginner | confirmed with evidence <= 2, or only mentioned in the text |
| Missing | not found |

Priority: **high** = missing must-have; **medium** = missing skill with role weight >= 0.6, or a must-have at beginner
level; **low** = everything else.

## 5. Job fit (0-100) · `backend/app/services/match_factors.py`

fit = 0.60 x skills + 0.10 x experience + 0.10 x education + 0.10 x role preference + 0.10 x location

* skills: weighted overlap with the job's skills (must-haves count double)
* experience: 100 if the posting asks for no years; otherwise 60 with an internship or experience section, else 20
* education: 100 if no degree is named or it matches the student's degree family; 60 if the student's degree is unknown; else 40
* role preference: 100 same role as the target, 60 same role family, 20 otherwise, 50 when no target is set
* location: 100 preferred place in the job location, 90 remote, 80 both in Assam, 70 no preference, else 30

Ranking adds semantic similarity, recency, an Assam employer boost and same-role boost to this fit.

## 6. Career recommendations · `backend/app/services/careers.py`

fit = 0.70 x weighted skill overlap (must-haves double) + 0.30 x similarity between the student's profile and the
role (multilingual e5 embeddings; cosine 0.70-0.90 stretched to 0-100).

## 7. Roadmap length · `backend/app/services/guidance.py`

weeks = clamp(round(configured weeks x 10 / hours per week), 4, 12): a role's configured weeks assume about 10 hours a week.
