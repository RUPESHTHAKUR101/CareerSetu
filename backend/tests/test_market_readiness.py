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
    parts = {"role_score": 80.0, "roadmap_progress": 40.0, "profile_completeness": 50.0, "application_activity": 20.0}
    # 0.5*80 + 0.25*40 + 0.15*50 + 0.10*20 = 40 + 10 + 7.5 + 2 = 59.5
    assert dash.readiness_total(parts, dash.DEFAULT_WEIGHTS) == 59.5


def test_readiness_bounds_and_activity_cap():
    assert dash.readiness_total({k: 100.0 for k in dash.DEFAULT_WEIGHTS}, dash.DEFAULT_WEIGHTS) == 100.0
    assert dash.readiness_total({k: 0.0 for k in dash.DEFAULT_WEIGHTS}, dash.DEFAULT_WEIGHTS) == 0.0
    assert dash.activity_score({"applied": 10}) == 100.0
    assert dash.activity_score({"saved": 1, "drafted": 1}) == 30.0


def test_streak_counts_consecutive_days():
    from datetime import date, timedelta
    today = date(2026, 11, 3)
    days = {today, today - timedelta(days=1), today - timedelta(days=2), today - timedelta(days=4)}
    assert dash._streak(days, today) == 3
    assert dash._streak({today - timedelta(days=1)}, today) == 1      # yesterday still counts as a live streak
    assert dash._streak(set(), today) == 0


def test_next_actions_start_with_onboarding_when_no_resume():
    acts = dash.next_actions("as", None, None, None, None, {}, [])
    assert acts[0]["href"] == "/onboarding" and "ৰ" in acts[0]["title"]
