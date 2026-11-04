"""ScoringEngine: score(resume, role_profile, lang) -> ScoreResult.

The headline number is computed here, in code, from component sub-scores and the versioned weights of
`scoring_configs` (spec 6.2). The LLM only ever fills rubric fields (0-5 integers) that arrive in `resume.rubric`.
`lang` changes nothing numeric: it only picks which language `ScoreResult.summary_lines` is written in, so the
same resume gives the identical total whichever language the student reads it in (spec 6.3, test AS-3).

Top fixes are ranked by *simulated* gain: each candidate fix is applied to a copy of the inputs, the total is
recomputed, and the difference is the expected gain.
"""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from . import texts
from .checks import completeness_items, parseability_items, word_count
from .match import haystack, tag_test

COMPONENTS = (
    "skill_coverage", "evidence_strength", "recency_depth", "role_signals",
    "parseability", "language_clarity", "completeness",
)
MAX_CLARITY_WEIGHT = 0.10
MUST_HAVE_PENALTY = 0.35         # coverage is scaled down by up to 35% as the share of missing must-haves rises
MENTION_ONLY_CREDIT = 0.5        # a role skill only mentioned in the text (not confirmed) earns half weight
# Coverage credit of a resume skill by its rubric evidence (0-5): used in a project/job (>=3) = full; used in
# coursework (2) = 0.75; only listed (<=1) = 0.5, the same as a mention. Before, listing a skill earned full credit, so a
# keyword list out-scored real evidence on coverage (docs/SCORING_REVIEW.md, F-1).
def evidence_credit(e: int | None) -> float:
    e = 2 if e is None else int(e)
    return 1.0 if e >= 3 else (0.75 if e == 2 else 0.5)


# Relevance gate: the resume-quality components (layout, completeness, clarity, recency) and role signals only count in
# full once the resume covers RELEVANCE_FULL_AT% of the role's skills; at 0% they count a quarter. Before, a polished
# resume with no relevant skill scored ~35/100 for an unrelated role (F-2). The gate is reported with the components.
GATED = ("recency_depth", "role_signals", "parseability", "language_clarity", "completeness")
RELEVANCE_FULL_AT = 40.0
RELEVANCE_FLOOR = 0.25


def relevance_gate(coverage: float) -> float:
    return RELEVANCE_FLOOR + (1 - RELEVANCE_FLOOR) * min(1.0, max(0.0, coverage) / RELEVANCE_FULL_AT)

DEFAULT_WEIGHTS = {
    "skill_coverage": 0.35, "evidence_strength": 0.20, "recency_depth": 0.10, "role_signals": 0.10,
    "parseability": 0.10, "language_clarity": 0.05, "completeness": 0.10,
}


@dataclass
class RoleSkill:
    skill_id: str
    name_en: str
    weight: float
    must_have: bool
    name_as: str | None = None
    aliases: list[str] = field(default_factory=list)


@dataclass
class RoleProfile:
    role_id: str
    title_en: str
    title_as: str
    role_family: str
    skills: list[RoleSkill]
    config: dict = field(default_factory=dict)
    weights: dict = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    config_id: str | None = None
    config_version: int | None = None
    snapshot_id: str | None = None
    confidence: str = "medium"


@dataclass
class ResumeSkill:
    skill_id: str
    name_en: str
    evidence_line: str | None = None
    level: int | None = None
    confirmed: bool = True
    declared_only: bool = False      # typed in the profile, not shown on the resume: half credit, like "mentioned"


@dataclass
class Rubric:
    """LLM-filled (or heuristic) rubric. Integers 0-5 only; code turns them into points."""
    evidence: dict[str, int] = field(default_factory=dict)   # skill_id -> 0..5
    recency_depth: int = 0
    clarity: int = 0
    source: str = "heuristic"


@dataclass
class ResumeFacts:
    raw_text: str
    lines: list[str]
    sections: dict[str, str]
    skills: list[ResumeSkill]
    rubric: Rubric
    hidden_text: list[str] = field(default_factory=list)
    unreadable_reasons: list[str] = field(default_factory=list)
    page_count: int = 1
    has_tables: bool = False
    has_images: bool = False
    contact: dict = field(default_factory=dict)
    is_text_profile: bool = False


