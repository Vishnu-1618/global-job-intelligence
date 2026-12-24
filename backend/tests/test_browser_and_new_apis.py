import pytest
from fastapi.testclient import TestClient

from app.connectors.browser_adapter import (
    BrowserSourceConfig,
    extract_jobs_from_html_heuristic,
    fetch_with_playwright,
    normalize_browser_job,
)
from app.main import app
from app.services.intelligence import evaluate_fresher_eligibility, infer_country, parse_nl_search_query

client = TestClient(app)


def test_browser_adapter_jsonld_extraction_and_normalization():
    html = """
    <html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org/",
      "@type": "JobPosting",
      "title": "Python Developer Intern",
      "description": "Internship for 2026 B.Tech graduates in Python and SQL.",
      "identifier": {"value": "IN-101"},
      "employmentType": "INTERN",
      "hiringOrganization": {"@type": "Organization", "name": "Acme India Tech"},
      "jobLocation": {"@type": "Place", "address": {"addressLocality": "Chennai", "addressRegion": "Tamil Nadu", "addressCountry": "IN"}},
      "url": "https://careers.acme-example.com/jobs/101"
    }
    </script>
    </head></html>
    """
    items = extract_jobs_from_html_heuristic(html, "https://careers.acme-example.com", "AcmeCareers")
    assert len(items) == 1
    job = items[0]
    assert job["source_name"] == "AcmeCareers"
    assert job["title"] == "Python Developer Intern"
    assert job["company"] == "Acme India Tech"
    assert "Chennai" in job["location"]
    assert job["url"] == "https://careers.acme-example.com/jobs/101"


def test_browser_adapter_normalizer_rejects_missing_url():
    assert normalize_browser_job({"title": "Intern", "url": ""}, "TestSource") is None
    assert normalize_browser_job({"title": "", "url": "https://example.com"}, "TestSource") is None


@pytest.mark.anyio
async def test_browser_adapter_disabled_config_returns_gracefully():
    cfg = BrowserSourceConfig(name="DisabledBoard", start_url="https://example.com", enabled=False)
    res = await fetch_with_playwright(cfg, check_robots=False)
    assert res["status"] == "DISABLED"
    assert res["items"] == []


def test_us_state_vs_canada_and_india_normalization():
    assert infer_country("Foster City, CA", False)[0] == "United States"
    assert infer_country("Chennai, Tamil Nadu", False)[0] == "India"
    assert infer_country("Bengaluru, Karnataka", False)[0] == "India"
    assert infer_country("Toronto, Canada", False)[0] == "Canada"


def test_strict_fresher_gate_accepts_and_rejects():
    ok, cat, _ = evaluate_fresher_eligibility("Graduate Trainee - Python", "Open to 2025/2026 fresh graduates, 0 years experience", "FULL_TIME")
    assert ok is True
    assert cat in {"GRADUATE_TRAINEE", "FRESHER_ELIGIBLE", "GRADUATE_PROGRAMME"}

    ok2, cat2, _ = evaluate_fresher_eligibility("Senior Software Engineer", "Minimum 5 years of production experience required.", "FULL_TIME")
    assert ok2 is False
    assert cat2 in {"EXPERIENCED", "ENTRY_LEVEL_EXPERIENCE_REQUIRED"}


def test_nl_search_parser_india_fresher():
    parsed = parse_nl_search_query("Python fresher jobs in Chennai posted within 7 days")
    assert parsed.get("country") == "India"
    assert "chennai" in (parsed.get("city") or "").lower()
    assert parsed.get("max_age_days") == 7


def test_mock_interview_endpoint():
    r = client.post(
        "/api/v1/assistant/mock-interview",
        json={
            "role": "Python Developer Fresher",
            "answer": "In my final year project I built a FastAPI and SQL job tracker that served 50 users and reduced search time by 40 percent.",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["questions"]) >= 3
    assert data["feedback"]["has_metrics"] is True
    assert data["feedback"]["word_count"] >= 20


def test_resume_analyze_text_endpoint():
    with TestClient(app) as c:
        r = c.post(
            "/api/v1/resumes/analyze-text",
            json={
                "text": "Education: B.Tech IT 2026. Skills: Python, SQL, FastAPI, React, Git. Projects: Built a job intelligence app serving 100 users and improved latency by 35%. Certifications: AWS Cloud Foundations."
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["completeness_score"] >= 70
        assert "Python" in data["explicit_skills"]
        assert len(data["recommended_roles"]) >= 1
