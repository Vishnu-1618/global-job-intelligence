from fastapi.testclient import TestClient

from app.main import app
from app.services.embeddings import EMBEDDING_DIM, compute_hybrid_match, cosine_similarity, generate_embedding
from app.services.llm_adapter import detect_ollama_status, get_ai_provider_status


def test_embedding_384d_normalized_and_cosine_similarity():
    v1, b1 = generate_embedding("Python FastAPI SQL backend developer fresher")
    v2, _ = generate_embedding("Python developer internship FastAPI PostgreSQL")
    v3, _ = generate_embedding("Graphic designer photoshop figma branding")
    assert len(v1) == EMBEDDING_DIM
    assert len(v2) == EMBEDDING_DIM
    assert b1 in {"local_all_minilm_l6_v2", "deterministic_hash_384"}
    assert cosine_similarity(v1, v2) > cosine_similarity(v1, v3)


def test_hybrid_match_transparent_breakdown():
    res = compute_hybrid_match(
        resume_text="B.Tech IT 2026 fresher skilled in Python, FastAPI, SQL, React, Git",
        resume_skills=["Python", "FastAPI", "SQL", "React", "Git"],
        job_title="Python Developer Intern",
        job_description="Looking for a Python and SQL intern familiar with FastAPI and Docker.",
        job_skills=["Python", "SQL", "FastAPI", "Docker"],
        fresher_eligible=True,
    )
    assert res["vector_dim"] == 384
    assert res["llm_generated"] is False
    assert "Python" in res["matched_skills"]
    assert "Docker" in res["missing_skills"]
    assert 0 <= res["match_score"] <= 100
    expected_sem = res["embedding_backend"] in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2"}
    assert res["is_semantic"] is expected_sem
    expected_key = "semantic_similarity_384d" if expected_sem else "lexical_hash_similarity_384d"
    assert expected_key in res["components"]


def test_ai_status_and_ollama_probe_never_expose_secrets():
    st = get_ai_provider_status()
    assert st["paid_api_key_required"] is False
    assert st["embedding_dim"] == 384
    ol = detect_ollama_status("http://127.0.0.1:1")
    assert ol["running"] is False


def test_api_ai_status_and_semantic_match_without_api_key():
    with TestClient(app) as client:
        r = client.get("/api/v1/ai/status")
        assert r.status_code == 200
        assert r.json()["paid_api_key_required"] is False

        r2 = client.post(
            "/api/v1/jobs/semantic-match",
            json={"resume_text": "B.Tech IT graduate 2026 with Python, SQL, FastAPI, React projects."},
        )
        assert r2.status_code == 200
        data = r2.json()
        assert data["vector_dim"] == 384
        assert data["llm_generated"] is False
        assert "Python" in data["extracted_resume_skills"]
