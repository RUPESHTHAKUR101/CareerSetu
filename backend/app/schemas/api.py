"""Request bodies for /api/v1. Every text field is NFC-normalised (validators) before it reaches a service."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from ..core.text import nfc

Lang = Literal["as", "en"]


class _NFC(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _nfc(cls, v):
        return nfc(v)


class RegisterIn(_NFC):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    preferred_lang: Lang = "en"
    institution_id: str | None = None
    consent_ai_processing: bool = False
    consent_share_with_placement_cell: bool = False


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


class ChatSessionIn(BaseModel):
    lang: Lang | None = None


class ChatMessageIn(_NFC):
    content: str = Field(min_length=1, max_length=2000)
    lang: Lang | None = None


class DraftIn(BaseModel):
    job_id: str
    draft_type: Literal["cover_letter", "cold_email"] = "cover_letter"
    tone: Literal["formal", "friendly"] = "formal"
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


class ApplicationIn(BaseModel):
    job_id: str
    stage: Literal["saved", "applied", "screening", "interview", "offer", "rejected"] = "saved"
    notes: str | None = Field(default=None, max_length=2000)
    deadline: str | None = None
