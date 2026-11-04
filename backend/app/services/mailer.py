"""Email: one-time codes for email verification and password reset, sent in the student's language.

* Codes are 6 digits, stored only as sha256(user_id:purpose:code), valid EMAIL_CODE_MINUTES, 5 wrong tries at most,
  single use; a new code replaces older unused ones. Resend is limited to one per 60 seconds.
* Delivery: SMTP when SMTP_HOST is set. Without SMTP (local development) the message is written to the server log
  and to var/outbox/<timestamp>.txt so the developer can read the code; it is never invented as "sent".
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import smtplib
import ssl
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.errors import AppError
from ..models import EmailCode, User

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
RESEND_SECONDS = 60

SUBJECTS = {
    "verify": ("Your Career Setu verification code", "আপোনাৰ Career Setu প্ৰমাণীকৰণ ক'ড"),
    "reset": ("Reset your Career Setu password", "আপোনাৰ Career Setu পাছৱৰ্ড পুনৰ ছেট কৰক"),
}
BODIES = {
    "verify": ("Hello {name},\n\nYour verification code is {code}. It is valid for {minutes} minutes.\n\n"
               "If you did not create a Career Setu account, ignore this email.",
               "নমস্কাৰ {name},\n\nআপোনাৰ প্ৰমাণীকৰণ ক'ড হৈছে {code}। ই {minutes} মিনিটলৈ বৈধ।\n\n"
               "আপুনি Career Setu একাউণ্ট খোলা নাই যদি, এই ইমেইলটো আওকাণ কৰক।"),
    "reset": ("Hello {name},\n\nYour password reset code is {code}. It is valid for {minutes} minutes.\n\n"
              "If you did not ask to reset your password, ignore this email; your password stays the same.",
              "নমস্কাৰ {name},\n\nআপোনাৰ পাছৱৰ্ড পুনৰ ছেট কৰাৰ ক'ড হৈছে {code}। ই {minutes} মিনিটলৈ বৈধ।\n\n"
              "আপুনি পাছৱৰ্ড সলনি কৰিবলৈ বিচৰা নাই যদি, এই ইমেইলটো আওকাণ কৰক; আপোনাৰ পাছৱৰ্ড সলনি নহ'ব।"),
}


def _hash(user_id, purpose: str, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{purpose}:{code}".encode()).hexdigest()


def delivery_mode() -> str:
    return "smtp" if settings.smtp_host else "log"


def _send(to: str, subject: str, body: str) -> None:
    if settings.smtp_host:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, subject
        msg.set_content(body)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
                if settings.smtp_starttls:
                    s.starttls(context=ssl.create_default_context())
                if settings.smtp_user:
                    s.login(settings.smtp_user, settings.smtp_password)
                s.send_message(msg)
        except (OSError, smtplib.SMTPException) as exc:
            logger.error("email to %s failed: %s", to, exc)
            raise AppError("email_failed") from exc
        return
    # Development without SMTP: log it and keep a copy in var/outbox.
    logger.warning("EMAIL (no SMTP configured) to=%s subject=%s\n%s", to, subject, body)
    try:
        out = settings.var_dir / "outbox"
        out.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        (out / f"{stamp}.txt").write_text(f"To: {to}\nSubject: {subject}\n\n{body}\n", encoding="utf-8")
    except OSError:
        pass


def issue_code(db: Session, user: User, purpose: str, *, enforce_cooldown: bool = True) -> str:
    """Create a fresh code (older unused codes of the same purpose stop working) and email it. Returns the code."""
    now = datetime.now(UTC)
    last = db.execute(select(EmailCode).where(EmailCode.user_id == user.id, EmailCode.purpose == purpose)
                      .order_by(EmailCode.created_at.desc()).limit(1)).scalar_one_or_none()
    if enforce_cooldown and last and last.created_at and (now - last.created_at).total_seconds() < RESEND_SECONDS:
        raise AppError("code_cooldown")
    db.execute(update(EmailCode).where(EmailCode.user_id == user.id, EmailCode.purpose == purpose,
                                       EmailCode.used_at.is_(None)).values(used_at=now))
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(EmailCode(user_id=user.id, purpose=purpose, code_hash=_hash(user.id, purpose, code),
                     expires_at=now + timedelta(minutes=settings.email_code_minutes)))
    db.commit()
    lang = 1 if user.preferred_lang == "as" else 0
    _send(user.email, SUBJECTS[purpose][lang],
          BODIES[purpose][lang].format(name=user.full_name, code=code, minutes=settings.email_code_minutes))
    return code


def check_code(db: Session, user: User, purpose: str, code: str) -> None:
    """Consume a valid code or raise a bilingual error (wrong, expired or too many tries)."""
    now = datetime.now(UTC)
    row = db.execute(select(EmailCode).where(EmailCode.user_id == user.id, EmailCode.purpose == purpose,
                                             EmailCode.used_at.is_(None))
                     .order_by(EmailCode.created_at.desc()).limit(1)).scalar_one_or_none()
    if not row or row.expires_at <= now:
        raise AppError("code_expired")
    if row.attempts >= MAX_ATTEMPTS:
        raise AppError("code_attempts")
    if not secrets.compare_digest(row.code_hash, _hash(user.id, purpose, (code or "").strip())):
        row.attempts += 1
        db.commit()
        raise AppError("code_invalid")
    row.used_at = now
    db.commit()
