import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.main import app
from app.services.embeddings import compute_hybrid_match
from app.services.resume_parser import extract_text_from_bytes


def test_docx_table_extraction():
    doc = Document()
    doc.add_paragraph("Vishnu R — B.Tech IT 2026")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Skills"
    tbl.cell(0, 1).text = "Python, FastAPI, PostgreSQL"
    tbl.cell(1, 0).text = "Projects"
    tbl.cell(1, 1).text = "GlobalJobIQ AI Platform"
    buf = io.BytesIO()
    doc.save(buf)
    extracted = extract_text_from_bytes(buf.getvalue(), "docx")
    assert "Python, FastAPI, PostgreSQL" in extracted
    assert "GlobalJobIQ AI Platform" in extracted


def test_corrupted_pdf_and_docx_return_clear_400():
    with TestClient(app) as client:
        r_pdf = client.post(
            "/api/v1/resumes/extract-file",
            files={"file": ("broken.pdf", b"%PDF-1.4 corrupted garbage bytes", "application/pdf")},
        )
        assert r_pdf.status_code == 400
        assert "parse" in r_pdf.json()["detail"].lower()

        r_docx = client.post(
            "/api/v1/resumes/extract-file",
            files={"file": ("broken.docx", b"not a zip docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r_docx.status_code == 400


def test_comparison_ranking_strong_gt_partial_gt_unrelated():
    resume = "B.Tech IT 2026 fresher skilled in Python, FastAPI, SQL, PostgreSQL, React, Git."
    skills = ["Python", "FastAPI", "SQL", "PostgreSQL", "React", "Git"]

    strong = compute_hybrid_match(
        resume, skills, "Python FastAPI Developer Intern",
        "Seeking Python fresher with FastAPI, SQL, and PostgreSQL experience.",
        ["Python", "FastAPI", "SQL", "PostgreSQL"], True,
    )
    partial = compute_hybrid_match(
        resume, skills, "Software Engineer Trainee",
        "Build web tools with Python, Docker, Kubernetes, and AWS.",
        ["Python", "Docker", "Kubernetes", "AWS"], True,
    )
    unrelated = compute_hybrid_match(
        resume, skills, "HR Payroll Executive Trainee",
        "Manage employee payroll, recruitment, compliance, and onboarding.",
        ["HR", "Payroll", "Recruitment", "Compliance"], True,
    )

    assert strong["match_score"] > partial["match_score"] > unrelated["match_score"]
    assert "Docker" in partial["missing_skills"]
    assert strong["llm_generated"] is False
