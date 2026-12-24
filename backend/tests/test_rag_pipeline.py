import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.rag import chunk_job, retrieve_top_chunks, run_rag_query

SAMPLE_JOBS = [
    {
        "id": "job-py-1",
        "title": "Python Developer Intern",
        "company": "Acme India",
        "country": "India",
        "location": "Bengaluru, Karnataka",
        "employment_type": "INTERNSHIP",
        "work_arrangement": "ONSITE",
        "experience_level": "INTERNSHIP",
        "experience_label": "Internship",
        "skills": ["Python", "SQL", "FastAPI"],
        "sources": ["Greenhouse India"],
        "primary_source_name": "Greenhouse India",
        "primary_application_url": "https://boards.greenhouse.io/acme/jobs/1",
        "verification_status": "VERIFIED",
        "summary": "Internship for fresh B.Tech graduates building Python FastAPI APIs.",
    },
    {
        "id": "job-hr-2",
        "title": "HR Operations Trainee",
        "company": "Beta Corp",
        "country": "Germany",
        "location": "Berlin",
        "employment_type": "FULL_TIME",
        "work_arrangement": "HYBRID",
        "experience_level": "GRADUATE_TRAINEE",
        "experience_label": "Graduate Trainee",
        "skills": ["HR", "Operations"],
        "sources": ["Arbeitnow"],
        "primary_source_name": "Arbeitnow",
        "primary_application_url": "https://arbeitnow.com/jobs/2",
        "verification_status": "PARTIALLY_VERIFIED",
        "summary": "Graduate trainee supporting HR recruitment processes.",
    },
]


def test_chunk_and_retrieve_prioritizes_india_python_match():
    ch = chunk_job(SAMPLE_JOBS[0])
    assert "Python Developer Intern" in ch["text"]
    assert ch["url"] == "https://boards.greenhouse.io/acme/jobs/1"

    top, backend, is_sem = retrieve_top_chunks("Python FastAPI intern India", SAMPLE_JOBS, resume_skills=["Python"], top_k=2)
    assert len(top) >= 1
    assert top[0]["job_id"] == "job-py-1"
    assert isinstance(is_sem, bool)
    assert backend in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2", "deterministic_hash_384"}


@pytest.mark.anyio
async def test_run_rag_query_returns_citations_and_honest_flag():
    res = await run_rag_query("Find Python internships in India", SAMPLE_JOBS, top_k=3)
    assert res["vector_dim"] == 384
    assert res["retrieved_count"] >= 1
    assert any(c.get("job_id") == "job-py-1" for c in res["citations"])
    assert res["llm_generated"] is False


def test_api_rag_ask_endpoint():
    with TestClient(app) as client:
        r = client.post(
            "/api/v1/rag/ask",
            json={"question": "Which fresher Python jobs are available in India?", "country": "India", "top_k": 4},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["vector_dim"] == 384
        assert "citations" in data
        assert "answer" in data
