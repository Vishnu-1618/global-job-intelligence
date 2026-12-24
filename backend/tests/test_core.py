from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.services.intelligence import (
    classify_category,
    duplicate_similarity,
    evaluate_verification,
    extract_international_evidence,
    extract_skills,
    parse_nl_search_query,
    parse_salary,
)
from app.services.resume_parser import analyze_resume_text, score_job_compatibility


def test_skill_extraction_and_category():
    skills = extract_skills("Looking for a Python, FastAPI, PostgreSQL and React developer")
    assert "Python" in skills
    assert "Fastapi" in skills or "FastAPI" in skills
    assert "React" in skills
    assert classify_category("Senior Backend Software Engineer") == "Software Engineering"
    assert classify_category("Digital Marketing Manager") == "Marketing"


def test_salary_parsing_and_normalization():
    sal = parse_salary("$100k - $130k / year")
    assert sal is not None
    assert sal["currency"] == "USD"
    assert sal["salary_min"] == 100000
    assert sal["salary_max"] == 130000
    assert sal["salary_type"] == "OFFICIAL_EMPLOYER_DISCLOSED"


def test_verification_flags_suspicious_and_never_false_verifies():
    res = evaluate_verification(
        "Remote Data Entry",
        "Pay a registration fee via WhatsApp only for guaranteed income.",
        "Unknown Co",
        "Other",
        "http://example.com/job",
        datetime.now(timezone.utc),
    )
    assert res["verification_status"] == "SUSPICIOUS"
    assert len(res["risk_indicators"]) >= 2

    legit = evaluate_verification(
        "Python Engineer",
        "Build APIs with Python and SQL.",
        "Acme Corp",
        "Remotive",
        "https://remotive.com/remote-jobs/123",
        datetime.now(timezone.utc),
    )
    assert legit["verification_status"] == "PARTIALLY_VERIFIED"


def test_duplicate_similarity_prevents_false_merge():
    same = duplicate_similarity(
        "Senior Python Developer", "Remote Europe", "Build FastAPI services with PostgreSQL",
        "Senior Python Developer", "Remote - Europe", "Build FastAPI services with PostgreSQL",
    )
    diff = duplicate_similarity(
        "Senior Python Developer", "Berlin", "Build FastAPI APIs",
        "Marketing Coordinator", "London", "Manage SEO campaigns",
    )
    assert same >= 0.80
    assert diff < 0.50


def test_international_evidence_and_nl_parser():
    ev = extract_international_evidence("We offer visa sponsorship and relocation package for candidates. Fluent English required.")
    assert ev["visa_sponsorship_status"] == "EXPLICITLY_MENTIONED"
    assert ev["relocation_status"] == "EXPLICITLY_MENTIONED"
    assert "English" in ev["language_requirements"]

    parsed = parse_nl_search_query("Find remote python jobs in Germany with visa sponsorship last 15 days $80k")
    assert parsed["work_arrangement"] == "REMOTE"
    assert parsed["country"] == "Germany"
    assert parsed["visa_only"] is True
    assert parsed["max_age_days"] == 15
    assert parsed["min_salary_usd"] == 80000


def test_resume_analysis_and_compatibility():
    analysis = analyze_resume_text("Skills: Python, FastAPI, SQL, Docker. Education: B.Tech CS. Built 3 projects.")
    assert "Python" in analysis["explicit_skills"]
    assert analysis["structured_profile"]["sections_found"]["education"] is True
    comp = score_job_compatibility(["Python", "SQL"], ["Python", "SQL", "Docker", "AWS"], "Backend Eng")
    assert comp["score"] == 50
    assert "AWS" in comp["missing_skills"]


