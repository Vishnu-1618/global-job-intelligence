import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services.intelligence import classify_category, evaluate_fresher_eligibility, infer_country, parse_salary


def test_data_entry_not_misclassified_as_data_and_ai():
    assert classify_category("Domestic Data Entry Operator_V2 (Apprentice)", "IT-ITeS") == "Operations & Admin"
    assert classify_category("Software Programmer_V1 (Apprentice)", "IT-ITeS") == "Software Engineering"
    assert classify_category("Data Analyst Intern", "IT-ITeS") == "Data & AI"


def test_inr_stipend_parsing_and_tamil_nadu_normalization():
    sal = parse_salary("INR 6800-25000/mo", 6800, 25000, "INR")
    assert sal is not None
    assert sal["currency"] == "INR"
    assert sal["salary_min"] == 6800
    assert sal["salary_max"] == 25000
    assert infer_country("Hosur, Tamil Nadu, India", False)[0] == "India"
    assert infer_country("CHENNAI, Tamil Nadu, India", False)[0] == "India"
    assert infer_country("MADURAI, Tamil Nadu, India", False)[0] == "India"


def test_ingest_batch_auth_validation_and_deduplication(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "INGEST_SECRET", "test-secret-value-123")
    monkeypatch.setattr(settings, "APP_ENV", "production")

    payload = {
        "source_name": "ApprenticeshipIndia",
        "items": [
            {
                "external_job_id": "naps-sec-test-1",
                "title": "Software Programmer_V1 (Apprentice)",
                "company": "Test TN Tech Pvt Ltd",
                "location": "Hosur, Tamil Nadu, India",
                "employment_type": "APPRENTICESHIP",
                "description": "Official Government of India NAPS Apprenticeship fresher/trainee eligible.",
                "raw_salary": "INR 10000-18000/mo",
                "salary_min": 10000,
                "salary_max": 18000,
                "salary_currency": "INR",
                "url": "https://www.apprenticeshipindia.gov.in/apprenticeship/opportunity-view/sec-test-1",
            },
            {
                "external_job_id": "naps-sec-exp-2",
                "title": "Senior Java Architect",
                "company": "Test Corp",
                "location": "Chennai, Tamil Nadu, India",
                "employment_type": "FULL_TIME",
                "description": "Minimum 6 years of production experience required.",
                "url": "https://www.apprenticeshipindia.gov.in/apprenticeship/opportunity-view/sec-test-2",
            },
        ],
    }

    with TestClient(app) as client:
        # Missing secret -> 401
        r_no_auth = client.post("/api/v1/sources/ingest-batch", json=payload)
        assert r_no_auth.status_code == 401

        # Wrong secret -> 401
        r_bad = client.post("/api/v1/sources/ingest-batch", json=payload, headers={"X-Ingest-Secret": "wrong"})
        assert r_bad.status_code == 401

        # Valid secret -> accepts fresher, rejects experienced
        r_ok = client.post("/api/v1/sources/ingest-batch", json=payload, headers={"X-Ingest-Secret": "test-secret-value-123"})
        assert r_ok.status_code == 200
        d1 = r_ok.json()
        assert d1["rejected_experienced"] == 1
        assert d1["created"] + d1["updated"] + d1["consolidated"] == 1

        # Replay identical batch -> zero new duplicates created
        r_replay = client.post("/api/v1/sources/ingest-batch", json=payload, headers={"X-Ingest-Secret": "test-secret-value-123"})
        assert r_replay.status_code == 200
        d2 = r_replay.json()
        assert d2["created"] == 0
        assert d2["updated"] >= 1


def test_ingest_batch_fail_closed_in_production_without_secret(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "INGEST_SECRET", "")
    monkeypatch.setattr(settings, "APP_ENV", "production")
    with TestClient(app) as client:
        r = client.post(
            "/api/v1/sources/ingest-batch",
            json={
                "source_name": "ApprenticeshipIndia",
                "items": [{
                    "external_job_id": "x1",
                    "title": "Software Intern",
                    "company": "Co",
                    "url": "https://example.com/1",
                }],
            },
        )
        assert r.status_code == 503
