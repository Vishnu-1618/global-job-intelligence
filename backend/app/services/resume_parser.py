"""Optional PDF & DOCX resume parser and job compatibility scorer."""
from __future__ import annotations

import io
import re
from pypdf import PdfReader
from docx import Document

from app.services.intelligence import extract_skills

INFERRED_SKILL_MAP = {
    "FastAPI": ["REST API", "Python"],
    "Django": ["Python", "SQL"],
    "React": ["JavaScript", "HTML", "CSS"],
    "Next.js": ["React", "TypeScript"],
    "Kubernetes": ["Docker", "Linux"],
    "Terraform": ["AWS", "Linux"],
    "PyTorch": ["Python", "Machine Learning"],
    "TensorFlow": ["Python", "Machine Learning"],
}


def extract_text_from_bytes(content: bytes, file_type: str) -> str:
    ft = file_type.lower().lstrip(".")
    if ft == "pdf":
        reader = PdfReader(io.BytesIO(content))
        if getattr(reader, "is_encrypted", False):
            raise ValueError("This PDF is password-protected. Please upload an unlocked PDF or DOCX.")
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if ft == "docx":
        doc = Document(io.BytesIO(content))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        # Also extract text from tables (common in 2-column fresher resumes)
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_txt:
                    parts.append(row_txt)
        return "\n".join(parts).strip()
    raise ValueError(f"Unsupported resume format: {file_type}. Only PDF and DOCX are supported.")


def analyze_resume_text(text: str) -> dict:
    explicit_skills = extract_skills(text)
    inferred_skills: list[str] = []
    for sk in explicit_skills:
        for inf in INFERRED_SKILL_MAP.get(sk, []):
            if inf not in explicit_skills and inf not in inferred_skills:
                inferred_skills.append(inf)

    low = text.lower()
    sections = {
        "education": _extract_section_hint(text, ["education", "academic", "b.tech", "bachelor", "master", "university", "college"]),
        "experience": _extract_section_hint(text, ["experience", "employment", "work history", "intern", "engineer at", "developer at"]),
        "projects": _extract_section_hint(text, ["projects", "personal projects", "academic projects"]),
        "certifications": _extract_section_hint(text, ["certifications", "certificates", "aws certified", "google certified"]),
    }

    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    word_count = len(re.findall(r"\w+", text))
    summary = (
        f"Extracted {word_count} words, {len(explicit_skills)} explicit skill(s), and "
        f"{len(inferred_skills)} related inferred skill(s)."
    )

    return {
        "explicit_skills": explicit_skills,
        "inferred_skills": inferred_skills,
        "structured_profile": {
            "word_count": word_count,
            "email_detected": email_match.group(0) if email_match else None,
            "sections_found": {k: bool(v) for k, v in sections.items()},
            "section_snippets": sections,
            "has_metrics": bool(re.search(r"\b\d+%\b|\$\d+|\b\d+\s*(users|requests|ms|x)\b", low)),
        },
        "summary": summary,
    }


def _extract_section_hint(text: str, keywords: list[str]) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    hits = [ln for ln in lines if any(k in ln.lower() for k in keywords)]
    return " | ".join(hits[:3])[:300]


def score_job_compatibility(resume_skills: list[str], job_skills: list[str], job_title: str = "") -> dict:
    if not resume_skills:
        return {"available": False, "score": None, "matched_skills": [], "missing_skills": job_skills, "explanation": "No resume uploaded."}
    if not job_skills:
        return {"available": True, "score": 50, "matched_skills": [], "missing_skills": [], "explanation": "Job listing did not specify structured skills; score is neutral."}

    rset = {s.lower(): s for s in resume_skills}
    matched = [s for s in job_skills if s.lower() in rset]
    missing = [s for s in job_skills if s.lower() not in rset]
    score = round((len(matched) / len(job_skills)) * 100)
    return {
        "available": True,
        "score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "explanation": f"Matches {len(matched)} of {len(job_skills)} extracted required skills for {job_title or 'this role'}. Score is a recommendation aid, not a hiring probability.",
    }