def test_country_normalization_and_negation_verification():
    from app.core.config import Settings
    from app.services.intelligence import evaluate_fresher_eligibility, classify_experience, fresher_eligibility_info, infer_country, normalize_country_query, detect_listing_language
    assert classify_experience("AI / Generative AI Intern") == "INTERNSHIP"
    assert classify_experience("Graduate Trainee Software Engineer") == "GRADUATE_TRAINEE"
    assert classify_experience("Python Developer", "Fresher with no experience welcome") == "FRESHER_ELIGIBLE"
    assert classify_experience("Senior Software Engineer", "5+ years experience") == "EXPERIENCED"
    assert classify_experience("Junior Developer", "Requires minimum 3 years of professional experience") == "ENTRY_LEVEL_EXPERIENCE_REQUIRED"
    assert classify_experience("Software Engineer", "Build APIs and services.") == "ELIGIBILITY_UNCLEAR"
    assert evaluate_fresher_eligibility("Software Engineer Intern", "Student internship")[0] is True
    assert evaluate_fresher_eligibility("Senior Backend Engineer", "5+ years Python")[0] is False
    assert evaluate_fresher_eligibility("Product Manager", "Lead product roadmap")[0] is False
    assert fresher_eligibility_info("INTERNSHIP", "ML Intern")[0] is True
    assert fresher_eligibility_info("EXPERIENCED", "Senior Engineer")[0] is False
    assert fresher_eligibility_info("ELIGIBILITY_UNCLEAR", "Engineer")[0] is False
    inr = parse_salary(None, 600000, 900000, "INR", "ANNUAL")
    assert inr is not None and "LPA" in inr["raw_text"]
    assert Settings(DATABASE_URL="postgres://u:p@aws-0-ap-south-1.pooler.supabase.com:5432/postgres").normalized_database_url == "postgresql+psycopg2://u:p@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
    assert Settings(DATABASE_URL="postgresql://u:p@aws-1-ap-south-1.pooler.supabase.com:5432/postgres").normalized_database_url == "postgresql+psycopg2://u:p@aws-1-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
    assert Settings(DATABASE_URL="postgresql://u:p@db.x.supabase.co:5432/postgres?sslmode=verify-full").normalized_database_url.endswith("sslmode=verify-full")
    # Unencoded '@' inside password must be safely percent-encoded
    assert Settings(DATABASE_URL="postgresql://postgres.ref:my@pass#1@aws-1-ap-south-1.pooler.supabase.com:5432/postgres").normalized_database_url == "postgresql+psycopg2://postgres.ref:my%40pass%231@aws-1-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
    assert infer_country("Duitsland", False)[0] == "Germany"
    assert infer_country("Deutschland", False)[0] == "Germany"
    assert infer_country("Remote", True)[0] == "Global"
    assert infer_country("Bengaluru, India", False)[0] == "India"
    assert infer_country("Kuala Lumpur", False)[0] == "Malaysia"
    assert infer_country("Dubai", False)[0] == "United Arab Emirates"
    assert infer_country("Foster City, CA", False)[0] == "United States"
    assert infer_country("Washington, D.C.", False)[0] == "United States"
    assert infer_country("Honolulu, HI", False)[0] == "United States"
    assert infer_country("Toronto, Canada", False)[0] == "Canada"
    assert infer_country("Coimbatore, Tamil Nadu", False)[0] == "India"
    assert infer_country("Madurai", False)[0] == "India"
    assert infer_country("Bremen", False)[0] == "Germany"
    assert infer_country("Trier", False)[0] == "Germany"
    assert normalize_country_query("IN") == "India"
    assert normalize_country_query("UK") == "United Kingdom"
    assert normalize_country_query("UAE") == "United Arab Emirates"
    assert normalize_country_query("de") == "Germany"

    # Anti-scam disclaimer must NOT trigger false-positive SUSPICIOUS flag
    safe_job = evaluate_verification(
        "VP Strategic Account Management",
        "We value your privacy and will never ask for bank account details or social security number during hiring.",
        "A Place For Mom",
        "Jobicy",
        "https://jobicy.com/jobs/123",
        datetime.now(timezone.utc),
    )
    assert safe_job["verification_status"] == "PARTIALLY_VERIFIED"
    assert detect_listing_language("Wir suchen für unser Team in Berlin einen Entwickler und Berater.") == "de"


