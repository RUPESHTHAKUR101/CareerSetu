"""Bilingual errors: every error response is {"error": {"code", "message_en", "message_as"}} (spec 11)."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

MESSAGES: dict[str, tuple[int, str, str]] = {
    "bad_request": (400, "The request is not valid.", "অনুৰোধটো সঠিক নহয়।"),
    "validation_error": (422, "Some fields are missing or not valid.", "কিছুমান তথ্য নাই বা সঠিক নহয়।"),
    "unauthorized": (401, "Please log in again.", "অনুগ্ৰহ কৰি পুনৰ লগ ইন কৰক।"),
    "invalid_credentials": (401, "Email or password is wrong.", "ইমেইল বা পাছৱৰ্ড ভুল।"),
    "token_expired": (401, "Your session has expired. Please log in again.", "আপোনাৰ ছেছনৰ ম্যাদ উকলিল। পুনৰ লগ ইন কৰক।"),
    "forbidden": (403, "You do not have access to this.", "এইটো চোৱাৰ অনুমতি আপোনাৰ নাই।"),
    "consent_required": (403, "Please accept AI processing consent first.", "প্ৰথমে AI প্ৰক্ৰিয়াকৰণৰ সন্মতি দিয়ক।"),
    "google_invalid": (401, "Google sign-in could not be verified. Please try again.", "Google ৰ লগ ইন প্ৰমাণিত কৰিব পৰা নগ'ল। পুনৰ চেষ্টা কৰক।"),
    "google_unavailable": (503, "Google sign-in is not available right now. Please use your email and password.", "Google ৰে লগ ইন এতিয়া উপলব্ধ নহয়। ইমেইল আৰু পাছৱৰ্ড ব্যৱহাৰ কৰক।"),
    "google_signup_needed": (409, "This Google account has no account here yet. Accept the consent on this page, then continue with Google.", "এই Google একাউণ্টেৰে ইয়াত এতিয়াও একাউণ্ট খোলা হোৱা নাই। এই পৃষ্ঠাত সন্মতি দি Google ৰে আগবাঢ়ক।"),
    "google_not_for_staff": (403, "Staff accounts log in with email and password.", "কৰ্মচাৰীৰ একাউণ্টত ইমেইল আৰু পাছৱৰ্ডেৰে লগ ইন কৰক।"),
    "not_found": (404, "Not found.", "বিচৰা বস্তুটো পোৱা নগ'ল।"),
    "email_taken": (409, "An account with this email already exists.", "এই ইমেইলেৰে এটা একাউণ্ট আগৰে পৰা আছে।"),
    "file_too_large": (413, "The file is larger than 5 MB.", "ফাইলটো 5 MB তকৈ ডাঙৰ।"),
    "unsupported_type": (415, "Please upload a PDF or DOCX file.", "অনুগ্ৰহ কৰি PDF বা DOCX ফাইল আপলোড কৰক।"),
    "bad_file": (422, "The file could not be read.", "ফাইলটো পঢ়িব পৰা নগ'ল।"),
    "empty_file": (422, "We could not find any text in this file. If it is a scanned image, write about yourself instead.",
                   "এই ফাইলত কোনো লেখা পোৱা নগ'ল। ই স্কেন কৰা ছবি হ'লে, তাৰ সলনি নিজৰ বিষয়ে লিখক।"),
    "legacy_font": (422, "This file uses an old Assamese font that cannot be read as text. Please save it with a Unicode font, or fill in the form by hand.", "এই ফাইলত পুৰণি অসমীয়া ফণ্ট ব্যৱহাৰ কৰা হৈছে, যাক লেখা হিচাপে পঢ়িব নোৱাৰি। অনুগ্ৰহ কৰি ইউনিক'ড ফণ্টত সাঁচি থওক, বা হাতেৰে ফৰ্ম পূৰণ কৰক।"),
    "too_many_pages": (422, "The file has too many pages for a resume.", "ৰিজিউমৰ বাবে ফাইলটোৰ পৃষ্ঠা বেছি।"),
    "source_disabled": (409, "This job source is switched off.", "এই চাকৰিৰ উৎসটো বন্ধ কৰি ৰখা আছে।"),
    "resume_limit": (409, "You can keep up to 10 resumes. Delete one to add another.",
                     "আপুনি বেছিকৈ 10 খন ৰিজিউম ৰাখিব পাৰে। আন এখন যোগ কৰিবলৈ এখন মচি পেলাওক।"),
    "no_resume": (409, "Upload a resume or write about yourself first.", "প্ৰথমে ৰিজিউম আপলোড কৰক বা নিজৰ বিষয়ে লিখক।"),
    "login_limited": (429, "Too many wrong passwords. Please wait a few minutes and try again.", "বহুতবাৰ ভুল পাছৱৰ্ড দিয়া হৈছে। কেইমিনিটমান অপেক্ষা কৰি পুনৰ চেষ্টা কৰক।"),
    "rate_limited": (429, "Too many requests. Please wait a minute.", "বহুত বেছি অনুৰোধ। এক মিনিট অপেক্ষা কৰক।"),
    "ai_unavailable": (503, "The AI service is busy. Please try again.", "AI সেৱা ব্যস্ত। পুনৰ চেষ্টা কৰক।"),
    "email_unverified": (403, "Please verify your email address first.", "প্ৰথমে আপোনাৰ ইমেইল ঠিকনা প্ৰমাণিত কৰক।"),
    "code_invalid": (400, "The code is not correct.", "ক'ডটো শুদ্ধ নহয়।"),
    "code_expired": (400, "The code has expired. Ask for a new one.", "ক'ডটোৰ ম্যাদ উকলিল। নতুন ক'ড এটা বিচাৰক।"),
    "code_attempts": (429, "Too many wrong tries. Ask for a new code.", "বহুবাৰ ভুল ক'ড দিয়া হ'ল। নতুন ক'ড এটা বিচাৰক।"),
    "code_cooldown": (429, "Please wait a minute before asking for another code.",
                      "আন এটা ক'ড বিচৰাৰ আগতে এক মিনিট অপেক্ষা কৰক।"),
    "email_failed": (502, "We could not send the email. Please try again later.",
                     "ইমেইলটো পঠিয়াব পৰা নগ'ল। পিছত পুনৰ চেষ্টা কৰক।"),
    "password_mismatch": (422, "The two passwords do not match.", "দুয়োটা পাছৱৰ্ড একে নহয়।"),
    "weak_password": (422, "Use at least 8 characters with letters and numbers.",
                      "অন্ততঃ 8 টা আখৰৰ পাছৱৰ্ড দিয়ক, তাত আখৰ আৰু সংখ্যা দুয়োটা থাকিব লাগে।"),
    "no_target_role": (409, "Choose a target role first.", "প্ৰথমে এটা লক্ষ্য পদ বাছক।"),
    "jobs_unavailable": (503, "The live job service (FreeHire) did not answer. Please try again in a few minutes.",
                         "লাইভ চাকৰিৰ সেৱা (FreeHire)এ সঁহাৰি দিয়া নাই। কেইমিনিটমান পিছত পুনৰ চেষ্টা কৰক।"),
    "internal": (500, "Something went wrong. Please try again.", "কিবা এটা ভুল হ'ল। পুনৰ চেষ্টা কৰক।"),
}


class AppError(Exception):
    def __init__(self, code: str, status: int | None = None, detail: str | None = None):
        self.code = code if code in MESSAGES else "internal"
        default_status, self.message_en, self.message_as = MESSAGES[self.code]
        self.status = status or default_status
        self.detail = detail
        super().__init__(detail or code)


def error_body(code: str, detail: str | None = None) -> dict:
    _, en, as_ = MESSAGES.get(code, MESSAGES["internal"])
    body = {"error": {"code": code, "message_en": en, "message_as": as_}}
    if detail:
        body["error"]["detail"] = detail
    return body


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_req: Request, exc: AppError):
        return JSONResponse(error_body(exc.code, exc.detail), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_req: Request, exc: RequestValidationError):
        fields = ", ".join(".".join(str(p) for p in e.get("loc", [])[1:]) for e in exc.errors()[:5])
        return JSONResponse(error_body("validation_error", fields or None), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_req: Request, exc: StarletteHTTPException):
        code = {401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "bad_request", 413: "file_too_large",
                429: "rate_limited"}.get(exc.status_code, "bad_request")
        return JSONResponse(error_body(code), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _any(_req: Request, exc: Exception):
        logger.exception("unhandled error: %s", exc)
        return JSONResponse(error_body("internal"), status_code=500)
