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
    full_name: str = Field(min_length=1, max_length=120)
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