def test_api_resume_independent_discovery_and_auth():
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # Job discovery works WITHOUT auth or resume
        jobs_res = client.get("/api/v1/jobs")
        assert jobs_res.status_code == 200
        assert "items" in jobs_res.json()

        dash_res = client.get("/api/v1/dashboard/analytics")
        assert dash_res.status_code == 200
        assert "totals" in dash_res.json()

        parsed = parse_nl_search_query("Python fresher jobs in Chennai posted within 7 days with salary")
        assert parsed["country"] == "India"
        assert parsed["city"] == "Chennai"
        assert parsed["fresher_only"] is True
        assert parsed["max_age_days"] == 7
        assert parsed["salary_disclosed"] is True

        src_res = client.get("/api/v1/sources")
        assert src_res.status_code == 200
        assert len(src_res.json()["connectors"]) == 16

        sk_res = client.get("/api/v1/skills/demand")
        assert sk_res.status_code == 200
        assert "skills" in sk_res.json()

        ra_res = client.post("/api/v1/resumes/analyze-text", json={"text": "B.Tech IT 2025. Skills: Python, SQL, FastAPI, React, Docker. Projects: Job Intelligence Platform with 1000 users."})
        assert ra_res.status_code == 200
        assert ra_res.json()["completeness_score"] >= 70
        assert ra_res.json()["graduation_year_detected"] == "2025"

        nl_res = client.get("/api/v1/search/parse?query=remote+react+jobs+in+Canada")
        assert nl_res.status_code == 200
        assert nl_res.json()["filters"]["country"] == "Canada"

        adm_res = client.get("/api/v1/admin/overview")
        assert adm_res.status_code == 200
        assert adm_res.json()["connectors_total"] == 16

        cov_res = client.get("/api/v1/sources/coverage")
        assert cov_res.status_code == 200
        assert len(cov_res.json()["sources"]) == 16

        hyb_res = client.get("/api/v1/search/hybrid?q=python+fresher+intern")
        assert hyb_res.status_code == 200
        assert hyb_res.json()["retrieval_mode"] == "hybrid_keyword_skill_freshness_rag"
        assert hyb_res.json()["llm_generation"] is False

        rm_res = client.get("/api/v1/roadmap/fresher")
        assert rm_res.status_code == 200
        assert len(rm_res.json()["phases"]) == 4

        exp_res = client.post("/api/v1/jobs/expire-stale")
        assert exp_res.status_code == 200
        assert "expired_count" in exp_res.json()


def test_pre_insertion_gate_rejects_experienced_and_unclear():
    from app.connectors.job_sources import upsert_raw_listing
    from app.database.session import SessionLocal, init_db
    init_db()
    with SessionLocal() as db:
        out_exp = upsert_raw_listing(db, {
            "source_name": "Greenhouse", "external_job_id": "t_exp_1",
            "title": "Senior Python Engineer", "company": "TestCorp",
            "location": "Remote", "description": "Requires 5+ years of Python experience.",
            "url": "https://example.com/1", "employment_type": "FULL_TIME",
        })
        out_unc = upsert_raw_listing(db, {
            "source_name": "Greenhouse", "external_job_id": "t_unc_1",
            "title": "Software Engineer", "company": "TestCorp",
            "location": "Berlin", "description": "Build web services.",
            "url": "https://example.com/2", "employment_type": "FULL_TIME",
        })
        out_ok = upsert_raw_listing(db, {
            "source_name": "Greenhouse", "external_job_id": "t_int_1",
            "title": "AI / ML Intern", "company": "TestCorp",
            "location": "Chennai, India", "description": "Student internship working with Python.",
            "url": "https://example.com/3", "employment_type": "INTERNSHIP",
        })
        db.rollback()
        assert out_exp == "rejected_experienced"
        assert out_unc == "rejected_unclear"
        assert out_ok == "created"
