"""The one-way journey in a real browser, in Assamese and in English.

    python -m tests.e2e_flow       (needs the app running; E2E_BASE is the site, default http://127.0.0.1:4173)

Sign up, written profile, confirm skills, pick a role, score, roadmap, jobs, counsellor, dashboard. Exits 1 on any problem.
"""
from __future__ import annotations

import os
import re
import sys
import uuid

from playwright.sync_api import sync_playwright

BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:4173").rstrip("/")
AS_TEXT = "মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ বি.টেক কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ। মই Python আৰু SQL জানো আৰু এটা ডেটা প্ৰকল্প কৰিছো। মই ডেটা এনালিষ্ট হ'ব বিচাৰো।"
EN_TEXT = "I am a B.Tech Computer Science student at Dibrugarh University. I know Python and SQL and built a data dashboard project for 200 users. I want to become a Data Analyst."
problems: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        problems.append(name)


def journey(br, lang: str) -> None:
    print(f"--- {lang}")
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)[:140]))
    page.on("response", lambda r: errors.append(f"{r.status} {r.url[-50:]}") if r.status >= 500 else None)
    assamese = re.compile(r"[ঀ-৿]")

    page.goto(BASE + "/language")
    page.locator("main").get_by_role("button", name="অসমীয়া" if lang == "as" else "English").first.click()
    page.wait_for_url("**/signup")
    page.fill("#full_name", "Test Student")
    page.fill("#email", f"flow{uuid.uuid4().hex[:8]}@example.com")
    page.fill("#password", "password123")
    page.fill("#confirm", "password123")
    for box in page.locator("form fieldset input[type=checkbox]").all():
        box.check()
    page.locator("form button[type=submit]").click()
    page.wait_for_url(re.compile(r"/(onboarding|profile)"), timeout=30000)
    check("sign up leads to the profile step", True, page.url.replace(BASE, ""))
    check("the stepper shows the way", page.locator("main nav [aria-current=step]").count() == 1)

    page.goto(BASE + "/onboarding")
    page.wait_for_selector("#about")
    page.fill("#about", AS_TEXT if lang == "as" else EN_TEXT)
    page.locator("main button.w-full").last.click()
    page.wait_for_url("**/confirm", timeout=90000)
    page.wait_for_selector("main h1")
    page.wait_for_timeout(800)
    check("skills were read", "Python" in page.inner_text("main"))
    page.locator("main button").filter(has_text=re.compile("role|পদ")).last.click()
    page.wait_for_url("**/role", timeout=30000)
    page.wait_for_selector("main [role=radio]")
    page.locator("main [role=radio]").filter(has_text=re.compile("Data Analyst")).first.click()
    page.locator("main button.w-full").last.click()
    page.wait_for_url("**/score/**", timeout=120000)
    page.wait_for_selector("main .text-3xl")
    page.wait_for_timeout(1800)
    main = page.inner_text("main")
    check("score page", bool(re.search(r"\d", page.inner_text("main .text-3xl"))))
    check("score page is in the chosen language", bool(assamese.search(main)) == (lang == "as") or lang == "as" and bool(assamese.search(main)))
    page.locator("main button.w-full").first.click()
    page.wait_for_url("**/roadmap/**", timeout=150000)
    page.wait_for_selector("main h1")
    check("roadmap", page.locator("main input[type=checkbox]").count() > 0)

    page.goto(BASE + "/jobs")
    page.wait_for_selector("main h1")
    page.wait_for_timeout(5000)
    check("jobs page opens", len(page.inner_text("main")) > 50)

    page.goto(BASE + "/chat")
    page.wait_for_selector("#chat-input")
    page.fill("#chat-input", "মই প্ৰথমে কি শিকিম?" if lang == "as" else "What should I learn first?")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelectorAll('main ol li').length >= 2", timeout=30000)
    page.wait_for_function("!document.querySelector('main ol .animate-pulse')", timeout=120000)
    page.wait_for_timeout(2500)
    answer = page.locator("main ol li").last.inner_text()
    check("counsellor answers", len(answer) > 30, answer[:50].replace("\n", " "))
    letters = re.findall(r"[A-Za-z]", answer)
    native = assamese.findall(answer)
    if lang == "as":
        check("Assamese question gets Assamese", len(native) > len(letters), f"{len(native)} Assamese letters, {len(letters)} Latin")

    page.goto(BASE + "/dashboard")
    page.wait_for_selector("main h1, main h2", timeout=60000)
    page.wait_for_timeout(1000)
    check("dashboard", len(page.inner_text("main")) > 80)
    check("no server errors or page errors", not errors, "; ".join(errors[:3]))
    ctx.close()


def main() -> int:
    with sync_playwright() as p:
        br = p.chromium.launch(channel="msedge", headless=True)
        for lang in ("as", "en"):
            try:
                journey(br, lang)
            except Exception as exc:  # noqa: BLE001 - report it and still try the other language
                problems.append(f"{lang}: {type(exc).__name__}")
                print(f"FAIL {lang} journey stopped: {str(exc)[:300]}", flush=True)
        br.close()
    print("problems:", problems or "none")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
