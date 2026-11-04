"""Request bodies for /api/v1. Every text field is NFC-normalised (validators) before it reaches a service."""
from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, EmailStr, Field, field_validator

from ..core.text import nfc

Lang = Literal["as", "en"]


class _NFC(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _nfc(cls, v):
        return nfc(v)


def _web_link(v: str) -> str:
    """Only http(s) links with a host: a javascript: or data: link would run code when a student clicks it."""
    url = str(v).strip()
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or " " in url:
        raise ValueError("must be an http or https link")
    return url


class RegisterIn(_NFC):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str | None = Field(default=None, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    preferred_lang: Lang = "en"
    institution_id: str | None = None
    consent_ai_processing: bool = False
    consent_share_with_placement_cell: bool = False

    @field_validator("full_name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name is empty")
        return v.strip()


class DemoIn(_NFC):
    full_name: str = Field(default="Demo student", min_length=2, max_length=60)
    preferred_lang: Lang = "en"


class FirebaseIn(BaseModel):
    id_token: str = Field(min_length=20, max_length=8192)
    preferred_lang: Lang = "en"
    consent_ai_processing: bool = False
    consent_share_with_placement_cell: bool = False


class VerifyEmailIn(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ForgotIn(_NFC):
    email: EmailStr


class ResetIn(_NFC):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class LoginIn(_NFC):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class MePatch(_NFC):
    full_name: str | None = Field(default=None, max_length=120)
    preferred_lang: Lang | None = None
    institution_id: str | None = None
    degree: str | None = Field(default=None, max_length=80)
    branch: str | None = Field(default=None, max_length=80)
    grad_year: int | None = Field(default=None, ge=1990, le=2100)
    interests: list[str] | None = None
    target_role_ids: list[str] | None = None
    location_pref: str | None = Field(default=None, max_length=80)


class ConsentIn(BaseModel):
    purpose: Literal["ai_processing", "share_with_placement_cell"]
    granted: bool


class ProfileTextIn(_NFC):
    text: str = Field(min_length=5, max_length=4000)
    lang: Lang | None = None
    label: str | None = Field(default=None, max_length=80)


class JobDiscoverIn(BaseModel):
    kind: str | None = Field(default=None, pattern="^(internship|full_time|part_time|contract)$")
    force: bool = False      # bypass the 20-minute per-query cache ("Refresh now")


class JobImportIn(BaseModel):
    url: str = Field(min_length=4, max_length=500)


class ResumePatch(_NFC):
    label: str | None = Field(default=None, max_length=80)


class SkillItem(_NFC):
    skill_id: str | None = None
    name: str | None = None
    confirmed: bool = True
    level: int | None = Field(default=None, ge=1, le=5)
    evidence_line: str | None = None


class SkillsPatch(BaseModel):
    skills: list[SkillItem] = []
    remove: list[str] = []


class ScoreIn(BaseModel):
    role_id: str
    job_id: str | None = None
    resume_id: str | None = None
    lang: Lang | None = None


class RoadmapIn(BaseModel):
    role_id: str
    score_id: str | None = None
    lang: Lang | None = None
    hours_per_week: Literal[5, 10, 15, 20] | None = None


class ChatSessionIn(BaseModel):
    lang: Lang | None = None


class CounsellorIn(_NFC):
    content: str = Field(min_length=1, max_length=2000)
    lang: Lang | None = None
    session_id: str | None = None
    page: str | None = Field(default=None, max_length=120)


class ChatMessageIn(_NFC):
    content: str = Field(min_length=1, max_length=2000)
    lang: Lang | None = None


class DraftIn(_NFC):
    job_id: str | None = None
    company: str | None = Field(default=None, max_length=160)   # target a company without a specific opening
    title: str | None = Field(default=None, max_length=160)
    recipient: str | None = Field(default=None, max_length=120)
    draft_type: Literal["cover_letter", "cold_email", "linkedin_note", "referral_request", "follow_up",
                        "thank_you"] = "cover_letter"
    tone: Literal["formal", "warm", "concise", "friendly"] = "formal"
    lang: Lang | None = None


class TranslitIn(_NFC):
    text: str = Field(min_length=1, max_length=64)
    lang: Literal["as"] = "as"
    topk: int = Field(default=4, ge=1, le=8)


class TranslitAcceptIn(_NFC):
    roman: str = Field(min_length=1, max_length=64)
    assamese: str = Field(min_length=1, max_length=64)


class AdminJobIn(_NFC):
    title: str = Field(min_length=2, max_length=160)
    company: str = Field(min_length=2, max_length=160)
    location: str | None = Field(default=None, max_length=120)
    description: str = Field(min_length=20, max_length=8000)
    original_url: str = Field(min_length=8, max_length=500)
    role_id: str | None = None
    lang: Lang = "en"
    is_assam: bool = True

    @field_validator("original_url")
    @classmethod
    def _safe_link(cls, v: str) -> str:
        return _web_link(v)


class ApplicationIn(BaseModel):
    job_id: str
    stage: Literal["saved", "drafted", "applied", "screening", "interview", "offer", "rejected"] = "saved"
    notes: str | None = Field(default=None, max_length=2000)
    deadline: str | None = None


class ProgressIn(BaseModel):
    week: int = Field(ge=1, le=52)
    goal_index: int = Field(ge=0, le=50)
    done: bool = True


class InterviewQIn(BaseModel):
    role_id: str | None = None
    lang: Lang | None = None


class InterviewFeedbackIn(_NFC):
    role_id: str | None = None
    question: str = Field(min_length=3, max_length=500)
    tip: str = Field(default="", max_length=300)
    answer: str = Field(min_length=1, max_length=2000)
    lang: Lang | None = None


# ── Full student profile (Complete Your Profile) ────────────────────────────
Short = Field(default=None, max_length=160)


def _clean_list(v, limit: int = 30, size: int = 80) -> list[str]:
    out: list[str] = []
    for x in v or []:
        x = " ".join(str(x).split())[:size]
        if x and x.lower() not in {o.lower() for o in out}:
            out.append(x)
    return out[:limit]


class ProjectItem(_NFC):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1500)
    technologies: list[str] = []
    link: str | None = Field(default=None, max_length=300)

    @field_validator("link")
    @classmethod
    def _safe_project_link(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if not v:
            return None
        return _web_link(v if "://" in v or ":" in v.split("/")[0] else f"https://{v}")   # students often type github.com/me

    @field_validator("technologies", mode="after")
    @classmethod
    def _tech(cls, v):
        return _clean_list(v, 20, 60)


class ExperienceItem(_NFC):
    organization: str = Field(min_length=1, max_length=160)
    role: str | None = Short
    duration: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1500)


class CertificationItem(_NFC):
    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Short
    year: int | None = Field(default=None, ge=1990, le=2100)


class HackathonItem(_NFC):
    name: str = Field(min_length=1, max_length=200)
    result: str | None = Short
    year: int | None = Field(default=None, ge=1990, le=2100)


class ProfileIn(_NFC):
    """PUT /profile. Every field optional: only fields sent are changed; send null to clear one."""
    # personal
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20, pattern=r"^[+0-9 ()-]{7,20}$")
    location: str | None = Field(default=None, max_length=120)
    preferred_lang: Lang | None = None
    # academic
    university: str | None = Short
    institution_id: str | None = None
    branch: str | None = Field(default=None, max_length=80)
    degree: str | None = Field(default=None, max_length=80)
    current_semester: int | None = Field(default=None, ge=1, le=12)
    grad_year: int | None = Field(default=None, ge=1990, le=2100)
    cgpa: float | None = Field(default=None, ge=0, le=100)
    cgpa_scale: Literal[4, 5, 10, 100] | None = None
    backlogs: int | None = Field(default=None, ge=0, le=60)
    # technical
    programming_languages: list[str] | None = None
    technical_skills: list[str] | None = None
    frameworks: list[str] | None = None
    tools: list[str] | None = None
    platforms: list[str] | None = None
    interests: list[str] | None = None
    domains: list[str] | None = None
    # professional
    internships: list[ExperienceItem] | None = Field(default=None, max_length=20)
    projects: list[ProjectItem] | None = Field(default=None, max_length=30)
    certifications: list[CertificationItem] | None = Field(default=None, max_length=40)
    hackathons: list[HackathonItem] | None = Field(default=None, max_length=30)
    achievements: list[str] | None = None
    experience: list[ExperienceItem] | None = Field(default=None, max_length=20)
    # career preferences
    preferred_roles: list[str] | None = None
    target_role_ids: list[str] | None = Field(default=None, max_length=3)
    industries: list[str] | None = None
    companies: list[str] | None = None
    job_type: Literal["internship", "full_time", "both"] | None = None
    work_locations: list[str] | None = None
    # autofill bookkeeping: fields the student has now checked (their "uncertain" flag is cleared)
    verified_fields: list[str] | None = None

    @field_validator("programming_languages", "technical_skills", "frameworks", "tools", "platforms", "interests",
                     "domains", "preferred_roles", "industries", "companies", "work_locations", mode="after")
    @classmethod
    def _lists(cls, v):
        return None if v is None else _clean_list(v)

    @field_validator("achievements", mode="after")
    @classmethod
    def _ach(cls, v):
        return None if v is None else _clean_list(v, 30, 300)


class AutofillIn(BaseModel):
    resume_id: str | None = None
