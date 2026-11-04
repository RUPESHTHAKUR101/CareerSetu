"""Identity, profile, language and consent (module M1)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.config import settings
from ..core.deps import any_user, audit, current_user, latest_consent
from ..core.errors import AppError
from ..core.firebase import verify_google_token
from ..core.ratelimit import check_forgot, check_login, check_register, note_login_failure
from ..core.security import (
    create_access_token, create_refresh_token, decode_token, hash_password, hash_token, verify_password,
)
from ..models import (
    Application, AuditLog, ChatSession, Consent, Institution, OutreachDraft, RefreshToken, Resume, ResumeScore, Roadmap, StudentProfile,
    User,
)
from ..schemas.api import (
    AutofillIn, ConsentIn, DemoIn, FirebaseIn, ForgotIn, LoginIn, MePatch, ProfileIn, RefreshIn, RegisterIn, ResetIn, VerifyEmailIn,
)
from ..services import mailer, profile as profile_svc

router = APIRouter()
POLICY_VERSION = "2026-11-01"
_DUMMY_HASH = hash_password("no account has this password")


def _address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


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
        "email_verified": user.email_verified_at is not None or not settings.require_email_verification,
        "profile_completed": bool(prof and prof.profile_completed_at),
        "institution": {"id": str(inst.id), "name_en": inst.name_en, "name_as": inst.name_as} if inst else None,
        "consents": {p: latest_consent(db, user.id, p) for p in ("ai_processing", "share_with_placement_cell")},
        "profile": ({"degree": prof.degree, "branch": prof.branch, "grad_year": prof.grad_year, "bio_text": prof.bio_text,
                     "bio_lang": prof.bio_lang, "interests": prof.interests or [],
                     "target_role_ids": [str(r) for r in (prof.target_role_ids or [])],
                     "location_pref": prof.location_pref} if prof else None),
    }


def _check_passwords(password: str, confirm: str | None) -> None:
    import re
    if confirm is not None and password != confirm:
        raise AppError("password_mismatch")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AppError("weak_password")


def _send_code(db: Session, user: User, purpose: str, *, enforce_cooldown: bool = True) -> dict:
    code = mailer.issue_code(db, user, purpose, enforce_cooldown=enforce_cooldown)
    out = {"sent": True, "delivery": mailer.delivery_mode(), "expires_minutes": settings.email_code_minutes}
    if settings.email_dev_echo:
        out["dev_code"] = code         # development/tests only (EMAIL_DEV_ECHO=true)
    return out


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    check_register(_address(request))
    _check_passwords(body.password, body.confirm_password)
    if str(body.email).lower().endswith("@" + DEMO_DOMAIN):
        raise AppError("validation_error", detail="email")
    if db.execute(select(User).where(User.email == body.email)).scalar_one_or_none():
        raise AppError("email_taken")
    inst_id = _id(body.institution_id, "institution_id") if body.institution_id else None
    if inst_id and not db.get(Institution, inst_id):
        raise AppError("validation_error", detail="institution_id")
    user = User(email=body.email, password_hash=hash_password(body.password), full_name=" ".join(body.full_name.split()),
                preferred_lang=body.preferred_lang, institution_id=inst_id, role="student",
                email_verified_at=None if settings.require_email_verification else datetime.now(UTC))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:     # two sign-ups with one email at the same moment: the database decides
        db.rollback()
        raise AppError("email_taken") from exc
    db.add(StudentProfile(user_id=user.id))
    db.add(Consent(user_id=user.id, purpose="ai_processing", granted=body.consent_ai_processing, policy_version=POLICY_VERSION))
    db.add(Consent(user_id=user.id, purpose="share_with_placement_cell", granted=body.consent_share_with_placement_cell,
                   policy_version=POLICY_VERSION))
    db.commit()
    out = _tokens(db, user)
    if settings.require_email_verification:
        out["verification"] = _send_code(db, user, "verify", enforce_cooldown=False)
    return out


DEMO_DOMAIN = "demo.careersetu.in"


def _remove_old_demo_accounts(db: Session) -> None:
    """Keeps "Start demo" from filling the database. Only throwaway accounts on the reserved domain (demo-<random>@...),
    never the named demo logins. A few at a time, so a visitor never waits for a clean-up."""
    cutoff = datetime.now(UTC) - timedelta(days=settings.demo_account_days)
    ids = list(db.execute(select(User.id).where(User.email.like(f"demo-%@{DEMO_DOMAIN}"), User.created_at < cutoff).limit(50)).scalars())
    if ids:
        db.execute(delete(AuditLog).where(AuditLog.actor_id.in_(ids)))
        db.execute(delete(User).where(User.id.in_(ids)))


@router.post("/auth/demo", status_code=201)
def demo_account(body: DemoIn, request: Request, db: Session = Depends(get_db)):
    """A private, temporary student for "Start demo": created here so no password ships in the web app and visitors
    never see each other's data. Pre-verified (the reserved domain has no inbox) and limited like registration."""
    import secrets
    if not settings.demo_accounts_enabled:
        raise AppError("forbidden")
    check_register(_address(request))
    _remove_old_demo_accounts(db)
    user = User(email=f"demo-{secrets.token_hex(8)}@{DEMO_DOMAIN}", password_hash=hash_password(secrets.token_urlsafe(24)),
                full_name=" ".join(body.full_name.split()), preferred_lang=body.preferred_lang, role="student",
                email_verified_at=datetime.now(UTC))
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user.id))
    db.add(Consent(user_id=user.id, purpose="ai_processing", granted=True, policy_version=POLICY_VERSION))
    db.add(Consent(user_id=user.id, purpose="share_with_placement_cell", granted=False, policy_version=POLICY_VERSION))
    audit(db, user.id, "auth.demo_account", f"user:{user.id}")
    db.commit()
    return _tokens(db, user)