@dataclass
class ScoreResult:
    total: float
    components: dict
    top_fixes: list[dict]
    matched_skills: list[dict]
    missing_skills: list[dict]
    weights: dict
    confidence: str
    summary_lines: list[str]

    def to_json(self) -> dict:
        return asdict(self)


def _round2(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def normalise_weights(weights: dict) -> dict:
    w = {k: max(0.0, float(weights.get(k, 0.0))) for k in COMPONENTS}
    if w["language_clarity"] > MAX_CLARITY_WEIGHT:
        w["language_clarity"] = MAX_CLARITY_WEIGHT
    total = sum(w.values()) or 1.0
    w = {k: v / total for k, v in w.items()}
    # Renormalising can push clarity above the cap again only if it was the only weight; keep the hard cap.
    if w["language_clarity"] > MAX_CLARITY_WEIGHT + 1e-9:
        excess = w["language_clarity"] - MAX_CLARITY_WEIGHT
        w["language_clarity"] = MAX_CLARITY_WEIGHT
        others = [k for k in COMPONENTS if k != "language_clarity"]
        for k in others:
            w[k] += excess / len(others)
    return w


class ScoringEngine:
    def score(self, resume: ResumeFacts, role_profile: RoleProfile, lang: str = "en") -> ScoreResult:
        weights = normalise_weights(role_profile.weights or DEFAULT_WEIGHTS)
        if not role_profile.config.get("signals"):
            # No role signals configured: the component cannot be measured. It used to score 100 (free points for
            # every student); its weight now goes to the other components instead (docs/SCORING_REVIEW.md, F-3).
            weights = normalise_weights({**weights, "role_signals": 0.0})
        comps, matched, missing = self._components(resume, role_profile)
        total = self._total(comps, weights)
        fixes = self._top_fixes(resume, role_profile, weights, total)
        gate = relevance_gate(comps["skill_coverage"]["score"])
        components = {
            k: {"score": _round2(comps[k]["score"]), "weight": round(weights[k], 4),
                "points": _round2(comps[k]["score"] * weights[k] * (gate if k in GATED else 1.0)),
                "details": {**comps[k]["details"], **({"relevance_gate": round(gate, 3)} if k in GATED else {})}}
            for k in COMPONENTS
        }
        lines = texts.summary_lines(lang, total, role_profile, components, fixes)
        return ScoreResult(
            total=total, components=components, top_fixes=fixes, matched_skills=matched,
            missing_skills=missing, weights={k: round(v, 4) for k, v in weights.items()},
            confidence=role_profile.confidence, summary_lines=lines,
        )

    # ── totals ──────────────────────────────────────────────────────────────
    @staticmethod
    def _total(comps: dict, weights: dict) -> float:
        gate = relevance_gate(comps["skill_coverage"]["score"])
        raw = sum(comps[k]["score"] * weights[k] * (gate if k in GATED else 1.0) for k in COMPONENTS)
        return _round2(min(100.0, max(0.0, raw)))

    def total_only(self, resume: ResumeFacts, role: RoleProfile, weights: dict) -> float:
        comps, _, _ = self._components(resume, role)
        return self._total(comps, weights)

    # ── components ──────────────────────────────────────────────────────────
    def _components(self, r: ResumeFacts, role: RoleProfile):
        hay = haystack("\n".join(r.lines))
        have = {s.skill_id: s for s in r.skills}
        total_w = sum(rs.weight for rs in role.skills) or 1.0
        got_w = 0.0
        matched: list[dict] = []
        missing: list[dict] = []
        missing_must = 0
        for rs in role.skills:
            if rs.skill_id in have and have[rs.skill_id].declared_only:
                got_w += rs.weight * MENTION_ONLY_CREDIT
                matched.append({"skill_id": rs.skill_id, "name_en": rs.name_en, "name_as": rs.name_as,
                                "must_have": rs.must_have, "weight": rs.weight, "how": "declared",
                                "evidence_line": None})
            elif rs.skill_id in have:
                got_w += rs.weight * evidence_credit(r.rubric.evidence.get(rs.skill_id))
                matched.append({"skill_id": rs.skill_id, "name_en": rs.name_en, "name_as": rs.name_as,
                                "must_have": rs.must_have, "weight": rs.weight, "how": "confirmed",
                                "evidence_line": have[rs.skill_id].evidence_line})
            elif any(tag_test(n)(hay) for n in [rs.name_en, *rs.aliases] if n):
                got_w += rs.weight * MENTION_ONLY_CREDIT
                matched.append({"skill_id": rs.skill_id, "name_en": rs.name_en, "name_as": rs.name_as,
                                "must_have": rs.must_have, "weight": rs.weight, "how": "mentioned",
                                "evidence_line": None})
            else:
                missing.append({"skill_id": rs.skill_id, "name_en": rs.name_en, "name_as": rs.name_as,
                                "must_have": rs.must_have, "weight": rs.weight})
                if rs.must_have:
                    missing_must += 1
        # Multiplicative must-have penalty: a subtraction could wipe out real partial coverage (2 of 4 must-haves
        # used to give 0), which tells the student nothing.
        must_total = sum(1 for rs in role.skills if rs.must_have) or 1
        coverage = 100.0 * got_w / total_w * (1 - MUST_HAVE_PENALTY * missing_must / must_total)

        # Evidence strength: rubric 0-5 per matched role skill, weighted by role weight.
        ev_num = ev_den = 0.0
        for m in matched:
            e = int(r.rubric.evidence.get(m["skill_id"], 1 if m["how"] == "mentioned" else 2))
            e = max(0, min(5, e))
            if m["how"] in ("mentioned", "declared"):
                e = min(e, 2)
            ev_num += m["weight"] * e
            ev_den += m["weight"]
        evidence = 100.0 * ev_num / (5.0 * ev_den) if ev_den else 0.0

        recency = 20.0 * max(0, min(5, int(r.rubric.recency_depth)))
        clarity = 20.0 * max(0, min(5, int(r.rubric.clarity)))

        sig_items = []
        for sig in role.config.get("signals", []):
            ok = False
            if sig.get("section"):
                ok = sig["section"] in r.sections
            if not ok and sig.get("any"):
                ok = any(n and tag_test(n)(hay) for n in sig["any"])
            sig_items.append({"key": sig["key"], "ok": ok, "points": float(sig.get("points", 1))})
        sig_total = sum(i["points"] for i in sig_items)
        signals = 100.0 * sum(i["points"] for i in sig_items if i["ok"]) / sig_total if sig_total else 100.0

        parse_items = parseability_items(r)
        parse = 100.0 * sum(i["points"] for i in parse_items if i["ok"]) / sum(i["points"] for i in parse_items)

        comp_items = completeness_items(r)
        complete = 100.0 * sum(i["points"] for i in comp_items if i["ok"]) / sum(i["points"] for i in comp_items)

        comps = {
            "skill_coverage": {"score": coverage, "details": {
                "matched_weight": round(got_w, 3), "total_weight": round(total_w, 3),
                "missing_must_have": missing_must}},
            "evidence_strength": {"score": evidence, "details": {"rubric_source": r.rubric.source}},
            "recency_depth": {"score": recency, "details": {"rubric": int(r.rubric.recency_depth)}},
            "role_signals": {"score": signals, "details": {"items": sig_items}},
            "parseability": {"score": parse, "details": {"items": parse_items, "words": word_count(r)}},
            "language_clarity": {"score": clarity, "details": {"rubric": int(r.rubric.clarity)}},
            "completeness": {"score": complete, "details": {"items": comp_items}},
        }
        return comps, matched, missing

    # ── fixes ───────────────────────────────────────────────────────────────
    def _candidates(self, r: ResumeFacts, role: RoleProfile) -> list[dict]:
        comps, matched, missing = self._components(r, role)
        cands: list[dict] = []
        for m in sorted(missing, key=lambda x: (not x["must_have"], -x["weight"]))[:5]:
            cands.append({"code": "learn_skill", "skill_id": m["skill_id"], "skill": m["name_en"],
                          "must_have": m["must_have"]})
        for m in matched:
            e = r.rubric.evidence.get(m["skill_id"], 2)
            if m["how"] in ("mentioned", "declared") or e < 3:
                cands.append({"code": "add_evidence", "skill_id": m["skill_id"], "skill": m["name_en"]})
        for it in comps["role_signals"]["details"]["items"]:
            if not it["ok"]:
                sig = next(s for s in role.config.get("signals", []) if s["key"] == it["key"])
                cands.append({"code": "add_signal", "signal": it["key"],
                              "label_en": sig.get("label_en", it["key"]), "label_as": sig.get("label_as", it["key"])})
        for it in comps["parseability"]["details"]["items"]:
            if not it["ok"]:
                cands.append({"code": "parse_" + it["key"]})
        for it in comps["completeness"]["details"]["items"]:
            if not it["ok"]:
                cands.append({"code": "complete_" + it["key"]})
        if r.rubric.clarity < 4:
            cands.append({"code": "improve_clarity"})
        if r.rubric.recency_depth < 4:
            cands.append({"code": "add_depth"})
        return cands

    @staticmethod
    def _apply(r: ResumeFacts, role: RoleProfile, fix: dict) -> ResumeFacts:
        # A shallow copy plus fresh copies of the containers a fix may change: the same result as a deep copy at a
        # fraction of the cost (this runs once per candidate fix, ~20 times per score).
        s = copy.copy(r)
        s.skills = list(r.skills)
        s.rubric = copy.copy(r.rubric)
        s.rubric.evidence = dict(r.rubric.evidence)
        s.sections = dict(r.sections)
        s.lines = list(r.lines)
        s.contact = dict(r.contact)
        code = fix["code"]
        if code == "learn_skill":
            s.skills.append(ResumeSkill(skill_id=fix["skill_id"], name_en=fix["skill"], evidence_line="(planned)", level=2))
            s.rubric.evidence[fix["skill_id"]] = 3
        elif code == "add_evidence":
            if not any(x.skill_id == fix["skill_id"] for x in s.skills):
                s.skills.append(ResumeSkill(skill_id=fix["skill_id"], name_en=fix["skill"], level=3))
            s.rubric.evidence[fix["skill_id"]] = 4
        elif code == "add_signal":
            sig = next(x for x in role.config.get("signals", []) if x["key"] == fix["signal"])
            if sig.get("section"):
                s.sections[sig["section"]] = "(added)"
            if sig.get("any"):
                s.lines.append(sig["any"][0])
        elif code == "improve_clarity":
            s.rubric.clarity = min(5, max(s.rubric.clarity, 3) + 1)
        elif code == "add_depth":
            s.rubric.recency_depth = min(5, max(s.rubric.recency_depth, 3) + 1)
        elif code.startswith("parse_"):
            key = code[len("parse_"):]
            if key == "text_layer":
                s.unreadable_reasons = []
            elif key == "simple_layout":
                s.has_tables = False
                s.has_images = False
            elif key == "length":
                s.lines = s.lines + ["detail " * 260]
            elif key == "pages":
                s.page_count = 1
            elif key == "sections":
                for sec in ("education", "skills", "projects", "experience"):
                    s.sections.setdefault(sec, "(added)")
        elif code.startswith("complete_"):
            key = code[len("complete_"):]
            if key == "contact":
                s.contact = {**s.contact, "emails": ["x@example.com"], "phones": ["9999999999"]}
            elif key == "links":
                s.contact = {**s.contact, "github": "github.com/x", "linkedin": "linkedin.com/in/x"}
            else:
                s.sections[key] = "(added)"
        return s

    def _top_fixes(self, r: ResumeFacts, role: RoleProfile, weights: dict, base_total: float, n: int = 3) -> list[dict]:
        ranked = []
        seen = set()
        for fix in self._candidates(r, role):
            key = (fix["code"], fix.get("skill_id"), fix.get("signal"))
            if key in seen:
                continue
            seen.add(key)
            gain = _round2(self.total_only(self._apply(r, role, fix), role, weights) - base_total)
            if gain <= 0:
                continue
            ranked.append({**fix, "gain": gain, **texts.fix_text(fix)})
        ranked.sort(key=lambda f: (-f["gain"], f["code"], f.get("skill", "")))
        # Two section fixes can both boil down to "add a Projects section": keep the one worth more.
        unique, projects_seen = [], False
        for f in ranked:
            about_projects = not f.get("skill_id") and "projects" in f["title_en"].lower()
            if about_projects and projects_seen:
                continue
            projects_seen = projects_seen or about_projects
            unique.append(f)
        return unique[:n]
