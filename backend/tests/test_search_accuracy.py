from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import app
from app.models.entities import Company, Job


def _seed_search_jobs():
    with SessionLocal() as db:
        comp = db.query(Company).filter_by(normalized_name="searchaccuracyco").first()
        if not comp:
            comp = Company(name="SearchAccuracyCo", normalized_name="searchaccuracyco")
            db.add(comp)
            db.flush()
        rows = [
            ("Python Backend Developer Intern", "Software Engineering", ["Python", "FastAPI", "SQL"], "Build Python APIs and microservices for fresh graduates."),
            ("Domestic Data Entry Operator", "Operations & Admin", ["Excel", "Typing"], "General data entry role. Occasional python script used by manager."),
            ("Generative AI & LLM Intern", "Data & AI", ["LLM", "Generative AI", "Python", "NLP"], "Build LLM and RAG applications using modern AI frameworks."),
            ("Data Analyst Trainee", "Data & AI", ["SQL", "Excel", "Data Analysis"], "Analyze business metrics using SQL queries and dashboards."),
            ("Java Software Engineer Fresher", "Software Engineering", ["Java", "Spring", "SQL"], "Entry-level Java backend development for new graduates."),
        ]
        for title, cat, skills, desc in rows:
            if not db.query(Job).filter_by(company_id=comp.id, normalized_title=title).first():
                db.add(Job(
                    company_id=comp.id,
                    normalized_title=title,
                    title_key=title.lower(),
                    country="India",
                    normalized_location="Chennai, Tamil Nadu, India",
                    job_category=cat,
                    employment_type="INTERNSHIP" if "intern" in title.lower() else "FULL_TIME",
                    work_arrangement="ONSITE",
                    experience_level="INTERNSHIP" if "intern" in title.lower() else "FRESHER_ELIGIBLE",
                    description=desc,
                    required_skills=skills,
                    posting_date=datetime.now(timezone.utc),
                    availability_status="ACTIVE",
                    primary_application_url=f"https://example.com/{title.lower().replace(' ', '-')}",
                    primary_source_name="SearchTest",
                    verification_status="VERIFIED",
                ))
        db.commit()


def test_python_search_ranks_title_match_above_incidental_data_entry():
    _seed_search_jobs()
    with TestClient(app) as client:
        r = client.get("/api/v1/jobs?q=Python&max_age_days=365&page_size=20")
        assert r.status_code == 200
        titles = [j["title"] for j in r.json()["items"]]
        assert "Python Backend Developer Intern" in titles
        # Python Backend Developer Intern must rank strictly above Data Entry Operator
        if "Domestic Data Entry Operator" in titles:
            assert titles.index("Python Backend Developer Intern") < titles.index("Domestic Data Entry Operator")


def test_generative_ai_and_sql_search_relevance():
    _seed_search_jobs()
    with TestClient(app) as client:
        r_ai = client.get("/api/v1/jobs?q=Generative+AI&max_age_days=365&page_size=20")
        assert r_ai.status_code == 200
        ai_titles = [j["title"] for j in r_ai.json()["items"]]
        assert ai_titles[0] == "Generative AI & LLM Intern"

        r_sql = client.get("/api/v1/jobs?q=SQL&max_age_days=365&page_size=20")
        assert r_sql.status_code == 200
        sql_titles = [j["title"] for j in r_sql.json()["items"]]
        assert "Data Analyst Trainee" in sql_titles
        assert "Python Backend Developer Intern" in sql_titles


def test_java_and_data_analyst_exact_search():
    _seed_search_jobs()
    with TestClient(app) as client:
        r_java = client.get("/api/v1/jobs?q=Java&max_age_days=365&page_size=10")
        assert r_java.status_code == 200
        assert r_java.json()["items"][0]["title"] == "Java Software Engineer Fresher"

        r_da = client.get("/api/v1/jobs?q=Data+Analyst&max_age_days=365&page_size=10")
        assert r_da.status_code == 200
        assert r_da.json()["items"][0]["title"] == "Data Analyst Trainee"