@router.post("/auth/verify-email")
def verify_email(body: VerifyEmailIn, user: User = Depends(any_user), db: Session = Depends(get_db)):
    if user.email_verified_at is None:
        mailer.check_code(db, user, "verify", body.code)
        user.email_verified_at = datetime.now(UTC)
        audit(db, user.id, "auth.email_verified", f"user:{user.id}")
        db.commit()
    return me_view(db, user)


@router.post("/auth/resend-verification")
def resend_verification(user: User = Depends(any_user), db: Session = Depends(get_db)):
    if user.email_verified_at is not None:
        return {"sent": False, "already_verified": True}
    return _send_code(db, user, "verify")


@router.post("/auth/forgot-password")
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    """Always the same answer, so the endpoint cannot be used to find out which emails have accounts."""
    check_forgot(_address(request))
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    out = {"sent": True, "expires_minutes": settings.email_code_minutes}
    if user and user.deleted_at is None:
        try:
            res = _send_code(db, user, "reset")
            if "dev_code" in res:
                out["dev_code"] = res["dev_code"]
        except AppError as exc:
            if exc.code != "code_cooldown":
                raise
    return out


@router.post("/auth/reset-password")
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    _check_passwords(body.new_password, body.confirm_password)
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    if not user or user.deleted_at is not None:
        raise AppError("code_invalid")
    try:
        mailer.check_code(db, user, "reset", body.code)
    except AppError as exc:
        # "expired" would reveal that this email has an account: an unknown email gets code_invalid
        raise AppError("code_invalid" if exc.code == "code_expired" else exc.code) from exc
    user.password_hash = hash_password(body.new_password)
    user.tokens_valid_from = datetime.now(UTC)
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)   # they proved they own the address
    # every session ends: a reset is often done because the password leaked
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=datetime.now(UTC)))
    audit(db, user.id, "auth.password_reset", f"user:{user.id}")
    db.commit()
    return {"ok": True}


