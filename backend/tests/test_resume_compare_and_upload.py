import io
from datetime import datetime, timezone

from docx import Document
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import app
from app.models.entities import Company, Job


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for ln in lines:
        doc.add_paragraph(ln)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_extract_file_rejects_unsupported_and_empty():
    with TestClient(app) as client:
        r_bad = client.post(
            "/api/v1/resumes/extract-file",
            files={"file": ("notes.txt", b"Python SQL FastAPI", "text/plain")},
        )
        assert r_bad.status_code == 400

        r_empty = client.post(
            "/api/v1/resumes/extract-file",
            files={"file": ("empty.docx", b"", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r_empty.status_code == 400


def test_extract_file_parses_real_docx():
    content = _make_docx_bytes([
        "Arjun K",
        "Education: B.Tech Information Technology 2026",
        "Skills: Python, SQL, FastAPI, React, Git",
        "Projects: Built a job tracker serving 200 users and improved latency by 30%.",
        "Certifications: AWS Cloud Practitioner",
    ])
    with TestClient(app) as client:
        r = client.post(
            "/api/v1/resumes/extract-file",
            files={"file": ("resume.docx", content, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["filename"] == "resume.docx"
        assert "Python" in d["explicit_skills"]
        assert d["graduation_year_detected"] == "2026"
        assert d["completeness_score"] >= 70


def test_compare_jobs_multiple_sorted_and_handles_missing_ids():
    with TestClient(app) as client:
        with SessionLocal() as db:
            comp = db.query(Company).filter_by(normalized_name="comparetestco").first()
            if not comp:
                comp = Company(name="CompareTestCo", normalized_name="comparetestco")
                db.add(comp)
                db.flush()
            j1 = Job(
                company_id=comp.id,
                normalized_title="Python FastAPI Intern",
                title_key="python fastapi intern",
                country="India",
                normalized_location="Chennai, Tamil Nadu",
                job_category="Software Engineering",
                employment_type="INTERNSHIP",
                work_arrangement="ONSITE",
                experience_level="INTERNSHIP",
                description="Build Python FastAPI SQL APIs for fresh graduates.",
                required_skills=["Python", "FastAPI", "SQL", "Docker"],
                posting_date=datetime.now(timezone.utc),
                availability_status="ACTIVE",
                primary_application_url="https://example.com/j1",
                primary_source_name="Test",
                verification_status="VERIFIED",
            )
            j2 = Job(
                company_id=comp.id,
                normalized_title="HR Operations Trainee",
                title_key="hr operations trainee",
                country="India",
                normalized_location="Mumbai",
                job_category="Operations & Admin",
                employment_type="FULL_TIME",
                work_arrangement="ONSITE",
                experience_level="GRADUATE_TRAINEE",
                description="Manage HR recruitment operations and onboarding.",
                required_skills=["HR", "Operations"],
                posting_date=datetime.now(timezone.utc),
                availability_status="ACTIVE",
                primary_application_url="https://example.com/j2",
                primary_source_name="Test",
                verification_status="VERIFIED",
            )
            db.add_all([j1, j2])
            db.commit()
            id1, id2 = j1.id, j2.id

        # Empty selection -> 422
        r_empty = client.post(
            "/api/v1/resumes/compare-jobs",
            json={"resume_text": "B.Tech IT Python SQL FastAPI", "job_ids": []},
        )
        assert r_empty.status_code == 422

        # Multi-job compare with one deleted/non-existent ID
        r = client.post(
            "/api/v1/resumes/compare-jobs",
            json={
                "resume_text": "B.Tech IT 2026 Education. Skills: Python, FastAPI, SQL, React.",
                "resume_skills": ["Python", "FastAPI", "SQL"],
                "job_ids": [id2, id1, "deleted-job-id-999"],
            },
        )
        assert r.status_code == 200
        d = r.json()
        assert d["compared_count"] == 2
        assert "deleted-job-id-999" in d["missing_or_deleted_job_ids"]
        # Sorted by relevance: Python FastAPI Intern must rank #1
        assert d["comparisons"][0]["job_id"] == id1
        assert "Docker" in d["comparisons"][0]["not_found_in_resume"]
        assert "Python" in d["comparisons"][0]["matched_skills"]
        assert d["comparisons"][0]["llm_generated"] is False

        # Verify job detail exposes separate posting_date vs first_discovered_at
        jd = client.get(f"/api/v1/jobs/{id1}")
        assert jd.status_code == 200
        jdata = jd.json()
        assert "first_discovered_at" in jdata
        assert "last_updated_at" in jdata
        assert "posting_date" in jdata
