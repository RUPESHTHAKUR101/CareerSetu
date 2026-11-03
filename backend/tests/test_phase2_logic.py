"""Phase 2 pure logic: skill levels and priorities, job-match factors, roadmap pace, robots.txt and blocklist."""
from __future__ import annotations

from app.scoring.levels import level_of, priority_of, skill_levels
from app.services import market
from app.services.guidance import weeks_for_pace
from app.services.match_factors import WEIGHTS, combine, education_factor, experience_factor, factors_for, location_factor


def test_levels_follow_evidence():
    assert level_of("confirmed", 5) == "strong"
    assert level_of("confirmed", 3) == "intermediate"
    assert level_of("confirmed", 1) == "beginner"
    assert level_of("confirmed", 2, stated_level=3) == "intermediate"
    assert level_of("mentioned", 5) == "beginner"
    assert level_of(None, None) == "missing"


def test_priority_rules():
    assert priority_of("missing", True, 0.3) == "high"
    assert priority_of("missing", False, 0.7) == "medium"
    assert priority_of("missing", False, 0.4) == "low"
    assert priority_of("beginner", True, 0.9) == "medium"
    assert priority_of("strong", True, 0.9) == "low"


def test_skill_levels_from_score_meta_sorted_by_priority():
    meta = {"matched_skills": [{"skill_id": "a", "name_en": "SQL", "how": "confirmed", "must_have": True, "weight": 0.9},
                               {"skill_id": "b", "name_en": "Excel", "how": "mentioned", "must_have": True, "weight": 0.8}],
            "missing_skills": [{"skill_id": "c", "name_en": "Statistics", "must_have": True, "weight": 0.7},
                               {"skill_id": "d", "name_en": "Tableau", "must_have": False, "weight": 0.4}],
            "rubric_evidence": {"a": 4}}
    out = skill_levels(meta)
    assert [r["name_en"] for r in out["skills"]][0] == "Statistics"
    assert out["levels"] == {"strong": 1, "intermediate": 0, "beginner": 1, "missing": 2}
    assert out["priorities"] == {"high": 1, "medium": 1, "low": 2}


def test_factor_weights_keep_skills_dominant_and_sum_to_one():
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9
    assert WEIGHTS["skills"] > sum(v for k, v in WEIGHTS.items() if k != "skills")
    assert combine({k: 100.0 for k in WEIGHTS}) == 100.0


def test_individual_factors():
    assert experience_factor("Freshers welcome. Python required.", False) == 100.0
    assert experience_factor("2+ years of experience with SQL", True) == 60.0
    assert experience_factor("2-4 years experience", False) == 20.0
    assert education_factor("B.Tech in any branch", "B.Tech", "CSE") == 100.0
    assert education_factor("B.Tech in any branch", "B.Com", None) == 40.0
    assert education_factor("No degree mentioned here", "B.Sc", None) == 100.0
    assert location_factor("Guwahati, Assam", "Guwahati") == 100.0
    assert location_factor("Dibrugarh", "Jorhat") == 80.0
    assert location_factor("Remote", "Bengaluru") == 90.0
    assert location_factor("Pune", "Guwahati") == 30.0


def test_factors_for_is_deterministic():
    kw = dict(description="Graduate Trainee. B.Tech required.", job_location="Duliajan, Assam", job_role_id="r1",
              job_family="psu", target_role_id="r1", target_family="psu", degree="B.Tech", branch="Mechanical",
              preferred_location="Dibrugarh", has_experience=False)
    a, b = factors_for(70.0, **kw), factors_for(70.0, **kw)
    assert a == b and a["fit"] == round(0.6 * 70 + 0.1 * (100 + 100 + 100 + 80), 1)


def test_pace_changes_week_count_within_bounds():
    assert weeks_for_pace(8, 10) == 8
    assert weeks_for_pace(8, 20) == 4
    assert weeks_for_pace(8, 5) == 12      # 16 clamped
    assert weeks_for_pace(8, 15) == 5
    assert weeks_for_pace(8, None) == 8


def test_robots_and_blocklist():
    assert market.blocked("https://www.naukri.com/jobs-in-assam")
    assert not market.blocked("https://www.oil-india.com/rss")
    deny = "User-agent: *\nDisallow: /private/\n"
    assert market.robots_allows("https://example.org/feed.xml", fetch=lambda u: deny)
    assert not market.robots_allows("https://example.org/private/feed.xml", fetch=lambda u: deny)
    assert not market.robots_allows("https://example.org/x", fetch=lambda u: (_ for _ in ()).throw(OSError()))


def test_clean_fixture_has_no_hidden_text_regression():
    """Regression: a line drawn past the page edge was reported as hidden text on the clean EN-1 resume."""
    from pathlib import Path

    from app.parsers.resume_parser import ResumeParser
    fx = Path(__file__).parent / "fixtures"
    assert ResumeParser().parse((fx / "en1_cse_resume.pdf").read_bytes(), "en1.pdf").hidden_text == []
    assert ResumeParser().parse((fx / "en2_injection_resume.pdf").read_bytes(), "en2.pdf").hidden_text
