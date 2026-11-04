"""Pydantic schemas every LLM JSON response is validated against (spec 11 conventions)."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class ExtractedSkill(BaseModel):
    name: str
    line: int | None = None
    level: int = Field(default=2, ge=1, le=5)

    @field_validator("level", mode="before")
    @classmethod
    def _clamp(cls, v):
        try:
            return max(1, min(5, int(v)))
        except (TypeError, ValueError):
            return 2


class EducationItem(BaseModel):
    degree: str | None = None
    branch: str | None = None
    institution: str | None = None
    year: int | None = None


class ResumeExtract(BaseModel):
    skills: list[ExtractedSkill] = []
    education: list[EducationItem] = []
    interests: list[str] = []
    target_roles: list[str] = []


class ProfileSkill(BaseModel):
    name: str
    evidence: str | None = None


class ProfileFromText(BaseModel):
    degree: str | None = None
    branch: str | None = None
    institution: str | None = None
    grad_year: int | None = None
    skills: list[ProfileSkill] = []
    interests: list[str] = []
    target_role_id: str | None = None
    summary_en: str | None = None


class ScoreRubric(BaseModel):
    evidence: dict[str, int] = {}
    recency_depth: int = Field(ge=0, le=5)
    clarity: int = Field(ge=0, le=5)

    @field_validator("evidence")
    @classmethod
    def _clamp_evidence(cls, v: dict) -> dict:
        return {str(k): max(0, min(5, int(x))) for k, x in v.items()}


class Resource(BaseModel):
    title: str
    url: str


class RoadmapWeek(BaseModel):
    week: int
    focus: str
    goals: list[str]
    resources: list[Resource] = []
    outcome: str = ""


class RoadmapOut(BaseModel):
    summary: str
    plan: list[RoadmapWeek]


class JobReason(BaseModel):
    id: str
    reason: str


class JobReasons(BaseModel):
    reasons: list[JobReason]


class Claim(BaseModel):
    claim: str
    line: int | None = None


class DraftOut(BaseModel):
    body: str
    claims: list[Claim]


class TranslitOut(BaseModel):
    candidates: list[str]


class OutreachOut(BaseModel):
    subject: str | None = None
    body: str
    claims: list[Claim]


class CareerReason(BaseModel):
    id: str
    reason: str


class CareerReasons(BaseModel):
    reasons: list[CareerReason]


class InterviewQuestion(BaseModel):
    question: str
    tip: str = ""


class InterviewQuestions(BaseModel):
    questions: list[InterviewQuestion] = Field(min_length=1, max_length=8)


class InterviewFeedback(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str
    better_answer: str = ""

    @field_validator("rating", mode="before")
    @classmethod
    def _clamp(cls, v):
        try:
            return max(1, min(5, int(v)))
        except (TypeError, ValueError):
            return 3


# ── Resume extraction v2: the whole profile, every item with its evidence line ──
def _int_or_none(v):
    try:
        return None if v in (None, "") else int(float(v))
    except (TypeError, ValueError):
        return None


def _num_or_none(v):
    try:
        return None if v in (None, "") else float(str(v).replace("%", "").strip())
    except (TypeError, ValueError):
        return None


class _Lined(BaseModel):
    line: int | None = None

    @field_validator("line", mode="before")
    @classmethod
    def _line(cls, v):
        return _int_or_none(v)


class Valued(_Lined):
    value: str


class EducationV2(_Lined):
    degree: str | None = None
    branch: str | None = None
    institution: str | None = None
    year: int | None = None
    semester: int | None = None
    cgpa: float | None = None
    cgpa_scale: float | None = None
    backlogs: int | None = None

    @field_validator("year", "semester", "backlogs", mode="before")
    @classmethod
    def _ints(cls, v):
        return _int_or_none(v)

    @field_validator("cgpa", "cgpa_scale", mode="before")
    @classmethod
    def _nums(cls, v):
        return _num_or_none(v)


class SkillV2(_Lined):
    name: str
    category: str | None = None
    level: int | None = None
    level_evidence: str | None = None

    @field_validator("level", mode="before")
    @classmethod
    def _lvl(cls, v):
        v = _int_or_none(v)
        return None if v is None else max(1, min(5, v))


class ProjectV2(_Lined):
    title: str
    description: str | None = None
    technologies: list[str] = []
    link: str | None = None


class ExperienceV2(_Lined):
    organization: str
    role: str | None = None
    duration: str | None = None
    description: str | None = None


class CertificationV2(_Lined):
    name: str
    issuer: str | None = None
    year: int | None = None

    @field_validator("year", mode="before")
    @classmethod
    def _y(cls, v):
        return _int_or_none(v)


class HackathonV2(_Lined):
    name: str
    result: str | None = None
    year: int | None = None

    @field_validator("year", mode="before")
    @classmethod
    def _y(cls, v):
        return _int_or_none(v)


class AchievementV2(_Lined):
    text: str


class ResumeExtractV2(BaseModel):
    full_name: Valued | None = None
    location: Valued | None = None
    education: list[EducationV2] = []
    skills: list[SkillV2] = []
    projects: list[ProjectV2] = []
    internships: list[ExperienceV2] = []
    experience: list[ExperienceV2] = []
    certifications: list[CertificationV2] = []
    hackathons: list[HackathonV2] = []
    achievements: list[AchievementV2] = []
    domains: list[str] = []
    interests: list[str] = []
    target_roles: list[str] = []

    @field_validator("full_name", "location", mode="before")
    @classmethod
    def _valued(cls, v):
        if isinstance(v, str):
            return {"value": v} if v.strip() else None
        if isinstance(v, dict) and not (v.get("value") or "").strip():
            return None
        return v

    @field_validator("achievements", mode="before")
    @classmethod
    def _ach(cls, v):
        return [{"text": x} if isinstance(x, str) else x for x in (v or [])]


# ── Skill gap, career advice, phased roadmap ────────────────────────────────
def _str_list(v) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()]


class StrategyItem(BaseModel):
    skill: str
    why: str = ""
    how: str = ""
    project: str = ""


class GapProject(BaseModel):
    title: str
    description: str = ""
    skills: list[str] = []

    @field_validator("skills", mode="before")
    @classmethod
    def _s(cls, v):
        return _str_list(v)


class SkillGapOut(BaseModel):
    summary: str
    strategy: list[StrategyItem] = []
    projects: list[GapProject] = []


class CareerAdviceItem(BaseModel):
    id: str
    why: str = ""
    have: str = ""
    missing: str = ""
    learn_next: list[str] = []
    projects: list[str] = []
    target_roles: list[str] = []
    timeline: str = ""

    @field_validator("learn_next", "projects", "target_roles", mode="before")
    @classmethod
    def _l(cls, v):
        return _str_list(v)


class CareerAdvice(BaseModel):
    roles: list[CareerAdviceItem]


PHASE_KEYS = ("foundation", "core_skills", "practice", "portfolio", "interview", "placement")


class RoadmapPhase(BaseModel):
    phase: int
    key: str | None = None
    title: str
    objectives: list[str] = []
    topics: list[str] = []
    resources: list[Resource] = []
    exercises: list[str] = []
    projects: list[str] = []
    tasks: list[str] = Field(min_length=1)
    outcomes: list[str] = []

    @field_validator("objectives", "topics", "exercises", "projects", "tasks", "outcomes", mode="before")
    @classmethod
    def _l(cls, v):
        return _str_list(v)

    @field_validator("resources", mode="before")
    @classmethod
    def _r(cls, v):
        return [r for r in (v or []) if isinstance(r, dict) and r.get("url") and r.get("title")]


class RoadmapV2(BaseModel):
    summary: str
    phases: list[RoadmapPhase] = Field(min_length=6, max_length=6)
