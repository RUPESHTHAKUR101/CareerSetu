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
