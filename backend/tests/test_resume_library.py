"""Resume library (several resumes per student) and the parser / scan speed-ups.

The library tests need TEST_DATABASE_URL (they create users through the API); the column-split and scan tests are
pure and always run.
"""
from __future__ import annotations

import io
import os
import random
import uuid

import pytest

from app.parsers.resume_parser import ResumeParser
from tests.test_scenarios import _student, client  # noqa: F401  (client is the shared, seeded test-app fixture)

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


# ── two-column split: the single-pass version must pick the same x as the original ──
def _reference_split(words, width, height):
    """The original implementation (before the single-pass rewrite), kept here as the oracle."""
    if len(words) < 40:
        return None
    best = None
    for frac in [i / 100 for i in range(20, 71, 2)]:
        x = width * frac
        crossing = sum(1 for w in words if w["x0"] < x < w["x1"])
        left = [w for w in words if w["x1"] <= x]
        right = [w for w in words if w["x0"] >= x]
        if crossing > len(words) * 0.02 or len(left) < len(words) * 0.2 or len(right) < len(words) * 0.2:
            continue
        ltop, lbot = min(w["top"] for w in left), max(w["bottom"] for w in left)
        rtop, rbot = min(w["top"] for w in right), max(w["bottom"] for w in right)
        if min(lbot, rbot) - max(ltop, rtop) < height * 0.3:
            continue
        if best is None or crossing < best[0]:
            best = (crossing, x)
    return best[1] if best else None


class _FakePage:
    def __init__(self, words, width=595.0, height=842.0):
        self._words, self.width, self.height = words, width, height

    def extract_words(self):
        return self._words


def _layout(rng, two_col):
    words, y = [], 40.0
    for _ in range(rng.randint(30, 140)):
        if two_col:
            x0 = rng.choice([rng.uniform(40, 200), rng.uniform(320, 480)])
        else:
            x0 = rng.uniform(40, 480)
        w = rng.uniform(15, 90)
        words.append({"x0": x0, "x1": x0 + w, "top": y, "bottom": y + 10})
        y = 40 + (y + rng.uniform(0, 14)) % 760
    return words


def test_column_split_matches_original():
    rng = random.Random(7)
    seen_split = 0
    for i in range(400):
        page = _FakePage(_layout(rng, two_col=i % 2 == 0))
        got = ResumeParser._column_split(page)
        assert got == _reference_split(page._words, page.width, page.height)
        seen_split += got is not None
    assert seen_split > 50          # the two-column layouts really were split


def test_pdf_parse_unchanged_on_fixtures():
    data = open(os.path.join(FIX, "en2_injection_resume.pdf"), "rb").read()
    p = ResumeParser().parse(data, "en2.pdf")
    assert p.hidden_text                      # the white / tiny injection text is still found ...
    assert not any("ignore" in ln.lower() and "instruction" in ln.lower() for ln in p.lines)   # ... and kept out


# ── library flows through the API ──
pytestmark_db = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")


def _signup(client):
    return _student(client)["h"]


