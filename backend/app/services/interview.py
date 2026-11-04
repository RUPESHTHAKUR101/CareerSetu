"""Mock interview: five questions for the student's target role in their language, then short feedback per answer.
The questions come back to the client, which sends each answer with its question for feedback; every AI-rated answer is
stored (interview_attempts) and counts toward the interview-preparation part of readiness."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import AppError
from ..llm import gateway
from ..llm.language import input_kind
from ..models import InterviewAttempt, ResumeScore, Role, StudentProfile, User
from ..translit.service import transliterate_sentence
from . import resumes as resume_svc


def _role(db: Session, user: User, role_id: uuid.UUID | None) -> Role:
    prof = db.get(StudentProfile, user.id)
    rid = role_id or (prof.target_role_ids[0] if prof and prof.target_role_ids else None)
    role = db.get(Role, rid) if rid else None
    if not role:
        raise AppError("validation_error", detail="role_id")
    return role


def questions(db: Session, user: User, lang: str, role_id: uuid.UUID | None = None, n: int = 5) -> dict:
    role = _role(db, user, role_id)
    resume = resume_svc.current_resume(db, user.id)
    skills, missing = [], []
    if resume:
        skills = [s["name_en"] for s in resume_svc.resume_view(db, resume)["skills"]][:15]
        sc = db.execute(select(ResumeScore).where(ResumeScore.resume_id == resume.id, ResumeScore.role_id == role.id)
                        .order_by(ResumeScore.created_at.desc()).limit(1)).scalar_one_or_none()
        if sc:
            missing = [m["name_en"] for m in sc.components.get("_meta", {}).get("missing_skills", [])][:4]
    res = gateway.generate("interview_questions", {"role": role.title_en, "skills": skills, "missing": missing, "n": n},
                           lang, user_id=str(user.id))
    qs = (res.output or {}).get("questions", [])[:n]
    return {"role_id": str(role.id), "role": role.title_as if lang == "as" else role.title_en, "lang": lang,
            "questions": qs, "source": gateway.public_source(res.source)}


def feedback(db: Session, user: User, lang: str, role_id: uuid.UUID | None, question: str, tip: str, answer: str) -> dict:
    role = _role(db, user, role_id)
    answer = (answer or "").strip()[:2000]
    converted = transliterate_sentence(db, answer) if answer and input_kind(answer, lang) == "romanized_as" else None
    res = gateway.generate("interview_feedback", {"role": role.title_en, "question": question[:500], "tip": tip[:300],
                                                  "answer": converted or answer}, lang, user_id=str(user.id))
    out = res.output if isinstance(res.output, dict) else {}
    if res.source in ("llm", "cache", "demo"):
        # practice counts toward interview preparation only when a real AI assessment rated it
        db.add(InterviewAttempt(user_id=user.id, role_id=role.id, lang=lang, question=question[:500],
                                answer=(converted or answer)[:2000], rating=int(out.get("rating", 3)),
                                feedback=(out.get("feedback") or "")[:2000]))
        db.commit()
    return {"rating": int(out.get("rating", 3)), "feedback": out.get("feedback", ""),
            "better_answer": out.get("better_answer", ""), "converted_answer": converted,
            "source": gateway.public_source(res.source)}
