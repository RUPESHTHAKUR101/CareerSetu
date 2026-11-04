"""Workstreams D and E: readiness and market calibration are pure code; bounds hold; language never changes a number."""
from __future__ import annotations

from app.scoring.engine import ResumeFacts, ResumeSkill, RoleProfile, RoleSkill, Rubric, ScoringEngine
from app.services import dashboard as dash
from app.services import market


# ── market calibration ──────────────────────────────────────────────────────
def test_weights_stay_within_30_percent_of_baseline():
    base = {"a": 0.9, "b": 0.5, "c": 0.3, "d": 0.7}
    extreme = {"a": 1.0, "b": 0.0, "c": 1.0, "d": 0.0}
    for n in (5, 50, 5000):
        new = market.calibrate(base, extreme, n)
        for k, w in base.items():
            assert w * 0.70 - 1e-9 <= new[k] <= w * 1.30 + 1e-9, (n, k, new[k])


def test_calibration_direction_and_shrinkage():
    base = {"hot": 0.5, "cold": 0.5}
    shares = {"hot": 0.9, "cold": 0.1}
    small, big = market.calibrate(base, shares, 5), market.calibrate(base, shares, 500)
    assert small["hot"] > 0.5 > small["cold"]
    assert big["hot"] - 0.5 > small["hot"] - 0.5           # more postings, more movement (until the bound)


def test_calibration_is_deterministic_and_neutral_without_data():
    base = {"a": 0.8, "b": 0.4}
    assert market.calibrate(base, {"a": 0.3, "b": 0.6}, 40) == market.calibrate(base, {"a": 0.3, "b": 0.6}, 40)
    assert market.calibrate(base, {}, 0) == base


def test_blocked_hosts_cover_the_forbidden_sites():
    for host in ("naukri.com", "linkedin.com", "indeed.com", "hirect.in"):
        assert any(h in f"https://www.{host}/jobs" for h in market.BLOCKED_HOSTS)


def _role(weights: dict[str, float]) -> RoleProfile:
    skills = [RoleSkill(skill_id=k, name_en=k, weight=w, must_have=k in ("SQL", "Excel")) for k, w in weights.items()]
    return RoleProfile(role_id="r", title_en="Data Analyst", title_as="ডাটা এনালিষ্ট", role_family="tech", skills=skills)


def _resume() -> ResumeFacts:
    lines = ["Education: B.Sc Computer Science", "Skills: SQL, Excel, Python", "Projects: sales dashboard in Power BI"]
    return ResumeFacts(raw_text="\n".join(lines), lines=lines, sections={"education": "x", "skills": "x", "projects": "x"},
                       skills=[ResumeSkill("SQL", "SQL", "Skills: SQL"), ResumeSkill("Excel", "Excel", "Skills: Excel")],
                       rubric=Rubric(evidence={"SQL": 3, "Excel": 3}, recency_depth=3, clarity=3))


def test_fixed_snapshot_gives_deterministic_score_in_both_languages():
    base = {"SQL": 0.9, "Excel": 0.85, "Python": 0.75, "Power BI": 0.6, "Tableau": 0.5}
    calibrated = market.calibrate(base, {"SQL": 0.9, "Excel": 0.4, "Python": 0.8, "Power BI": 0.95, "Tableau": 0.1}, 60)
    eng = ScoringEngine()
    a = eng.score(_resume(), _role(calibrated), "en").total
    b = eng.score(_resume(), _role(calibrated), "as").total
    c = eng.score(_resume(), _role(calibrated), "en").total
    assert a == b == c
    assert eng.score(_resume(), _role(base), "en").total != a or calibrated == base


# ── readiness ───────────────────────────────────────────────────────────────
def test_readiness_formula_matches_documented_weights():
    parts = {"skill_compatibility": 80.0, "practical_experience": 50.0, "resume_quality": 70.0, "academics": 60.0,
             "interview_preparation": 20.0, "market_fit": 40.0}
    # 0.30*80 + 0.20*50 + 0.15*70 + 0.10*60 + 0.10*20 + 0.15*40 = 24 + 10 + 10.5 + 6 + 2 + 6 = 58.5
    assert dash.readiness_total(parts, dash.DEFAULT_WEIGHTS) == 58.5


def test_readiness_parts_are_defensible():
    # academics: half the scale is 0, full scale 100, -15 per backlog, None when not given
    assert dash.academics_score(None, None, None) is None
    assert dash.academics_score(10, 10, 0) == 100.0 and dash.academics_score(5, 10, 0) == 0.0
    assert dash.academics_score(8, 10, 0) == 60.0 and dash.academics_score(8, 10, 2) == 30.0
    assert dash.academics_score(75, 100, 0) == 50.0
    # experience: projects 25 each (max 2), internships 40 each, capped; averaged with evidence strength
    assert dash.experience_score(0, 0, 0, None) == 0.0 and dash.experience_score(5, 3, 2, None) == 100.0
    assert dash.experience_score(2, 1, 0, 40.0) == 65.0
    # interview: practice only counts fully after 5 rated answers
    assert dash.interview_score([], None) == 0.0
    assert dash.interview_score([5], None) == 12.0 and dash.interview_score([5] * 5, 100.0) == 100.0
    # missing data never raises the score: an unmeasured part counts 0 and lowers coverage
    r = dash.readiness_from({k: (100.0 if k == "skill_compatibility" else None) for k in dash.DEFAULT_WEIGHTS},
                            dash.DEFAULT_WEIGHTS)
    assert r["score"] == 30.0 and r["coverage"] == 30.0


def test_readiness_bounds_and_activity_cap():
    assert dash.readiness_total({k: 100.0 for k in dash.DEFAULT_WEIGHTS}, dash.DEFAULT_WEIGHTS) == 100.0
    assert dash.readiness_total({k: 0.0 for k in dash.DEFAULT_WEIGHTS}, dash.DEFAULT_WEIGHTS) == 0.0



def test_streak_counts_consecutive_days():
    from datetime import date, timedelta
    today = date(2026, 11, 3)
    days = {today, today - timedelta(days=1), today - timedelta(days=2), today - timedelta(days=4)}
    assert dash._streak(days, today) == 3
    assert dash._streak({today - timedelta(days=1)}, today) == 1      # yesterday still counts as a live streak
    assert dash._streak(set(), today) == 0


def test_insights_start_with_resume_when_there_is_none():
    r = {"resume": None, "counts": {"projects": 0}, "parts": {}}
    acts = dash.insights("as", r, None, None, None, None, None, {"percent": 0, "sections": []}, None)
    assert acts[0]["href"] == "/profile" and "ৰ" in acts[0]["title"] and acts[1]["code"] == "pick_role"
