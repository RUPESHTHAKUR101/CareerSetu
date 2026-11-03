"""Browser end-to-end check of the demo flows (not part of pytest; needs the API on :8000 and Vite on :5173).

    python -m tests.e2e_browser [--out DIR]

Drives the locally installed Microsoft Edge through Playwright (no browser download):
  A. Assamese: pick অসমীয়া -> sign up (Assamese name) -> write AS-1 profile -> confirm skills -> Data Analyst ->
     score -> roadmap -> counsellor (AS-2 question + romanized question)
  B. English: sign up -> upload EN-1 resume -> Software Developer -> score -> switch language on the score page
     (no logout) -> roadmap -> jobs -> job detail -> cover letter draft
  C. Placement officer: cohort dashboard, openings, students who share (demo officer)
  Also visits every new student page (dashboard, explore careers, applications, drafts, mock interview, settings).
At 360, 768 and 1280 px it checks there is no horizontal scroll, and saves screenshots to --out.
With --docs, the 1280 px screenshots are also copied to docs/screenshots/.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

# Default: the production build served by `npm run preview` (scripts.start_all --demo). The dev server also works
# (E2E_BASE=http://127.0.0.1:5173) but its first load is slow.
BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:4173")
HERE = Path(__file__).parent
AS1 = "মই ডিব্ৰুগড় বিশ্ববিদ্যালয়ৰ কম্পিউটাৰ বিজ্ঞানৰ ছাত্ৰ। মই পাইথন আৰু SQL জানো। ডাটা এনালিষ্ট হ'ব বিচাৰো।"
WIDTHS = (360, 768, 1280)
problems: list[str] = []
# the skill check and role pick carry the resume they work on: /confirm?resume=<id>, /role?resume=<id>
CONFIRM = re.compile(r"/confirm(\?|$)")
ROLE = re.compile(r"/role(\?|$)")


def shot(page: Page, out: Path, name: str) -> None:
    for w in WIDTHS:
        page.set_viewport_size({"width": w, "height": 900})
        page.wait_for_timeout(250)
        sw = page.evaluate("document.documentElement.scrollWidth")
        if sw > w + 1:
            problems.append(f"{name}: horizontal scroll at {w}px (scrollWidth {sw})")
        page.screenshot(path=str(out / f"{name}_{w}.png"), full_page=True)
    page.set_viewport_size({"width": 1280, "height": 900})


def signup(page: Page, name: str) -> str:
    email = f"e2e{uuid.uuid4().hex[:8]}@example.com"
    page.fill("#full_name", name)
    page.fill("#email", email)
    page.fill("#password", "password123")
    page.locator("label[for=consent-ai]").click()
    page.locator("label[for=consent-share]").click()
    page.locator("form button[type=submit]").click()
    page.wait_for_url("**/onboarding")
    return email


def score_value(page: Page) -> str:
    """The final score (the visible number counts up, so read the gauge's data-value)."""
    return page.locator("main [role=img][data-value]").first.get_attribute("data-value")


def flow_assamese(page: Page, out: Path) -> None:
    page.goto(BASE + "/")
    shot(page, out, "01_landing_en")
    page.goto(BASE + "/language")
    page.locator("main").get_by_role("button", name="অসমীয়া").click()
    page.wait_for_url("**/signup")
    assert page.evaluate("document.documentElement.lang") == "as"
    shot(page, out, "02_signup_as")
    signup(page, "গৌৰৱ বৰুৱা")
    page.get_by_role("tab").first.click()
    page.fill("#about", AS1)
    shot(page, out, "03_onboarding_as")
    page.get_by_role("button", name="আগবাঢ়ক").click()
    page.wait_for_url(CONFIRM, timeout=60000)
    expect(page.get_by_text("Python").first).to_be_visible()
    shot(page, out, "04_confirm_as")
    page.get_by_role("button", name="নিশ্চিত কৰি পদ বাছক").click()
    page.wait_for_url(ROLE)
    page.get_by_role("radio", name="ডাটা এনালিষ্ট").click()
    shot(page, out, "05_role_as")
    page.get_by_role("button", name="মোৰ স্ক'ৰ চাওক").click()
    page.wait_for_url("**/score/**", timeout=60000)
    expect(page.get_by_role("heading", name="আপোনাৰ মাৰ্কেট-ফিট স্ক'ৰ")).to_be_visible()
    shot(page, out, "06_score_as")
    page.get_by_role("button", name="অভাৱ আৰু পথ-নক্সা চাওক").click()
    page.wait_for_url("**/roadmap/**", timeout=60000)
    expect(page.get_by_text("সপ্তাহ 8", exact=True)).to_be_visible()
    boxes = page.locator("main input[type=checkbox]")
    boxes.nth(0).check()
    boxes.nth(1).check()
    page.wait_for_timeout(800)
    page.reload()
    page.wait_for_selector("text=সপ্তাহ 8")
    if not page.locator("main input[type=checkbox]").nth(1).is_checked():
        problems.append("roadmap goal tick was not saved")
    shot(page, out, "07_roadmap_as")
    page.goto(BASE + "/chat")
    page.fill("#chat-input", "APSC CCE পৰীক্ষাৰ বাবে কেনেকৈ প্ৰস্তুতি ল'ম?")
    page.get_by_role("button", name="পঠিয়াওক").click()
    page.wait_for_selector("text=ব্যৱহৃত তথ্য", timeout=60000)
    # romanized input with the "Type in English letters" chips: type a word + space, pick the first chip
    page.locator("#chat-input").press_sequentially("moi ")
    chip = page.locator("main [role=group] button[lang=as]").first
    chip.wait_for(timeout=10000)
    chip_text = chip.inner_text()
    chip.click()
    if "মই" not in page.input_value("#chat-input"):
        problems.append(f"transliteration chip did not insert মই (chip was {chip_text!r})")
    page.locator("#chat-input").press_sequentially("data analyst hobo bisaru")
    page.get_by_role("button", name="পঠিয়াওক").click()
    page.wait_for_function("document.querySelectorAll('li p.whitespace-pre-line').length >= 4", timeout=60000)
    page.wait_for_timeout(1500)
    shot(page, out, "08_chat_as")
    # new student pages, in Assamese
    page.goto(BASE + "/dashboard")
    page.wait_for_selector("text=প্লেচমেণ্টৰ প্ৰস্তুতি", timeout=30000)
    shot(page, out, "09_dashboard_as")
    page.goto(BASE + "/explore")
    page.wait_for_selector("text=এই পদৰ বাবে মোৰ স্ক'ৰ চাওক", timeout=60000)
    shot(page, out, "10_explore_as")
    page.goto(BASE + "/progress")
    page.wait_for_selector("text=আপোনাৰ অগ্ৰগতি", timeout=30000)
    shot(page, out, "10b_progress_as")
    page.goto(BASE + "/careers")
    page.wait_for_selector("text=তুলনা কৰিবলৈ", timeout=30000)
    cmp = page.locator("main button[aria-pressed]")
    cmp.nth(0).click()
    cmp.nth(1).click()
    page.get_by_role("button", name="2 টা তুলনা কৰক").click()
    page.wait_for_selector("[role=dialog] table", timeout=30000)
    shot(page, out, "10c_careers_compare_as")
    page.keyboard.press("Escape")


def flow_english(page: Page, out: Path) -> None:
    page.goto(BASE + "/login")
    page.fill("#email", "student.en@demo.careersetu.in")
    page.fill("#password", "definitely-wrong")
    page.locator("form button[type=submit]").click()
    page.wait_for_selector("text=Email or password is wrong.", timeout=30000)
    page.goto(BASE + "/language")
    page.locator("main").get_by_role("button", name="English").click()
    page.wait_for_url("**/signup")
    signup(page, "Rahul Gogoi")
    page.get_by_role("tab", name="Upload your resume").click()
    page.set_input_files("#resume", str(HERE / "fixtures" / "en1_cse_resume.pdf"))
    page.get_by_role("button", name="Upload and analyse").click()
    page.wait_for_url(CONFIRM, timeout=60000)
    shot(page, out, "11_confirm_en")
    page.get_by_role("button", name="Confirm and choose a role").click()
    page.wait_for_url(ROLE)
    page.get_by_role("radio", name="Software Developer").click()
    page.get_by_role("button", name="Get my score").click()
    page.wait_for_url("**/score/**", timeout=60000)
    total_en = score_value(page)
    shot(page, out, "12_score_en")
    # switch language on the same page: UI and AI explanation change, the number does not, no logout
    page.locator("header").get_by_role("button", name="অসমীয়া").click()
    expect(page.get_by_role("heading", name="আপোনাৰ মাৰ্কেট-ফিট স্ক'ৰ")).to_be_visible(timeout=30000)
    page.wait_for_timeout(1500)
    total_as = score_value(page)
    if total_as != total_en:
        problems.append(f"score changed with language: {total_en} vs {total_as}")
    shot(page, out, "13_score_switched_as")
    page.locator("header").get_by_role("button", name="English").click()
    expect(page.get_by_role("heading", name="Your market-fit score")).to_be_visible(timeout=30000)
    page.get_by_role("button", name="See gaps and roadmap").click()
    page.wait_for_url("**/roadmap/**", timeout=60000)
    shot(page, out, "14_roadmap_en")
    resume_library(page, out)
    page.goto(BASE + "/jobs")
    page.wait_for_selector("text=View job", timeout=60000)
    shot(page, out, "15_jobs_en")
    page.get_by_role("link", name="View job").first.click()
    page.get_by_role("button", name="Write a cover letter").click()
    page.wait_for_selector("text=What this draft claims", timeout=60000)
    shot(page, out, "16_draft_en")
    page.goto(BASE + "/history")
    page.wait_for_selector("text=Your history")
    shot(page, out, "17_history_en")
    page.goto(BASE + "/applications")
    page.wait_for_selector("text=Track every job", timeout=30000)
    shot(page, out, "18_applications_en")
    page.goto(BASE + "/drafts")
    page.wait_for_selector("text=My drafts", timeout=30000)
    shot(page, out, "19_drafts_en")
    page.goto(BASE + "/interview")
    page.get_by_role("button", name="Start the interview").click()
    page.wait_for_selector("text=Question 1", timeout=60000)
    shot(page, out, "20_interview_en")
    page.goto(BASE + "/settings")
    page.wait_for_selector("text=Your data", timeout=30000)
    shot(page, out, "21_settings_en")
    page.goto(BASE + "/dashboard")
    page.wait_for_selector("text=Placement readiness", timeout=30000)
    shot(page, out, "22_dashboard_en")


def resume_library(page: Page, out: Path) -> None:
    """Several resumes per account: add a named second resume, score it for the same role, compare, switch back."""
    page.goto(BASE + "/resumes")
    main = page.locator("main")
    expect(main.get_by_role("heading", name="My resumes")).to_be_visible(timeout=30000)
    expect(main.get_by_text("Active", exact=True)).to_have_count(1)
    main.get_by_role("link", name="Add a resume").first.click()
    page.wait_for_url("**/onboarding")
    page.get_by_role("tab", name="Upload your resume").click()
    page.set_input_files("#resume", str(HERE / "fixtures" / "en1_cse_resume.docx"))
    page.fill("#resume-name", "Internship CV")
    page.get_by_role("button", name="Upload and analyse").click()
    page.wait_for_url(CONFIRM, timeout=60000)
    expect(page.get_by_text("Skills in “Internship CV”")).to_be_visible()
    page.goto(BASE + "/resumes")
    expect(main.locator("li h2")).to_have_count(2, timeout=30000)
    card = main.locator("li", has=page.get_by_role("heading", name="Internship CV"))
    expect(card.get_by_text("Active", exact=True)).to_be_visible()
    card.get_by_role("button", name="Score for a role").click()
    dialog = page.get_by_role("dialog")
    dialog.locator("#score-role").select_option(label="Software Developer")
    dialog.get_by_role("button", name="Get my score").click()
    page.wait_for_url("**/score/**", timeout=60000)
    expect(page.get_by_text("Resume: Internship CV")).to_be_visible()
    page.goto(BASE + "/resumes")
    expect(main.get_by_role("heading", name="Compare resumes")).to_be_visible(timeout=30000)
    other = main.locator("li", has=page.get_by_role("heading", name=re.compile("cse resume", re.I)))
    other.get_by_role("button", name="Use this one").click()
    expect(other.get_by_text("Active", exact=True)).to_be_visible(timeout=15000)
    shot(page, out, "14b_resumes_en")


def flow_officer(page: Page, out: Path, password: str) -> None:
    page.goto(BASE + "/login")
    page.fill("#email", "officer@demo.careersetu.in")
    page.fill("#password", password)
    page.locator("form button[type=submit]").click()
    page.wait_for_url("**/officer", timeout=30000)
    # the language choice is saved per user: a previous run may have left the officer in Assamese
    page.locator("header").get_by_role("button", name="English").click()
    page.wait_for_selector("text=Placement cell dashboard")
    shot(page, out, "31_officer_en")
    page.goto(BASE + "/officer/openings")
    page.wait_for_selector("text=Posted openings", timeout=30000)
    shot(page, out, "32_officer_openings_en")
    page.goto(BASE + "/officer/students")
    page.wait_for_selector("text=Students who share", timeout=30000)
    shot(page, out, "33_officer_students_en")
    page.goto(BASE + "/officer")
    page.wait_for_selector("text=Market data", timeout=30000)
    page.get_by_role("button", name="Refresh now").click()
    page.wait_for_selector("text=roles recalibrated", timeout=60000)
    with page.expect_download(timeout=30000) as dl:
        page.get_by_role("button", name="Export CSV (aggregated)").click()
    if not dl.value.suggested_filename.endswith(".csv"):
        problems.append("officer CSV export did not download a .csv")
    shot(page, out, "35_officer_market_en")
    page.locator("header").get_by_role("button", name="অসমীয়া").click()
    page.goto(BASE + "/officer")
    page.wait_for_selector("text=প্লেচমেণ্ট চেলৰ ডেশ্বব'ৰ্ড", timeout=30000)
    shot(page, out, "34_officer_as")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent / "var" / "e2e"))
    ap.add_argument("--docs", action="store_true", help="copy the 1280 px screenshots to docs/screenshots/")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    from app.core.config import settings
    import json
    import time
    import urllib.request
    api = BASE.rsplit(":", 1)[0] + ":8000/api/v1/health" if "127.0.0.1" in BASE or "localhost" in BASE else BASE + "/api/v1/health"
    for _ in range(300):   # the API loads its embedding model in the background after start
        try:
            with urllib.request.urlopen(api, timeout=5) as r:
                if json.load(r).get("embeddings_ready"):
                    break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        flows = [f for f in (("assamese", flow_assamese), ("english", flow_english))
                 if not os.environ.get("E2E_ONLY") or f[0] in os.environ["E2E_ONLY"].split(",")]
        for name, fn in flows:
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            # 401s are expected: the wrong-password check, and the silent token refresh retries after them.
            page.on("console", lambda m, n=name: m.type == "error" and "status of 401" not in m.text
                    and problems.append(f"{n} console: {m.text}"))
            page.on("pageerror", lambda e, n=name: problems.append(f"{n} page error: {e}"))
            try:
                fn(page, out)
                print(f"flow {name}: OK")
            except Exception as exc:  # noqa: BLE001
                page.screenshot(path=str(out / f"FAIL_{name}.png"), full_page=True)
                problems.append(f"flow {name} failed: {type(exc).__name__}: {str(exc)[:300]}")
            ctx.close()
        if settings.seed_demo_password and (not os.environ.get("E2E_ONLY") or "officer" in os.environ["E2E_ONLY"]):
            ctx = browser.new_context()
            page = ctx.new_page()
            try:
                flow_officer(page, out, settings.seed_demo_password)
                print("flow officer: OK")
            except Exception as exc:  # noqa: BLE001
                page.screenshot(path=str(out / "FAIL_officer.png"), full_page=True)
                problems.append(f"flow officer failed: {type(exc).__name__}: {str(exc)[:300]}")
            ctx.close()
        browser.close()
    print(f"screenshots: {out}")
    if args.docs:
        import shutil
        docs = HERE.parents[1] / "docs" / "screenshots"
        docs.mkdir(parents=True, exist_ok=True)
        for f in sorted(out.glob("*_1280.png")):
            shutil.copy(f, docs / f.name.replace("_1280", ""))
        print(f"copied 1280 px screenshots to {docs}")
    for pr in problems:
        print("PROBLEM:", pr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