def _upload(client, h, name, data, label=None):
    files = {"file": (name, io.BytesIO(data), "application/pdf" if name.endswith(".pdf") else
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    return client.post("/api/v1/resumes", headers=h, files=files, data={"label": label} if label else None)


@pytestmark_db
def test_library_upload_list_activate_rename_delete(client):  # noqa: F811
    h = _signup(client)
    pdf = open(os.path.join(FIX, "en1_cse_resume.pdf"), "rb").read()
    docx = open(os.path.join(FIX, "en1_cse_resume.docx"), "rb").read()

    a = _upload(client, h, "cse_resume.pdf", pdf, label="Software CV")
    assert a.status_code == 201, a.text
    assert a.json()["label"] == "Software CV" and a.json()["is_current"]
    b = _upload(client, h, "cse_resume.docx", docx)
    assert b.status_code == 201, b.text
    assert b.json()["label"] == "cse resume"           # default label from the file name
    t = client.post("/api/v1/profile/from-text", headers=h,
                    json={"text": "I know Python, SQL and Excel. B.Tech CSE 2025.", "label": "Short profile"})
    assert t.status_code == 201, t.text

    lib = client.get("/api/v1/resumes", headers=h).json()
    assert [r["label"] for r in lib["items"]] == ["Short profile", "cse resume", "Software CV"]
    assert sum(r["is_current"] for r in lib["items"]) == 1 and lib["items"][0]["is_current"]
    assert lib["items"][1]["file_name"] == "cse_resume.docx" and lib["items"][1]["skill_count"] > 0

    # score a resume that is not the active one
    role = client.get("/api/v1/roles?q=Software").json()[0]
    s = client.post("/api/v1/scores", headers=h, json={"role_id": role["id"], "resume_id": a.json()["id"]})
    assert s.status_code == 201, s.text
    assert s.json()["resume_id"] == a.json()["id"] and s.json()["resume"]["label"] == "Software CV"
    lib = client.get("/api/v1/resumes", headers=h).json()
    scored = next(r for r in lib["items"] if r["id"] == a.json()["id"])
    assert scored["scores"][0]["score_id"] == s.json()["id"]

    # activate, rename
    act = client.post(f"/api/v1/resumes/{a.json()['id']}/activate", headers=h)
    assert act.status_code == 200 and act.json()["is_current"]
    assert client.get("/api/v1/resumes/current", headers=h).json()["id"] == a.json()["id"]
    ren = client.patch(f"/api/v1/resumes/{a.json()['id']}", headers=h, json={"label": "  Data   CV  "})
    assert ren.json()["label"] == "Data CV"

    # a roadmap built from the score must not block deleting the resume (old foreign-key bug)
    rm = client.post("/api/v1/roadmaps", headers=h, json={"role_id": role["id"], "score_id": s.json()["id"]})
    assert rm.status_code == 201, rm.text
    d = client.delete(f"/api/v1/resumes/{a.json()['id']}", headers=h)
    assert d.status_code == 200, d.text
    assert d.json()["current_id"] == t.json()["id"]     # the newest remaining one becomes active
    assert client.get(f"/api/v1/roadmaps/{rm.json()['id']}", headers=h).status_code == 200
    assert len(client.get("/api/v1/resumes", headers=h).json()["items"]) == 2


@pytestmark_db
def test_duplicate_upload_reuses_and_other_users_cannot_touch(client):  # noqa: F811
    h = _signup(client)
    pdf = open(os.path.join(FIX, "en1_cse_resume.pdf"), "rb").read()
    first = _upload(client, h, "cv.pdf", pdf).json()
    _upload(client, h, "cv.docx", open(os.path.join(FIX, "en1_cse_resume.docx"), "rb").read())
    again = _upload(client, h, "cv.pdf", pdf)
    assert again.status_code == 201 and again.json()["duplicate"] is True
    assert again.json()["id"] == first["id"] and again.json()["is_current"]
    assert len(client.get("/api/v1/resumes", headers=h).json()["items"]) == 2

    other = _signup(client)
    for call in (lambda: client.get(f"/api/v1/resumes/{first['id']}", headers=other),
                 lambda: client.post(f"/api/v1/resumes/{first['id']}/activate", headers=other),
                 lambda: client.patch(f"/api/v1/resumes/{first['id']}", headers=other, json={"label": "x"}),
                 lambda: client.delete(f"/api/v1/resumes/{first['id']}", headers=other)):
        assert call().status_code == 404
    assert client.get("/api/v1/resumes/x-not-a-uuid", headers=h).status_code == 422


@pytestmark_db
def test_resume_limit(client, monkeypatch):  # noqa: F811
    from app.services import resumes as resume_svc
    monkeypatch.setattr(resume_svc, "MAX_RESUMES", 2)
    h = _signup(client)
    for i in range(2):
        assert client.post("/api/v1/profile/from-text", headers=h, json={"text": f"I know Python and SQL {i}"}).status_code == 201
    r = client.post("/api/v1/profile/from-text", headers=h, json={"text": "I know Excel too"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "resume_limit"
    assert r.json()["error"]["message_as"]


@pytestmark_db
def test_export_includes_library_and_chat_messages(client):  # noqa: F811
    h = _signup(client)
    _upload(client, h, "cv.pdf", open(os.path.join(FIX, "en1_cse_resume.pdf"), "rb").read(), label="Main CV")
    sid = client.post("/api/v1/chat/sessions", headers=h, json={"lang": "en"}).json()["id"]
    client.post(f"/api/v1/chat/sessions/{sid}/messages?stream=false", headers=h, json={"content": "How do I learn SQL?"})
    out = client.get("/api/v1/me/export", headers=h).json()
    assert out["resumes"][0]["label"] == "Main CV" and out["resumes"][0]["skills"]
    msgs = out["chat_sessions"][0]["messages"]
    assert [m["sender"] for m in msgs] == ["user", "assistant"] and msgs[0]["content"] == "How do I learn SQL?"
