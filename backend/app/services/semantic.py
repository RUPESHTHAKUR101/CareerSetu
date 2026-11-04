"""Semantic skill matching beyond exact names: transferable (related) skills.

A role or job may ask for a skill the student does not list, while the student has a closely related one
(Tableau for Power BI, MySQL for SQL, Pandas for Data Cleaning). Exact matching scores that as a plain gap; this module
recognises it as *partially covered* and says which of the student's skills carries over.

Two sources, both explainable to the student ("you have Tableau, which transfers to Power BI"):
1. RELATED: a curated map of well-known transfers between skills in the taxonomy (directional, with a strength).
2. Embedding neighbours (multilingual-e5, only with EMBEDDINGS_BACKEND=e5): the student's skill whose taxonomy
   embedding is closest to the missing skill, accepted only above a high cosine threshold (EMBED_TRANSFER_MIN), and
   capped at the curated "weak" strength. The hash test backend never produces transfers.

Credit: a transferable skill counts TRANSFER_CREDIT (0.4) of the missing skill's weight in job fit, and puts the skill
in the "partially developed" group of the skill-gap analysis. It never counts as having the skill.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import SkillTaxonomy

TRANSFER_CREDIT = 0.4
EMBED_TRANSFER_MIN = 0.90

# have -> [(missing, strength 0..1)]. Strength >= 0.6 is "strong" (same kind of tool), else "weak" (related area).
RELATED: dict[str, list[tuple[str, float]]] = {
    "Tableau": [("Power BI", 0.7), ("Data Visualization", 0.7)],
    "Power BI": [("Tableau", 0.7), ("Data Visualization", 0.7)],
    "Microsoft Excel": [("Google Sheets", 0.8), ("Data Analysis", 0.4), ("Power BI", 0.3)],
    "Google Sheets": [("Microsoft Excel", 0.7)],
    "MySQL": [("SQL", 0.8), ("PostgreSQL", 0.7), ("DBMS", 0.6)],
    "PostgreSQL": [("SQL", 0.8), ("MySQL", 0.7), ("DBMS", 0.6)],
    "MongoDB": [("DBMS", 0.4)],
    "SQL": [("MySQL", 0.6), ("PostgreSQL", 0.6), ("DBMS", 0.5)],
    "Pandas": [("Data Cleaning", 0.7), ("Data Analysis", 0.6), ("NumPy", 0.5)],
    "NumPy": [("Pandas", 0.4), ("Statistics", 0.3)],
    "Python": [("R Programming", 0.3), ("Pandas", 0.3), ("Shell Scripting", 0.3)],
    "R Programming": [("Python", 0.3), ("Statistics", 0.5)],
    "Statistics": [("Data Analysis", 0.4), ("Machine Learning", 0.3)],
    "Machine Learning": [("Deep Learning", 0.4), ("Statistics", 0.3), ("Scikit-learn", 0.5)],
    "Scikit-learn": [("Machine Learning", 0.6)],
    "Deep Learning": [("Machine Learning", 0.6), ("TensorFlow", 0.4), ("PyTorch", 0.4)],
    "TensorFlow": [("PyTorch", 0.6), ("Deep Learning", 0.6)],
    "PyTorch": [("TensorFlow", 0.6), ("Deep Learning", 0.6)],
    "JavaScript": [("TypeScript", 0.6), ("Node.js", 0.4), ("React", 0.3)],
    "TypeScript": [("JavaScript", 0.8)],
    "React": [("Angular", 0.5), ("Vue.js", 0.6), ("Next.js", 0.6)],
    "Angular": [("React", 0.5), ("Vue.js", 0.5)],
    "Vue.js": [("React", 0.5), ("Angular", 0.4)],
    "Node.js": [("Express.js", 0.6), ("REST APIs", 0.4)],
    "Express.js": [("Node.js", 0.6), ("REST APIs", 0.5)],
    "Django": [("Flask", 0.6), ("FastAPI", 0.6), ("REST APIs", 0.5)],
    "Flask": [("Django", 0.5), ("FastAPI", 0.7), ("REST APIs", 0.5)],
    "FastAPI": [("Flask", 0.7), ("Django", 0.5), ("REST APIs", 0.6)],
    "Java": [("Kotlin", 0.6), ("Object-Oriented Programming", 0.5)],
    "Kotlin": [("Java", 0.6)],
    "C++": [("C Programming", 0.7), ("Data Structures and Algorithms", 0.3), ("Object-Oriented Programming", 0.4)],
    "C Programming": [("C++", 0.5), ("Embedded Systems", 0.3)],
    "HTML": [("CSS", 0.3)],
    "CSS": [("Tailwind CSS", 0.6), ("Bootstrap", 0.6)],
    "AWS": [("Microsoft Azure", 0.6), ("Google Cloud", 0.6), ("Cloud Computing", 0.7)],
    "Microsoft Azure": [("AWS", 0.6), ("Google Cloud", 0.6), ("Cloud Computing", 0.7)],
    "Google Cloud": [("AWS", 0.6), ("Microsoft Azure", 0.6), ("Cloud Computing", 0.7)],
    "Docker": [("Kubernetes", 0.4), ("CI/CD", 0.3)],
    "Linux": [("Shell Scripting", 0.4)],
    "Git": [("GitHub", 0.8)],
    "GitHub": [("Git", 0.8)],
    "Figma": [("Adobe XD", 0.7), ("Wireframing", 0.6), ("Prototyping", 0.6)],
    "Adobe XD": [("Figma", 0.7)],
    "AutoCAD": [("SolidWorks", 0.5), ("CATIA", 0.4)],
    "SolidWorks": [("AutoCAD", 0.5), ("CATIA", 0.5)],
    "Selenium": [("Software Testing", 0.6), ("Test Case Design", 0.4)],
    "Manual Testing": [("Test Case Design", 0.5), ("Software Testing", 0.5)],
    "Content Writing": [("Copywriting", 0.6), ("SEO", 0.3)],
    "SEO": [("Digital Marketing", 0.5)],
    "Social Media Marketing": [("Digital Marketing", 0.6)],
    "Communication": [("Presentation Skills", 0.4)],
}


def _names(db: Session, ids) -> dict[str, str]:
    ids = [uuid.UUID(str(i)) for i in ids]
    if not ids:
        return {}
    return {str(r.id): r.name_en for r in db.execute(select(SkillTaxonomy).where(SkillTaxonomy.id.in_(ids))).scalars()}


def transferable(db: Session, have_ids, missing_ids) -> dict[str, dict]:
    """{missing_skill_id: {"via": student's skill name, "via_id", "strength", "source": curated|embedding}}"""
    have_ids, missing_ids = [str(x) for x in have_ids], [str(x) for x in missing_ids]
    if not have_ids or not missing_ids:
        return {}
    names = _names(db, have_ids + missing_ids)
    have_by_name = {names[h]: h for h in have_ids if h in names}
    missing_by_name = {names[m]: m for m in missing_ids if m in names}
    out: dict[str, dict] = {}
    for hname, hid in have_by_name.items():
        for target, strength in RELATED.get(hname, []):
            mid = missing_by_name.get(target)
            if mid and strength > out.get(mid, {}).get("strength", 0):
                out[mid] = {"via": hname, "via_id": hid, "strength": strength, "source": "curated"}
    left = [m for m in missing_ids if m not in out]
    if left and settings.embeddings_backend == "e5":
        rows = db.execute(text(
            "SELECT t.id AS tid, h.id AS hid, h.name_en AS hname, 1 - (t.embedding <=> h.embedding) AS sim "
            "FROM skill_taxonomy t JOIN skill_taxonomy h ON h.id = ANY(CAST(:have AS uuid[])) "
            "WHERE t.id = ANY(CAST(:miss AS uuid[])) AND t.embedding IS NOT NULL AND h.embedding IS NOT NULL"),
            {"have": have_ids, "miss": left}).all()
        for r in rows:
            sim = float(r.sim)
            tid = str(r.tid)
            if sim >= EMBED_TRANSFER_MIN and sim > out.get(tid, {}).get("similarity", 0):
                out[tid] = {"via": r.hname, "via_id": str(r.hid), "strength": 0.4, "similarity": round(sim, 3),
                            "source": "embedding"}
    return out
