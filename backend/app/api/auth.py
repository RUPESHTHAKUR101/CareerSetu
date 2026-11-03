"""Identity, profile, language and consent (module M1)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.deps import audit, current_user, latest_consent
from ..core.errors import AppError
from ..core.ratelimit import check_login, check_register, note_login_failure
from ..core.security import (
    create_access_token, create_refresh_token, decode_token, hash_password, hash_token, verify_password,
)
from ..models import (
    Application, ChatSession, Consent, Institution, OutreachDraft, RefreshToken, Resume, ResumeScore, Roadmap, StudentProfile, User,
)
from ..schemas.api import ConsentIn, LoginIn, MePatch, RefreshIn, RegisterIn

router = APIRouter()
POLICY_VERSION = "2026-11-01"


def _id(value: str, field: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError as exc:
        raise AppError("validation_error", detail=field) from exc


def _tokens(db: Session, user: User, family: str | None = None) -> dict:
    refresh, jti, exp = create_refresh_token(str(user.id), family)
    fam = decode_token(refresh, "refresh")["fam"]
    db.add(RefreshToken(jti_hash=hash_token(jti), user_id=user.id, family=fam, expires_at=exp))
    db.commit()
    return {"access_token": create_access_token(str(user.id), user.role), "refresh_token": refresh, "token_type": "bearer",
            "user": me_view(db, user)}


def me_view(db: Session, user: User) -> dict:
    prof = db.get(StudentProfile, user.id)
    inst = db.get(Institution, user.institution_id) if user.institution_id else None
    return {
        "id": str(user.id), "email": user.email, "full_name": user.full_name, "role": user.role,
        "preferred_lang": user.preferred_lang,
        "institution": {"id": str(inst.id), "name_en": inst.name_en, "name_as": inst.name_as} if inst else None,
        "consents": {p: latest_consent(db, user.id, p) for p in ("ai_processing", "share_with_placement_cell")},
        "profile": ({"degree": prof.degree, "branch": prof.branch, "grad_year": prof.grad_year, "bio_text": prof.bio_text,
                     "bio_lang": prof.bio_lang, "interests": prof.interests or [],
                     "target_role_ids": [str(r) for r in (prof.target_role_ids or [])],
                     "location_pref": prof.location_pref} if prof else None),
    }


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    check_register(request.client.host if request.client else "unknown")
    if db.execute(select(User).where(User.email == body.email)).scalar_one_or_none():
        raise AppError("email_taken")
    inst_id = _id(body.institution_id, "institution_id") if body.institution_id else None
    if inst_id and not db.get(Institution, inst_id):
        raise AppError("validation_error", detail="institution_id")
    user = User(email=body.email, password_hash=hash_password(body.password), full_name=body.full_name.strip(),
                preferred_lang=body.preferred_lang, institution_id=inst_id, role="student")
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user.id))
    db.add(Consent(user_id=user.id, purpose="ai_processing", granted=body.consent_ai_processing, policy_version=POLICY_VERSION))
    db.add(Consent(user_id=user.id, purpose="share_with_placement_cell", granted=body.consent_share_with_placement_cell,
                   policy_version=POLICY_VERSION))
    db.commit()
    return _tokens(db, user)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    check_login(body.email)
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    if not user or user.deleted_at is not None or not verify_password(body.password, user.password_hash):
        note_login_failure(body.email)
        raise AppError("invalid_credentials")
    return _tokens(db, user)


@router.post("/auth/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    try:
        claims = decode_token(body.refresh_token, "refresh")
    except jwt.ExpiredSignatureError as exc:
        raise AppError("token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("unauthorized") from exc
    row = db.get(RefreshToken, hash_token(claims["jti"]))
    if not row:
        raise AppError("unauthorized")
    if row.revoked_at is not None:
        # Reuse of a rotated token: revoke the whole family (stolen token defence).
        db.execute(update(RefreshToken).where(RefreshToken.family == row.family).values(revoked_at=datetime.now(UTC)))
        db.commit()
        raise AppError("unauthorized")
    row.revoked_at = datetime.now(UTC)
    user = db.get(User, row.user_id)
    if not user or user.deleted_at is not None:
        raise AppError("unauthorized")
    return _tokens(db, user, row.family)


@router.post("/auth/logout")
def logout(body: RefreshIn, db: Session = Depends(get_db)):
    try:
        claims = decode_token(body.refresh_token, "refresh")
        row = db.get(RefreshToken, hash_token(claims["jti"]))
        if row:
            db.execute(update(RefreshToken).where(RefreshToken.family == row.family).values(revoked_at=datetime.now(UTC)))
            db.commit()
    except jwt.InvalidTokenError:
        pass
    return {"ok": True}


@router.get("/me")
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return me_view(db, user)


@router.patch("/me")
def patch_me(body: MePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if "full_name" in data and data["full_name"]:
        user.full_name = data["full_name"].strip()
    if data.get("preferred_lang"):
        user.preferred_lang = data["preferred_lang"]
    if "institution_id" in data:
        user.institution_id = _id(data["institution_id"], "institution_id") if data["institution_id"] else None
    prof = db.get(StudentProfile, user.id)
    if prof is None and user.role == "student":
        prof = StudentProfile(user_id=user.id)
        db.add(prof)
    if prof is not None:
        for k in ("degree", "branch", "grad_year", "location_pref"):
            if k in data:
                setattr(prof, k, data[k])
        if "interests" in data and data["interests"] is not None:
            prof.interests = [i[:60] for i in data["interests"]][:10]
        if "target_role_ids" in data and data["target_role_ids"] is not None:
            prof.target_role_ids = [_id(r, "target_role_ids") for r in data["target_role_ids"]][:3]
        prof.updated_at = datetime.now(UTC)
    db.commit()
    return me_view(db, user)


@router.post("/consents")
def set_consent(body: ConsentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.add(Consent(user_id=user.id, purpose=body.purpose, granted=body.granted, policy_version=POLICY_VERSION))
    audit(db, user.id, "consent.set", body.purpose, {"granted": body.granted})
    db.commit()
    return me_view(db, user)


@router.get("/me/export")
def export_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """DPDP access right: everything we hold about the student, as JSON."""
    resumes = db.execute(select(Resume).where(Resume.user_id == user.id)).scalars().all()
    rids = [r.id for r in resumes]
    scores = db.execute(select(ResumeScore).where(ResumeScore.resume_id.in_(rids))).scalars().all() if rids else []
    from ..models import ChatMessage, ResumeSkill, SkillTaxonomy
    skills: dict = {}
    if rids:
        for rs, name in db.execute(select(ResumeSkill, SkillTaxonomy.name_en).join(
                SkillTaxonomy, SkillTaxonomy.id == ResumeSkill.skill_id).where(ResumeSkill.resume_id.in_(rids))).all():
            skills.setdefault(rs.resume_id, []).append({"skill": name, "evidence_line": rs.evidence_line,
                                                        "level": rs.level, "confirmed": rs.confirmed})
    sessions = db.execute(select(ChatSession).where(ChatSession.user_id == user.id)).scalars().all()
    messages: dict = {}
    if sessions:
        for m in db.execute(select(ChatMessage).where(ChatMessage.session_id.in_([s.id for s in sessions]))
                            .order_by(ChatMessage.id)).scalars():
            messages.setdefault(m.session_id, []).append({"sender": m.sender, "content": m.content, "lang": m.lang,
                                                          "created_at": m.created_at.isoformat() if m.created_at else None})
    out = {
        "user": me_view(db, user),
        "resumes": [{"id": str(r.id), "label": r.label, "file_name": r.file_name, "is_current": r.is_current,
                     "created_at": r.created_at.isoformat(), "raw_text": r.raw_text, "skills": skills.get(r.id, [])}
                    for r in resumes],
        "scores": [{"id": str(s.id), "resume_id": str(s.resume_id), "role_id": str(s.role_id), "total": float(s.total),
                    "created_at": s.created_at.isoformat() if s.created_at else None} for s in scores],
        "roadmaps": [{"id": str(r.id), "lang": r.lang, "plan": r.plan}
                     for r in db.execute(select(Roadmap).where(Roadmap.user_id == user.id)).scalars()],
        "chat_sessions": [{"id": str(s.id), "lang": s.lang, "messages": messages.get(s.id, [])} for s in sessions],
        "applications": [{"id": str(x.id), "job_id": str(x.job_id), "stage": x.stage, "notes": x.notes,
                          "deadline": x.deadline.isoformat() if x.deadline else None}
                         for x in db.execute(select(Application).where(Application.user_id == user.id)).scalars()],
        "consents": [{"purpose": x.purpose, "granted": x.granted, "policy_version": x.policy_version,
                      "created_at": x.created_at.isoformat() if x.created_at else None}
                     for x in db.execute(select(Consent).where(Consent.user_id == user.id).order_by(Consent.created_at)).scalars()],
        "drafts": [{"id": str(d.id), "body": d.body}
                   for d in db.execute(select(OutreachDraft).where(OutreachDraft.user_id == user.id)).scalars()],
    }
    audit(db, user.id, "data.export", f"user:{user.id}")
    db.commit()
    return out


@router.delete("/me")
def delete_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Soft delete now (deleted_at); a scheduled job hard-deletes within the retention window (spec 16)."""
    user.deleted_at = datetime.now(UTC)
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id).values(revoked_at=datetime.now(UTC)))
    audit(db, user.id, "data.delete", f"user:{user.id}")
    db.commit()
    return {"ok": True}


@router.get("/institutions")
def institutions(db: Session = Depends(get_db)):
    return [{"id": str(i.id), "name_en": i.name_en, "name_as": i.name_as, "district": i.district}
            for i in db.execute(select(Institution).order_by(Institution.name_en)).scalars()]