@router.post("/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    address = _address(request)
    check_login(body.email, address)
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    # The same slow check either way, so the time taken does not reveal whether this email has an account.
    password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or user.deleted_at is not None or not password_ok:
        note_login_failure(body.email, address)
        raise AppError("invalid_credentials")
    return _tokens(db, user)


def _new_google_student(db: Session, body: FirebaseIn, claims: dict, address: str) -> User:
    import secrets
    if not body.consent_ai_processing:     # the same consent the sign-up form asks for
        raise AppError("google_signup_needed")
    check_register(address)
    email = claims["email"]
    if email.lower().endswith("@" + DEMO_DOMAIN):
        raise AppError("validation_error", detail="email")
    name = " ".join(str(claims.get("name") or "").split())[:120]
    user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(24)),
                full_name=name if len(name) >= 2 else email.split("@")[0][:120], preferred_lang=body.preferred_lang, role="student",
                email_verified_at=datetime.now(UTC))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("email_taken") from exc
    db.add(StudentProfile(user_id=user.id))
    db.add(Consent(user_id=user.id, purpose="ai_processing", granted=True, policy_version=POLICY_VERSION))
    db.add(Consent(user_id=user.id, purpose="share_with_placement_cell", granted=body.consent_share_with_placement_cell,
                   policy_version=POLICY_VERSION))
    audit(db, user.id, "auth.google_signup", f"user:{user.id}")
    db.commit()
    return user


@router.post("/auth/firebase")
def firebase_login(body: FirebaseIn, request: Request, db: Session = Depends(get_db)):
    """"Continue with Google": the browser signs in through Firebase, this checks the token and starts the app's own session."""
    import secrets
    claims = verify_google_token(body.id_token)
    user = db.execute(select(User).where(func.lower(User.email) == claims["email"].lower())).scalars().first()
    if user is None:
        return _tokens(db, _new_google_student(db, body, claims, _address(request)))
    if user.deleted_at is not None:
        raise AppError("forbidden")
    if user.role != "student":
        raise AppError("google_not_for_staff")   # staff logins stay behind their own password
    # Google has just proven who owns this address. If it was never proven here, someone else may have signed up with it
    # first, so any password and sessions set before now stop working (a reset can set a new password).
    if not (settings.require_email_verification and user.email_verified_at is not None):
        user.password_hash = hash_password(secrets.token_urlsafe(24))
        user.tokens_valid_from = datetime.now(UTC)
        db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                   .values(revoked_at=datetime.now(UTC)))
    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    audit(db, user.id, "auth.google_login", f"user:{user.id}")
    db.commit()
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
            # Access tokens already issued stop too. Another device simply renews its own with its refresh token.
            db.execute(update(User).where(User.id == row.user_id).values(tokens_valid_from=datetime.now(UTC)))
            db.commit()
    except jwt.InvalidTokenError:
        pass
    return {"ok": True}


@router.get("/me")
def get_me(user: User = Depends(any_user), db: Session = Depends(get_db)):
    return me_view(db, user)


@router.get("/profile")
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The complete student profile, its completeness, and the skills found on the active resume."""
    return profile_svc.profile_view(db, user)


@router.put("/profile")
def put_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    for k in ("internships", "projects", "certifications", "hackathons", "experience"):
        if data.get(k) is not None:
            data[k] = [dict(x) for x in data[k]]
    out = profile_svc.update_profile(db, user, data)
    audit(db, user.id, "profile.update", f"user:{user.id}", {"fields": sorted(data.keys())[:40]})
    db.commit()
    return out


@router.post("/profile/autofill")
def profile_autofill(body: AutofillIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Suggestions from a resume for the review screen. Nothing is saved until the student confirms (PUT /profile)."""
    rid = None
    if body.resume_id:
        try:
            rid = uuid.UUID(body.resume_id)
        except ValueError as exc:
            raise AppError("validation_error", detail="resume_id") from exc
    return profile_svc.autofill(db, user, rid)


@router.patch("/me")
def patch_me(body: MePatch, user: User = Depends(any_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if settings.require_email_verification and user.email_verified_at is None and set(data) - {"preferred_lang"}:
        raise AppError("email_unverified")     # before verifying, only the language can change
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
