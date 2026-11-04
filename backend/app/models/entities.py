"""ORM models. The schema itself is owned by Alembic (alembic/versions/0001_initial.py); these mirror it."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger, Boolean, Date, ForeignKey, Integer, Numeric, SmallInteger, Text, text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, ENUM, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

EMBED_DIM = 768

LangCode = ENUM("as", "en", name="lang_code", create_type=False)
UserRole = ENUM("student", "placement_officer", "admin", name="user_role", create_type=False)
AppStage = ENUM("saved", "drafted", "applied", "screening", "interview", "offer", "rejected", name="app_stage", create_type=False)
TZ = TIMESTAMP(timezone=True)


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


def _created() -> Mapped[datetime]:
    return mapped_column(TZ, nullable=False, server_default=text("now()"))


class Base(DeclarativeBase):
    pass


# ── Identity ────────────────────────────────────────────────────────────────
class Institution(Base):
    __tablename__ = "institutions"
    id: Mapped[uuid.UUID] = _pk()
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_as: Mapped[str | None] = mapped_column(Text)
    district: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _pk()
    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(UserRole, nullable=False, server_default="student")
    preferred_lang: Mapped[str] = mapped_column(LangCode, nullable=False, server_default="en")
    institution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("institutions.id"))
    created_at: Mapped[datetime] = _created()
    deleted_at: Mapped[datetime | None] = mapped_column(TZ)
    email_verified_at: Mapped[datetime | None] = mapped_column(TZ)
    tokens_valid_from: Mapped[datetime | None] = mapped_column(TZ)


class EmailCode(Base):
    __tablename__ = "email_codes"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    used_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = _created()


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    degree: Mapped[str | None] = mapped_column(Text)
    branch: Mapped[str | None] = mapped_column(Text)
    grad_year: Mapped[int | None] = mapped_column(SmallInteger)
    bio_text: Mapped[str | None] = mapped_column(Text)
    bio_lang: Mapped[str | None] = mapped_column(LangCode)
    interests: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    target_role_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default=text("'{}'"))
    location_pref: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=text("now()"))
    phone: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    university: Mapped[str | None] = mapped_column(Text)
    current_semester: Mapped[int | None] = mapped_column(SmallInteger)
    cgpa: Mapped[float | None] = mapped_column(Numeric(5, 2))
    cgpa_scale: Mapped[float | None] = mapped_column(Numeric(5, 2))
    backlogs: Mapped[int | None] = mapped_column(SmallInteger)
    job_type: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    field_flags: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    profile_completed_at: Mapped[datetime | None] = mapped_column(TZ)


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created()


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    jti_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    family: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TZ, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = _created()


# ── Resume ──────────────────────────────────────────────────────────────────
class Resume(Base):
    __tablename__ = "resumes"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    file_key: Mapped[str | None] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(Text)
    file_name: Mapped[str | None] = mapped_column(Text)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    parsed: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    detected_lang: Mapped[str | None] = mapped_column(LangCode)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = _created()


class SkillTaxonomy(Base):
    __tablename__ = "skill_taxonomy"
    id: Mapped[uuid.UUID] = _pk()
    name_en: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name_as: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(Text)
    resources: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'"))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBED_DIM))


class SkillAlias(Base):
    __tablename__ = "skill_aliases"
    id: Mapped[uuid.UUID] = _pk()
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skill_taxonomy.id", ondelete="CASCADE"), nullable=False)
    alias: Mapped[str] = mapped_column(Text, nullable=False)
    script: Mapped[str] = mapped_column(Text, nullable=False)


class ResumeSkill(Base):
    __tablename__ = "resume_skills"
    resume_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skill_taxonomy.id"), primary_key=True)
    evidence_line: Mapped[str | None] = mapped_column(Text)
    level: Mapped[int | None] = mapped_column(SmallInteger)
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


# ── Roles and scoring ───────────────────────────────────────────────────────
class Role(Base):
    __tablename__ = "roles"
    id: Mapped[uuid.UUID] = _pk()
    title_en: Mapped[str] = mapped_column(Text, nullable=False)
    title_as: Mapped[str] = mapped_column(Text, nullable=False)
    role_family: Mapped[str] = mapped_column(Text, nullable=False)
    region: Mapped[str] = mapped_column(Text, nullable=False, server_default="IN")
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))


class RoleSkill(Base):
    __tablename__ = "role_skills"
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skill_taxonomy.id"), primary_key=True)
    weight: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False)
    must_have: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class RoleMarketSnapshot(Base):
    __tablename__ = "role_market_snapshots"
    id: Mapped[uuid.UUID] = _pk()
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    region: Mapped[str] = mapped_column(Text, nullable=False)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    skills: Mapped[list] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="curated")
    notes: Mapped[str | None] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    config_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()


class ScoringConfig(Base):
    __tablename__ = "scoring_configs"
    id: Mapped[uuid.UUID] = _pk()
    role_family: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    weights: Mapped[dict] = mapped_column(JSONB, nullable=False)


class ResumeScore(Base):
    __tablename__ = "resume_scores"
    id: Mapped[uuid.UUID] = _pk()
    resume_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("role_market_snapshots.id"))
    config_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("scoring_configs.id"), nullable=False)
    total: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    components: Mapped[dict] = mapped_column(JSONB, nullable=False)
    top_fixes: Mapped[list] = mapped_column(JSONB, nullable=False)
    explanation_as: Mapped[str | None] = mapped_column(Text)
    explanation_en: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


# ── Guidance ────────────────────────────────────────────────────────────────
class Roadmap(Base):
    __tablename__ = "roadmaps"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    score_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resume_scores.id", ondelete="SET NULL"))
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    gaps: Mapped[dict] = mapped_column(JSONB, nullable=False)
    plan: Mapped[list] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created()


class SkillGapAnalysis(Base):
    __tablename__ = "skill_gap_analyses"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    score_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resume_scores.id", ondelete="SET NULL"))
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created()


class CareerRecommendation(Base):
    __tablename__ = "career_recommendations"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created()


class InterviewAttempt(Base):
    __tablename__ = "interview_attempts"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"))
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    feedback: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    created_at: Mapped[datetime] = _created()


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    sender: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    drift_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()


# ── Jobs ────────────────────────────────────────────────────────────────────
class Company(Base):
    __tablename__ = "companies"
    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    website: Mapped[str | None] = mapped_column(Text)
    is_assam: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class JobSource(Base):
    __tablename__ = "job_sources"
    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    tier: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    terms_url: Mapped[str | None] = mapped_column(Text)
    rate_limit: Mapped[dict | None] = mapped_column(JSONB)


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[uuid.UUID] = _pk()
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job_sources.id"), nullable=False)
    company_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("companies.id"))
    role_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"))
    institution_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("institutions.id"))
    title: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(LangCode, nullable=False, server_default="en")
    original_url: Mapped[str] = mapped_column(Text, nullable=False)
    dedupe_hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    posted_at: Mapped[datetime | None] = mapped_column(TZ)
    fetched_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=text("now()"))
    expires_at: Mapped[datetime | None] = mapped_column(TZ)
    is_live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBED_DIM))
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))


class JobSkill(Base):
    __tablename__ = "job_skills"
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skill_taxonomy.id"), primary_key=True)
    must_have: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


# ── Action ──────────────────────────────────────────────────────────────────
class Application(Base):
    __tablename__ = "applications"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=False)
    stage: Mapped[str] = mapped_column(AppStage, nullable=False, server_default="saved")
    notes: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=text("now()"))


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id"))
    draft_type: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(LangCode, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    claims: Mapped[list] = mapped_column(JSONB, nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    created_at: Mapped[datetime] = _created()


class RoadmapProgress(Base):
    __tablename__ = "roadmap_progress"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roadmaps.id", ondelete="CASCADE"), nullable=False)
    week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    goal_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    done_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=text("now()"))


class ReadinessConfig(Base):
    __tablename__ = "readiness_configs"
    id: Mapped[uuid.UUID] = _pk()
    version: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    weights: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created()


class TranslitOverride(Base):
    __tablename__ = "translit_overrides"
    id: Mapped[uuid.UUID] = _pk()
    roman: Mapped[str] = mapped_column(Text, nullable=False)
    assamese: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="curated")
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class TranslitAccept(Base):
    """Who accepted which pair: one student counts once, however many times they tap it."""
    __tablename__ = "translit_accepts"
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    override_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("translit_overrides.id", ondelete="CASCADE"), primary_key=True)


# ── Ops ─────────────────────────────────────────────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(Text, nullable=False)
    target: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()


class LlmCache(Base):
    __tablename__ = "llm_cache"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    output: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created()


class LlmCall(Base):
    __tablename__ = "llm_calls"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    task: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(Text)
    lang: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    drift_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = _created()


class AssessmentSnapshot(Base):
    __tablename__ = "assessment_snapshots"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    score_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resume_scores.id", ondelete="SET NULL"))
    total: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    readiness: Mapped[float | None] = mapped_column(Numeric(5, 2))
    components: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    market_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("role_market_snapshots.id"))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime] = _created()


class MarketRun(Base):
    __tablename__ = "market_runs"
    id: Mapped[uuid.UUID] = _pk()
    started_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="queued")
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    postings: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    snapshots: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    changed: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'"))
    errors: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'"))
    started_at: Mapped[datetime] = mapped_column(TZ, nullable=False, server_default=text("now()"))
    finished_at: Mapped[datetime | None] = mapped_column(TZ)
