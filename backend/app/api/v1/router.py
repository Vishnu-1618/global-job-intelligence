from __future__ import annotations

import asyncio
import hmac
from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import String, cast, func, or_
from sqlalchemy.orm import Session, joinedload

from app.connectors.job_sources import ensure_connectors_seeded, sync_all_sources
from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.entities import (
    AIAnalysis,
    Application,
    CollectionRun,
    Company,
    ConnectorRegistry,
    FollowedCompany,
    Job,
    JobSourceRecord,
    JobVerification,
    Notification,
    Resume,
    SalaryRecord,
    SavedJob,
    SavedSearch,
    User,
    UserPreference,
)
from app.services.intelligence import (
    EXPERIENCE_LABELS,
    FRESHER_ACCEPTED_CATEGORIES,
    FRESHER_LEVELS,
    classify_category,
    classify_experience,
    detect_listing_language,
    evaluate_fresher_eligibility,
    evaluate_verification,
    fresher_eligibility_info,
    infer_country,
    normalize_country_query,
    parse_nl_search_query,
)
from app.services.llm_adapter import generate_assistant_reply, get_ai_provider_status
from app.services.embeddings import compute_hybrid_match, generate_embedding
from app.services.rag import run_rag_query
from app.services.resume_parser import analyze_resume_text, extract_text_from_bytes, score_job_compatibility

router = APIRouter()
bearer = HTTPBearer(auto_error=False)

ALLOWED_APP_STATUSES = {
    "SAVED", "INTERESTED", "PLANNED", "APPLIED", "ASSESSMENT",
    "INTERVIEW", "SELECTED", "REJECTED", "WITHDRAWN", "NO_RESPONSE",
}


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def get_current_user_optional(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not creds:
        return None
    payload = decode_access_token(creds.credentials)
    if not payload or not payload.get("sub"):
        return None
    return db.query(User).filter_by(id=payload["sub"]).first()


def get_current_user(user: Optional[User] = Depends(get_current_user_optional)) -> User:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return user


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class PreferenceIn(BaseModel):
    preferred_countries: list[str] = []
    preferred_locations: list[str] = []
    preferred_job_categories: list[str] = []
    preferred_roles: list[str] = []
    preferred_skills: list[str] = []
    salary_minimum: Optional[float] = None
    salary_maximum: Optional[float] = None
    preferred_currency: str = "USD"
    employment_types: list[str] = []
    work_arrangements: list[str] = []
    experience_level: Optional[str] = None
    default_job_age_days: int = Field(default=15, ge=1, le=90)


class ApplicationUpsertIn(BaseModel):
    job_id: str
    status: str = "APPLIED"
    notes: Optional[str] = None
    interview_date: Optional[datetime] = None
    interview_notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None


class SavedSearchIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    conditions: dict = {}
    notification_enabled: bool = True


class AssistantChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    country: Optional[str] = None
    work_arrangement: Optional[str] = None


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------
def _location_tier(country: str, location: str, work_arrangement: str) -> tuple[int, str]:
    loc_low = f"{country or ''} {location or ''}".lower()
    if any(k in loc_low for k in ("tamil nadu", "chennai", "coimbatore", "madurai", "trichy", "tiruchirappalli", "salem", "erode", "vellore", "tirunelveli")):
        return (3, "TAMIL_NADU")
    if (country or "").lower() == "india" or any(k in loc_low for k in ("india", "bengaluru", "bangalore", "hyderabad", "mumbai", "pune", "delhi", "noida", "gurgaon", "gurugram", "kochi", "kolkata", "ahmedabad", "karnataka", "maharashtra", "telangana", "kerala")):
        return (2, "INDIA")
    if (country or "").lower() == "global" or work_arrangement == "REMOTE":
        return (1, "GLOBAL_REMOTE")
    return (0, "INTERNATIONAL")


def _serialize_job(job: Job, include_details: bool = False, resume_skills: Optional[list[str]] = None) -> dict:
    sal = job.salary_records[0] if job.salary_records else None
    salary_display = None
    salary_obj = None
    if sal:
        salary_display = sal.raw_text or (
            f"{sal.currency} {int(sal.salary_min):,}–{int(sal.salary_max):,} ({sal.salary_period})"
            if sal.salary_min and sal.salary_max
            else f"{sal.currency} {int(sal.salary_min or sal.salary_max or 0):,} ({sal.salary_period})"
        )
        salary_obj = {
            "salary_min": sal.salary_min,
            "salary_max": sal.salary_max,
            "currency": sal.currency,
            "salary_period": sal.salary_period,
            "salary_type": sal.salary_type,
            "salary_source": sal.salary_source,
            "normalized_annual_usd_min": sal.normalized_annual_usd_min,
            "normalized_annual_usd_max": sal.normalized_annual_usd_max,
            "confidence_level": sal.confidence_level,
            "evidence_note": sal.evidence_note,
            "display": salary_display,
        }

    sources = sorted({sr.source_name for sr in job.source_records}) if job.source_records else [job.primary_source_name]
    compat = score_job_compatibility(resume_skills or [], job.required_skills or [], job.normalized_title) if resume_skills else None
    is_fresher, fresher_reason = fresher_eligibility_info(job.experience_level, job.normalized_title)

    data = {
        "id": job.id,
        "title": job.normalized_title,
        "company_id": job.company_id,
        "company": job.company.name if job.company else "Unknown",
        "company_logo": job.company.logo_url if job.company else None,
        "country": job.country,
        "city": job.city,
        "location": job.normalized_location,
        "category": job.job_category,
        "employment_type": job.employment_type,
        "work_arrangement": job.work_arrangement,
        "experience_level": job.experience_level,
        "experience_label": EXPERIENCE_LABELS.get(job.experience_level, job.experience_level),
        "fresher_eligible": is_fresher,
        "fresher_reason": fresher_reason,
        "skills": job.required_skills or [],
        "language_requirements": job.language_requirements or [],
        "listing_language": detect_listing_language(f"{job.normalized_title} {job.description}"),
        "location_tier": _location_tier(job.country, job.normalized_location, job.work_arrangement)[1],
        "visa_sponsorship_status": job.visa_sponsorship_status,
        "visa_evidence": job.visa_evidence,
        "relocation_status": job.relocation_status,
        "relocation_evidence": job.relocation_evidence,
        "international_eligibility": job.international_eligibility,
        "posting_date": job.posting_date.isoformat() if job.posting_date else None,
        "first_discovered_at": job.created_at.isoformat() if job.created_at else None,
        "last_updated_at": job.updated_at.isoformat() if job.updated_at else None,
        "availability_status": job.availability_status,
        "verification_status": job.verification_status,
        "primary_application_url": job.primary_application_url,
        "primary_source_name": job.primary_source_name,
        "sources": sources,
        "source_count": len(job.source_records) or 1,
        "salary_display": salary_display,
        "salary": salary_obj,
        "compatibility": compat,
        "summary": (job.description or "")[:240],
    }

    if include_details:
        verif = job.verifications[-1] if job.verifications else None
        data["description"] = job.description
        data["source_records"] = [
            {
                "id": sr.id,
                "source_name": sr.source_name,
                "external_job_id": sr.external_job_id,
                "original_title": sr.original_title,
                "original_salary": sr.original_salary,
                "original_location": sr.original_location,
                "original_posting_date": sr.original_posting_date.isoformat() if sr.original_posting_date else None,
                "original_url": sr.original_url,
                "source_application_url": sr.source_application_url,
                "source_status": sr.source_status,
                "duplicate_match_score": sr.duplicate_match_score,
                "first_discovered_at": sr.first_discovered_at.isoformat() if sr.first_discovered_at else None,
                "last_checked_at": sr.last_checked_at.isoformat() if sr.last_checked_at else None,
            }
            for sr in job.source_records
        ]
        data["verification"] = {
            "status": verif.verification_status if verif else job.verification_status,
            "evidence": verif.verification_evidence if verif else [],
            "risk_indicators": verif.risk_indicators if verif else [],
            "confidence_level": verif.confidence_level if verif else "LOW",
            "explanation": verif.explanation if verif else "Not yet verified.",
            "verified_at": verif.verified_at.isoformat() if verif and verif.verified_at else None,
        }
    return data


def _get_active_resume_skills(db: Session, user: Optional[User]) -> list[str]:
    if not user:
        return []
    r = db.query(Resume).filter_by(user_id=user.id, is_active=True).order_by(Resume.uploaded_at.desc()).first()
    return (r.explicit_skills or []) if r else []


# ---------------------------------------------------------------------------
# Health & Sources
# ---------------------------------------------------------------------------
@router.get("/health")
def health(db: Session = Depends(get_db)):
    job_count = db.query(func.count(Job.id)).scalar() or 0
    db_url = get_settings().normalized_database_url
    db_engine = "postgresql" if db_url.startswith("postgresql") else "sqlite"
    return {"status": "ok", "jobs_indexed": job_count, "llm_provider": get_settings().LLM_PROVIDER, "database_engine": db_engine}


@router.get("/sources/coverage")
def sources_coverage(db: Session = Depends(get_db)):
    """Lightweight Source Coverage & Fresher-Rejection Audit Dashboard."""
    ensure_connectors_seeded(db)
    conns = db.query(ConnectorRegistry).order_by(ConnectorRegistry.name).all()
    active_by_src = dict(
        db.query(Job.primary_source_name, func.count(Job.id))
        .filter(Job.availability_status == "ACTIVE")
        .group_by(Job.primary_source_name)
        .all()
    )
    expired_by_src = dict(
        db.query(Job.primary_source_name, func.count(Job.id))
        .filter(Job.availability_status == "EXPIRED")
        .group_by(Job.primary_source_name)
        .all()
    )
    out = []
    for c in conns:
        last_run = db.query(CollectionRun).filter_by(connector_name=c.name).order_by(CollectionRun.started_at.desc()).first()
        out.append({
            "name": c.name,
            "provider_name": c.provider_name,
            "status": c.status,
            "enabled": c.enabled,
            "active_fresher_jobs": active_by_src.get(c.name, 0),
            "expired_fresher_jobs": expired_by_src.get(c.name, 0),
            "last_run_fetched": last_run.fetched_count if last_run else 0,
            "last_run_created": last_run.created_count if last_run else 0,
            "last_run_consolidated": last_run.consolidated_count if last_run else 0,
            "last_run_summary": last_run.error_message if last_run else None,
            "last_successful_collection": c.last_successful_collection.isoformat() if c.last_successful_collection else None,
        })
    return {"sources": out}


@router.get("/search/hybrid")
def hybrid_fresher_search(
    q: str = Query(min_length=1, max_length=300),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Lightweight no-paid-key hybrid RAG retrieval (keyword + skill + fresher + India/TN + recency)."""
    parsed = parse_nl_search_query(q)
    rows = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
        .all()
    )
    tokens = [t.lower() for t in (parsed.get("q") or q).split() if len(t) > 1]
    scored = []
    for j in rows:
        title_low = (j.normalized_title or "").lower()
        desc_low = (j.description or "").lower()
        skills_low = [s.lower() for s in (j.required_skills or [])]
        score = 0.0
        reasons = []
        for t in tokens:
            if t in title_low:
                score += 4.0
                reasons.append(f"title matches '{t}'")
            if any(t in s for s in skills_low):
                score += 3.0
                reasons.append(f"skill matches '{t}'")
            elif t in desc_low:
                score += 1.0
        tier_score, tier_label = _location_tier(j.country, j.normalized_location, j.work_arrangement)
        score += tier_score * 1.2
        if parsed.get("country") and j.country.lower() == parsed["country"].lower():
            score += 3.0
            reasons.append(f"country match ({j.country})")
        if j.verification_status == "VERIFIED":
            score += 1.5
            reasons.append("verified official board")
        if tokens and score <= tier_score * 1.2 + 1.5:
            continue
        item = _serialize_job(j)
        item["rag_score"] = round(score, 2)
        item["rag_reasons"] = reasons[:4]
        scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return {
        "query": q,
        "parsed_filters": parsed,
        "retrieval_mode": "hybrid_keyword_skill_freshness_rag",
        "llm_generation": False,
        "total": len(scored),
        "items": [it for _, it in scored[:limit]],
    }


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    ensure_connectors_seeded(db)
    conns = db.query(ConnectorRegistry).order_by(ConnectorRegistry.name).all()
    runs = db.query(CollectionRun).order_by(CollectionRun.started_at.desc()).limit(12).all()
    return {
        "connectors": [
            {
                "name": c.name,
                "provider_name": c.provider_name,
                "base_url": c.base_url,
                "access_method": c.access_method,
                "supported_scope": c.supported_scope,
                "status": c.status,
                "enabled": c.enabled,
                "last_successful_collection": c.last_successful_collection.isoformat() if c.last_successful_collection else None,
                "last_failure": c.last_failure,
                "total_fetched": c.total_fetched,
            }
            for c in conns
        ],
        "recent_runs": [
            {
                "connector_name": r.connector_name,
                "status": r.status,
                "fetched_count": r.fetched_count,
                "created_count": r.created_count,
                "consolidated_count": r.consolidated_count,
                "error_message": r.error_message,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in runs
        ],
    }


def _run_sync_thread(limit_per_source: int, only_source: Optional[str]) -> list[dict]:
    from app.database.session import SessionLocal
    with SessionLocal() as db:
        return asyncio.run(sync_all_sources(db, limit_per_source=limit_per_source, only_source=only_source))


@router.post("/sources/sync")
async def trigger_sync(
    limit_per_source: int = Query(default=30, ge=5, le=250),
    source: Optional[str] = Query(default=None),
):
    results = await asyncio.to_thread(_run_sync_thread, limit_per_source, source)
    return {"synced_at": datetime.now(timezone.utc).isoformat(), "results": results}


class IngestJobItem(BaseModel):
    external_job_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=2, max_length=300)
    company: str = Field(min_length=1, max_length=200)
    location: str = Field(default="India", max_length=255)
    remote: bool = False
    employment_type: str = Field(default="APPRENTICESHIP", max_length=40)
    raw_category: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=12000)
    raw_salary: Optional[str] = Field(default=None, max_length=120)
    salary_min: Optional[float] = Field(default=None, ge=0)
    salary_max: Optional[float] = Field(default=None, ge=0)
    salary_currency: Optional[str] = Field(default=None, max_length=10)
    url: str = Field(min_length=8, max_length=1000)
    posted_at: Optional[str] = Field(default=None, max_length=64)
    explicit_visa: Optional[bool] = None


class IngestBatchIn(BaseModel):
    source_name: str = Field(min_length=2, max_length=80)
    items: list[IngestJobItem] = Field(min_length=1, max_length=100)


@router.post("/sources/ingest-batch")
def ingest_batch(
    body: IngestBatchIn,
    x_ingest_secret: Optional[str] = Header(default=None, alias="X-Ingest-Secret"),
    db: Session = Depends(get_db),
):
    """Hardened batch ingestion endpoint for scheduled India-IP workers.
    Requires `X-Ingest-Secret` matching `INGEST_SECRET` (fails closed in production if unset).
    Every item is validated and routed through the strict fresher-only pre-insertion gate.
    """
    settings = get_settings()
    expected = (settings.INGEST_SECRET or "").strip()
    if expected:
        if not x_ingest_secret or not hmac.compare_digest(x_ingest_secret.strip(), expected):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-Ingest-Secret header")
    elif (settings.APP_ENV or "").lower() == "production":
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="INGEST_SECRET is not configured on this production server")

    from app.connectors.job_sources import _parse_dt, upsert_raw_listing
    ensure_connectors_seeded(db)
    conn = db.query(ConnectorRegistry).filter_by(name=body.source_name).first()
    run = CollectionRun(connector_name=body.source_name, status="RUNNING")
    db.add(run)
    db.commit()

    created = consolidated = rejected_exp = rejected_unclear = updated = skipped_invalid = 0
    for validated in body.items:
        url = validated.url.strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            skipped_invalid += 1
            continue
        item = validated.model_dump()
        item["source_name"] = body.source_name
        item["url"] = url
        if isinstance(item.get("posted_at"), str):
            item["posted_at"] = _parse_dt(item["posted_at"])
        outcome = upsert_raw_listing(db, item)
        if outcome == "created":
            created += 1
        elif outcome == "consolidated":
            consolidated += 1
        elif outcome == "updated":
            updated += 1
        elif outcome == "rejected_experienced":
            rejected_exp += 1
        elif outcome == "rejected_unclear":
            rejected_unclear += 1

    now = datetime.now(timezone.utc)
    run.status = "COMPLETED"
    run.fetched_count = len(body.items)
    run.created_count = created
    run.consolidated_count = consolidated
    parts = []
    if updated:
        parts.append(f"updated={updated}")
    if rejected_exp or rejected_unclear:
        parts.append(f"rejected_exp={rejected_exp}, unclear={rejected_unclear}")
    if skipped_invalid:
        parts.append(f"invalid_url={skipped_invalid}")
    run.error_message = "; ".join(parts) if parts else None
    run.completed_at = now
    if conn:
        conn.status = "ACTIVE"
        conn.last_successful_collection = now
        conn.last_failure = None
        conn.total_fetched = (conn.total_fetched or 0) + len(body.items)
    db.commit()
    return {
        "source": body.source_name,
        "status": "COMPLETED",
        "fetched": len(body.items),
        "created": created,
        "consolidated": consolidated,
        "updated": updated,
        "rejected_experienced": rejected_exp,
        "rejected_unclear": rejected_unclear,
        "skipped_invalid": skipped_invalid,
    }


# ---------------------------------------------------------------------------
# Auth & User Preferences
# ---------------------------------------------------------------------------
@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(name=body.name.strip(), email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    db.commit()
    token = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    user = db.query(User).filter_by(email=email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}


@router.get("/users/me")
def get_me(user: User = Depends(get_current_user)):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "created_at": user.created_at.isoformat()}


@router.get("/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter_by(user_id=user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
        db.commit()
    return {
        "preferred_countries": pref.preferred_countries,
        "preferred_locations": pref.preferred_locations,
        "preferred_job_categories": pref.preferred_job_categories,
        "preferred_roles": pref.preferred_roles,
        "preferred_skills": pref.preferred_skills,
        "salary_minimum": pref.salary_minimum,
        "salary_maximum": pref.salary_maximum,
        "preferred_currency": pref.preferred_currency,
        "employment_types": pref.employment_types,
        "work_arrangements": pref.work_arrangements,
        "experience_level": pref.experience_level,
        "default_job_age_days": pref.default_job_age_days,
    }


@router.put("/preferences")
def update_preferences(body: PreferenceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter_by(user_id=user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
    for k, v in body.model_dump().items():
        setattr(pref, k, v)
    db.commit()
    return {"status": "updated"}


# ---------------------------------------------------------------------------
# Jobs & Search (Resume-Independent!)
# ---------------------------------------------------------------------------
@router.get("/jobs")
def list_jobs(
    q: Optional[str] = None,
    country: Optional[str] = None,
    city: Optional[str] = None,
    category: Optional[str] = None,
    work_arrangement: Optional[str] = None,
    employment_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    source: Optional[str] = None,
    verification_status: Optional[str] = None,
    visa_only: bool = False,
    relocation_only: bool = False,
    fresher_only: bool = False,
    salary_disclosed: bool = False,
    posting_date_unavailable: bool = False,
    max_age_days: int = Query(default=15, ge=1, le=365),
    min_salary_usd: Optional[float] = None,
    sort: str = Query(default="fresher_first"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    query = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
    )

    if q:
        like = f"%{q.strip()}%"
        query = query.join(Company, Job.company_id == Company.id).filter(
            or_(
                Job.normalized_title.ilike(like),
                Job.description.ilike(like),
                Company.name.ilike(like),
                cast(Job.required_skills, String).ilike(like),
            )
        )
    if country:
        norm_country = normalize_country_query(country)
        if norm_country.lower() in {"global", "remote"}:
            query = query.filter(or_(Job.country.ilike("Global"), Job.work_arrangement == "REMOTE"))
        elif norm_country == "India":
            query = query.filter(or_(
                Job.country.ilike("India"),
                Job.normalized_location.ilike("%India%"),
                Job.normalized_location.ilike("%Bengaluru%"),
                Job.normalized_location.ilike("%Bangalore%"),
                Job.normalized_location.ilike("%Chennai%"),
                Job.normalized_location.ilike("%Hyderabad%"),
                Job.normalized_location.ilike("%Mumbai%"),
                Job.normalized_location.ilike("%Pune%"),
                Job.normalized_location.ilike("%Delhi%"),
                Job.normalized_location.ilike("%Coimbatore%"),
                Job.normalized_location.ilike("%Madurai%"),
            ))
        else:
            query = query.filter(or_(Job.country.ilike(norm_country), Job.normalized_location.ilike(f"%{norm_country}%")))
    if city:
        if city.strip().lower() == "tamil nadu":
            query = query.filter(or_(
                Job.normalized_location.ilike("%Chennai%"),
                Job.normalized_location.ilike("%Coimbatore%"),
                Job.normalized_location.ilike("%Madurai%"),
                Job.normalized_location.ilike("%Tamil Nadu%"),
                Job.normalized_location.ilike("%Trichy%"),
                Job.normalized_location.ilike("%Salem%"),
            ))
        else:
            query = query.filter(Job.normalized_location.ilike(f"%{city.strip()}%"))
    if category:
        query = query.filter(Job.job_category.ilike(f"%{category.strip()}%"))
    if work_arrangement:
        query = query.filter(Job.work_arrangement == work_arrangement.upper())
    if employment_type:
        query = query.filter(Job.employment_type.ilike(f"%{employment_type.strip()}%"))
    # STRICT FRESHER-ONLY DEFAULT: exclude experienced & unclear jobs from all normal user feeds
    if experience_level:
        query = query.filter(Job.experience_level.ilike(f"%{experience_level.strip()}%"))
    else:
        query = query.filter(Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
    if fresher_only:
        query = query.filter(Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
    if salary_disclosed:
        query = query.join(SalaryRecord, SalaryRecord.job_id == Job.id)
    if source:
        query = query.filter(Job.primary_source_name.ilike(f"%{source.strip()}%"))
    if verification_status:
        query = query.filter(Job.verification_status == verification_status.upper())
    if visa_only:
        query = query.filter(Job.visa_sponsorship_status == "EXPLICITLY_MENTIONED")
    if relocation_only:
        query = query.filter(Job.relocation_status == "EXPLICITLY_MENTIONED")
    if posting_date_unavailable:
        query = query.filter(Job.posting_date.is_(None))
    elif max_age_days < 365:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        # Strict freshness filter: never silently include unknown posting dates in recent counts
        query = query.filter(Job.posting_date >= cutoff)
    if min_salary_usd is not None:
        query = query.join(SalaryRecord, SalaryRecord.job_id == Job.id).filter(
            or_(SalaryRecord.normalized_annual_usd_max >= min_salary_usd, SalaryRecord.normalized_annual_usd_min >= min_salary_usd)
        )

    total = query.count()
    resume_skills = _get_active_resume_skills(db, user)
    if q and q.strip():
        q_low = q.strip().lower()
        q_tokens = [t for t in q_low.split() if len(t) > 1]
        SYNONYMS = {
            "python": ["fastapi", "django", "flask"],
            "generative": ["genai", "llm", "rag", "openai"],
            "genai": ["generative ai", "llm", "rag"],
            "llm": ["generative ai", "genai", "nlp", "rag"],
            "sql": ["postgresql", "mysql", "database"],
            "ml": ["machine learning", "ai"],
            "ai": ["machine learning", "llm", "generative ai", "nlp"],
        }
        import re as _re

        def _rel_score(job: Job) -> tuple[float, int]:
            title_l = (job.normalized_title or "").lower()
            comp_l = (job.company.name if job.company else "").lower()
            skills_l = " ".join(s.lower() for s in (job.required_skills or []))
            desc_l = (job.description or "").lower()
            sc = 0.0
            if q_low in title_l:
                sc += 100.0
            for tok in q_tokens:
                pat = rf"\b{_re.escape(tok)}\b"
                if _re.search(pat, title_l):
                    sc += 45.0
                if _re.search(pat, skills_l):
                    sc += 30.0
                if _re.search(pat, comp_l):
                    sc += 25.0
                if _re.search(pat, desc_l):
                    sc += 4.0
                for syn in SYNONYMS.get(tok, []):
                    if syn in title_l:
                        sc += 25.0
                    elif syn in skills_l:
                        sc += 15.0
            return (sc, _location_tier(job.country, job.normalized_location, job.work_arrangement)[0])

        all_rows = query.order_by(Job.posting_date.desc().nullslast(), Job.created_at.desc()).all()
        all_rows.sort(key=_rel_score, reverse=True)
        start = (page - 1) * page_size
        rows = all_rows[start:start + page_size]
        items = [_serialize_job(j, resume_skills=resume_skills) for j in rows]
    elif sort in {"fresher_first", "india_first"}:
        all_rows = query.order_by(Job.posting_date.desc().nullslast(), Job.created_at.desc()).all()
        if sort == "fresher_first":
            all_rows.sort(
                key=lambda j: (
                    1 if fresher_eligibility_info(j.experience_level, j.normalized_title)[0] else 0,
                    _location_tier(j.country, j.normalized_location, j.work_arrangement)[0],
                ),
                reverse=True,
            )
        else:
            all_rows.sort(
                key=lambda j: _location_tier(j.country, j.normalized_location, j.work_arrangement)[0],
                reverse=True,
            )
        start = (page - 1) * page_size
        rows = all_rows[start:start + page_size]
        items = [_serialize_job(j, resume_skills=resume_skills) for j in rows]
    else:
        if sort == "recent":
            query = query.order_by(Job.posting_date.desc().nullslast(), Job.created_at.desc())
        else:
            query = query.order_by(Job.created_at.desc())
        rows = query.offset((page - 1) * page_size).limit(page_size).all()
        items = [_serialize_job(j, resume_skills=resume_skills) for j in rows]
        if sort == "match" and resume_skills:
            items.sort(key=lambda x: (x["compatibility"]["score"] if x.get("compatibility") else -1), reverse=True)

    return {"items": items, "total": total, "page": page, "page_size": page_size, "resume_personalized": bool(resume_skills)}


@router.get("/search/parse")
def parse_search(query: str = Query(min_length=2)):
    return {"query": query, "filters": parse_nl_search_query(query)}


@router.get("/jobs/{job_id}")
def get_job_detail(
    job_id: str,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    job = (
        db.query(Job)
        .options(
            joinedload(Job.company),
            joinedload(Job.source_records),
            joinedload(Job.verifications),
            joinedload(Job.salary_records),
        )
        .filter_by(id=job_id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    resume_skills = _get_active_resume_skills(db, user)
    return _serialize_job(job, include_details=True, resume_skills=resume_skills)


# ---------------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------------
@router.get("/companies")
def list_companies(q: Optional[str] = None, page: int = 1, page_size: int = 24, db: Session = Depends(get_db)):
    query = db.query(Company)
    if q:
        query = query.filter(Company.name.ilike(f"%{q.strip()}%"))
    total = query.count()
    companies = query.order_by(Company.name).offset((page - 1) * page_size).limit(page_size).all()
    cids = [c.id for c in companies]
    counts: dict[str, int] = {}
    if cids:
        for cid, cnt in (
            db.query(Job.company_id, func.count(Job.id))
            .filter(Job.company_id.in_(cids), Job.availability_status == "ACTIVE")
            .group_by(Job.company_id)
            .all()
        ):
            counts[cid] = cnt
    items = [
        {
            "id": c.id,
            "name": c.name,
            "industry": c.industry,
            "official_website": c.official_website,
            "career_page_url": c.career_page_url,
            "logo_url": c.logo_url,
            "active_jobs_count": counts.get(c.id, 0),
            "source_attribution": c.source_attribution,
        }
        for c in companies
    ]
    return {"items": items, "total": total, "page": page}


@router.get("/companies/{company_id}")
def get_company_detail(company_id: str, db: Session = Depends(get_db)):
    c = db.query(Company).filter_by(id=company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter_by(company_id=c.id)
        .order_by(Job.posting_date.desc().nullslast())
        .all()
    )
    return {
        "id": c.id,
        "name": c.name,
        "industry": c.industry,
        "official_website": c.official_website,
        "career_page_url": c.career_page_url,
        "headquarters": c.headquarters,
        "company_size": c.company_size,
        "description": c.description,
        "logo_url": c.logo_url,
        "source_attribution": c.source_attribution,
        "reviews_notice": "No verified third-party employee review connector is currently configured; reviews are not fabricated.",
        "jobs": [_serialize_job(j) for j in jobs],
    }


@router.post("/companies/{company_id}/follow")
def toggle_follow_company(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Company).filter_by(id=company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    existing = db.query(FollowedCompany).filter_by(user_id=user.id, company_id=company_id).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"following": False}
    db.add(FollowedCompany(user_id=user.id, company_id=company_id))
    db.commit()
    return {"following": True}


# ---------------------------------------------------------------------------
# Saved Jobs & Applications
# ---------------------------------------------------------------------------
@router.get("/saved-jobs")
def get_saved_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(SavedJob).filter_by(user_id=user.id).order_by(SavedJob.created_at.desc()).all()
    job_ids = [r.job_id for r in rows]
    if not job_ids:
        return {"items": []}
    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.id.in_(job_ids))
        .all()
    )
    return {"items": [_serialize_job(j) for j in jobs]}


@router.post("/saved-jobs/{job_id}")
def toggle_saved_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.query(Job).filter_by(id=job_id).first():
        raise HTTPException(status_code=404, detail="Job not found")
    existing = db.query(SavedJob).filter_by(user_id=user.id, job_id=job_id).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False}
    db.add(SavedJob(user_id=user.id, job_id=job_id))
    db.commit()
    return {"saved": True}


@router.get("/applications")
def list_applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    apps = db.query(Application).filter_by(user_id=user.id).order_by(Application.updated_at.desc()).all()
    out = []
    for a in apps:
        job = db.query(Job).options(joinedload(Job.company)).filter_by(id=a.job_id).first()
        out.append({
            "id": a.id,
            "job_id": a.job_id,
            "job_title": job.normalized_title if job else "Archived Job",
            "company": job.company.name if job and job.company else "Unknown",
            "status": a.status,
            "application_date": a.application_date.isoformat() if a.application_date else None,
            "application_url": a.application_url or (job.primary_application_url if job else None),
            "interview_date": a.interview_date.isoformat() if a.interview_date else None,
            "interview_notes": a.interview_notes,
            "follow_up_date": a.follow_up_date.isoformat() if a.follow_up_date else None,
            "notes": a.notes,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None,
        })
    return {"items": out}


@router.post("/applications")
def upsert_application(body: ApplicationUpsertIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    st = body.status.upper()
    if st not in ALLOWED_APP_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(ALLOWED_APP_STATUSES)}")
    job = db.query(Job).filter_by(id=body.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    app = db.query(Application).filter_by(user_id=user.id, job_id=body.job_id).first()
    now = datetime.now(timezone.utc)
    if not app:
        app = Application(
            user_id=user.id,
            job_id=body.job_id,
            status=st,
            application_date=now if st == "APPLIED" else None,
            application_source=job.primary_source_name,
            application_url=job.primary_application_url,
            notes=body.notes,
            interview_date=body.interview_date,
            interview_notes=body.interview_notes,
            follow_up_date=body.follow_up_date,
        )
        db.add(app)
    else:
        app.status = st
        if st == "APPLIED" and not app.application_date:
            app.application_date = now
        if body.notes is not None:
            app.notes = body.notes
        if body.interview_date is not None:
            app.interview_date = body.interview_date
        if body.interview_notes is not None:
            app.interview_notes = body.interview_notes
        if body.follow_up_date is not None:
            app.follow_up_date = body.follow_up_date
    db.commit()
    return {"id": app.id, "status": app.status}


@router.delete("/applications/{app_id}")
def delete_application(app_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app = db.query(Application).filter_by(id=app_id, user_id=user.id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    db.delete(app)
    db.commit()
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Optional Resume Intelligence
# ---------------------------------------------------------------------------
@router.post("/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fname = file.filename or "resume.pdf"
    ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    if ext not in {"pdf", "docx"}:
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported.")
    content = await file.read()
    max_bytes = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail=f"File exceeds {get_settings().MAX_UPLOAD_MB} MB limit.")

    try:
        text = extract_text_from_bytes(content, ext)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse resume: {exc}")

    analysis = analyze_resume_text(text)
    safe_name = f"{user.id}_{uuid.uuid4().hex[:8]}.{ext}"
    fpath = get_settings().upload_path / safe_name
    fpath.write_bytes(content)

    # Mark previous resumes inactive (version preserved)
    db.query(Resume).filter_by(user_id=user.id).update({"is_active": False})
    r = Resume(
        user_id=user.id,
        filename=fname[:255],
        file_type=ext,
        file_path=str(fpath),
        extracted_text=text[:30000],
        structured_profile=analysis["structured_profile"],
        explicit_skills=analysis["explicit_skills"],
        inferred_skills=analysis["inferred_skills"],
        summary=analysis["summary"],
        is_active=True,
        processed_at=datetime.now(timezone.utc),
    )
    db.add(r)
    db.commit()
    return {
        "id": r.id,
        "filename": r.filename,
        "summary": r.summary,
        "explicit_skills": r.explicit_skills,
        "inferred_skills": r.inferred_skills,
        "structured_profile": r.structured_profile,
    }


@router.get("/resumes")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Resume).filter_by(user_id=user.id).order_by(Resume.uploaded_at.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "filename": r.filename,
                "file_type": r.file_type,
                "summary": r.summary,
                "explicit_skills": r.explicit_skills,
                "inferred_skills": r.inferred_skills,
                "structured_profile": r.structured_profile,
                "is_active": r.is_active,
                "uploaded_at": r.uploaded_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.delete("/resumes/{resume_id}")
def delete_resume(resume_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.query(Resume).filter_by(id=resume_id, user_id=user.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Resume not found")
    db.delete(r)
    db.commit()
    return {"deleted": True, "note": "General job discovery remains unaffected."}


# ---------------------------------------------------------------------------
# Notifications & Saved Searches
# ---------------------------------------------------------------------------
@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Notification).filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": n.id,
                "type": n.notification_type,
                "title": n.title,
                "message": n.message,
                "related_job_id": n.related_job_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.get("/saved-searches")
def list_saved_searches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(SavedSearch).filter_by(user_id=user.id).order_by(SavedSearch.created_at.desc()).all()
    return {"items": [{"id": s.id, "name": s.name, "conditions": s.conditions, "notification_enabled": s.notification_enabled} for s in rows]}


@router.post("/saved-searches")
def create_saved_search(body: SavedSearchIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = SavedSearch(user_id=user.id, name=body.name, conditions=body.conditions, notification_enabled=body.notification_enabled)
    db.add(s)
    db.commit()
    return {"id": s.id, "name": s.name}


# ---------------------------------------------------------------------------
# AI Career Assistant
# ---------------------------------------------------------------------------
@router.post("/assistant/chat")
async def assistant_chat(
    body: AssistantChatIn,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    parsed = parse_nl_search_query(body.message)
    query = db.query(Job).options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records)).filter(Job.availability_status == "ACTIVE")
    if parsed.get("q"):
        kw = parsed["q"].split()[0]
        query = query.filter(or_(Job.normalized_title.ilike(f"%{kw}%"), Job.description.ilike(f"%{kw}%")))
    if body.country or parsed.get("country"):
        query = query.filter(Job.country.ilike(f"%{body.country or parsed['country']}%"))
    if body.work_arrangement or parsed.get("work_arrangement"):
        query = query.filter(Job.work_arrangement == (body.work_arrangement or parsed["work_arrangement"]).upper())
    if parsed.get("visa_only"):
        query = query.filter(Job.visa_sponsorship_status == "EXPLICITLY_MENTIONED")

    jobs = query.order_by(Job.posting_date.desc().nullslast()).limit(12).all()
    if not jobs:
        jobs = (
            db.query(Job)
            .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
            .filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
            .order_by(Job.posting_date.desc().nullslast())
            .limit(8)
            .all()
        )
    serialized = [_serialize_job(j) for j in jobs]
    resume_skills = _get_active_resume_skills(db, user)
    res = await generate_assistant_reply(body.message, serialized, resume_skills)
    return {**res, "parsed_filters": parsed, "referenced_jobs": serialized[:6]}


# ---------------------------------------------------------------------------
# Real Database-Driven Dashboard Analytics
# ---------------------------------------------------------------------------
@router.get("/dashboard/analytics")
def dashboard_analytics(db: Session = Depends(get_db), user: Optional[User] = Depends(get_current_user_optional)):
    total_jobs = db.query(func.count(Job.id)).scalar() or 0
    active_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE").scalar() or 0
    cutoff_15 = datetime.now(timezone.utc) - timedelta(days=15)
    cutoff_7 = datetime.now(timezone.utc) - timedelta(days=7)
    cutoff_24h = datetime.now(timezone.utc) - timedelta(hours=24)
    recent_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.posting_date >= cutoff_15).scalar() or 0
    jobs_7d = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.posting_date >= cutoff_7).scalar() or 0
    jobs_24h = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.posting_date >= cutoff_24h).scalar() or 0
    fresher_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_LEVELS | {"INTERN_OR_ENTRY", "ENTRY"}))).scalar() or 0
    internships = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.experience_level == "INTERNSHIP").scalar() or 0
    full_time_fresher = max(0, fresher_jobs - internships)
    multi_source_jobs = (
        db.query(func.count())
        .select_from(
            db.query(JobSourceRecord.job_id)
            .group_by(JobSourceRecord.job_id)
            .having(func.count(JobSourceRecord.id) > 1)
            .subquery()
        )
        .scalar()
        or 0
    )
    india_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.country == "India").scalar() or 0
    tamil_nadu_jobs = db.query(func.count(Job.id)).filter(
        Job.availability_status == "ACTIVE",
        or_(
            Job.normalized_location.ilike("%Chennai%"),
            Job.normalized_location.ilike("%Coimbatore%"),
            Job.normalized_location.ilike("%Madurai%"),
            Job.normalized_location.ilike("%Tamil Nadu%"),
            Job.normalized_location.ilike("%Trichy%"),
            Job.normalized_location.ilike("%Salem%"),
        ),
    ).scalar() or 0
    posting_date_unknown = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.posting_date.is_(None)).scalar() or 0
    verified_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.verification_status == "VERIFIED").scalar() or 0
    remote_jobs = db.query(func.count(Job.id)).filter(Job.availability_status == "ACTIVE", Job.work_arrangement == "REMOTE").scalar() or 0
    by_experience = [
        {"name": EXPERIENCE_LABELS.get(lvl, lvl), "count": cnt}
        for lvl, cnt in db.query(Job.experience_level, func.count(Job.id)).filter(Job.availability_status == "ACTIVE").group_by(Job.experience_level).order_by(func.count(Job.id).desc()).all()
    ]
    by_employment_type = [
        {"name": (et or "FULL_TIME").replace("_", " ").title(), "count": cnt}
        for et, cnt in db.query(Job.employment_type, func.count(Job.id)).filter(Job.availability_status == "ACTIVE").group_by(Job.employment_type).order_by(func.count(Job.id).desc()).limit(6).all()
    ]
    total_companies = db.query(func.count(Company.id)).scalar() or 0
    total_sources = db.query(func.count(JobSourceRecord.id)).scalar() or 0
    visa_jobs = db.query(func.count(Job.id)).filter(Job.visa_sponsorship_status == "EXPLICITLY_MENTIONED").scalar() or 0
    with_salary = db.query(func.count(SalaryRecord.id)).scalar() or 0

    by_country = [
        {"name": name or "Unknown", "count": cnt}
        for name, cnt in db.query(Job.country, func.count(Job.id)).group_by(Job.country).order_by(func.count(Job.id).desc()).limit(8).all()
    ]
    by_category = [
        {"name": name or "General", "count": cnt}
        for name, cnt in db.query(Job.job_category, func.count(Job.id)).group_by(Job.job_category).order_by(func.count(Job.id).desc()).limit(8).all()
    ]
    by_source = [
        {"name": name, "count": cnt}
        for name, cnt in db.query(JobSourceRecord.source_name, func.count(JobSourceRecord.id)).group_by(JobSourceRecord.source_name).order_by(func.count(JobSourceRecord.id).desc()).all()
    ]
    by_verification = [
        {"name": name, "count": cnt}
        for name, cnt in db.query(Job.verification_status, func.count(Job.id)).group_by(Job.verification_status).all()
    ]

    user_stats = {"saved_jobs": 0, "applications": 0, "interviews": 0, "offers": 0}
    if user:
        user_stats["saved_jobs"] = db.query(func.count(SavedJob.id)).filter_by(user_id=user.id).scalar() or 0
        user_stats["applications"] = db.query(func.count(Application.id)).filter(Application.user_id == user.id, Application.status.in_(["APPLIED", "ASSESSMENT", "INTERVIEW", "SELECTED"])).scalar() or 0
        user_stats["interviews"] = db.query(func.count(Application.id)).filter_by(user_id=user.id, status="INTERVIEW").scalar() or 0
        user_stats["offers"] = db.query(func.count(Application.id)).filter_by(user_id=user.id, status="SELECTED").scalar() or 0

    return {
        "totals": {
            "total_jobs": total_jobs,
            "active_jobs": active_jobs,
            "recent_15d_jobs": recent_jobs,
            "jobs_7d": jobs_7d,
            "jobs_24h": jobs_24h,
            "fresher_jobs": fresher_jobs,
            "internships": internships,
            "full_time_fresher_jobs": full_time_fresher,
            "multi_source_jobs": multi_source_jobs,
            "india_jobs": india_jobs,
            "tamil_nadu_jobs": tamil_nadu_jobs,
            "posting_date_unknown": posting_date_unknown,
            "verified_jobs": verified_jobs,
            "remote_jobs": remote_jobs,
            "total_companies": total_companies,
            "total_source_records": total_sources,
            "visa_sponsored_jobs": visa_jobs,
            "jobs_with_salary": with_salary,
        },
        "user_stats": user_stats,
        "by_country": by_country,
        "by_category": by_category,
        "by_source": by_source,
        "by_verification": by_verification,
        "by_experience": by_experience,
        "by_employment_type": by_employment_type,
    }


# ---------------------------------------------------------------------------
# Maintenance, Career Prep, Data Export & Admin Overview (SRS Completion)
# ---------------------------------------------------------------------------
@router.post("/jobs/expire-stale")
def expire_stale_jobs(max_age_days: int = Query(default=60, ge=15, le=180), db: Session = Depends(get_db)):
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    stale = db.query(Job).filter(Job.availability_status == "ACTIVE", Job.posting_date < cutoff).all()
    for j in stale:
        j.availability_status = "EXPIRED"
        j.verification_status = "EXPIRED"
    db.commit()
    return {"expired_count": len(stale), "cutoff": cutoff.isoformat()}


@router.post("/jobs/reprocess")
def reprocess_jobs(db: Session = Depends(get_db)):
    """Re-normalize country names, English categories, and verification flags safely in place."""
    jobs = db.query(Job).options(joinedload(Job.company), joinedload(Job.verifications)).all()
    updated = 0
    for j in jobs:
        new_country, new_city = infer_country(j.normalized_location, j.work_arrangement == "REMOTE")
        new_cat = classify_category(j.normalized_title, j.job_category)
        new_exp = classify_experience(j.normalized_title, j.description)
        verif = evaluate_verification(
            j.normalized_title, j.description, j.company.name if j.company else "Unknown",
            j.primary_source_name, j.primary_application_url, j.posting_date,
        )
        changed = (j.country != new_country or j.job_category != new_cat or j.experience_level != new_exp or j.verification_status != verif["verification_status"])
        j.country = new_country[:100]
        if new_city:
            j.city = new_city[:120]
        j.job_category = new_cat[:100]
        j.experience_level = new_exp
        j.verification_status = verif["verification_status"]
        j.availability_status = "EXPIRED" if verif["verification_status"] == "EXPIRED" else "ACTIVE"
        if j.verifications:
            latest = j.verifications[-1]
            latest.verification_status = verif["verification_status"]
            latest.verification_evidence = verif["verification_evidence"]
            latest.risk_indicators = verif["risk_indicators"]
            latest.confidence_level = verif["confidence_level"]
            latest.explanation = verif["explanation"]
        if changed:
            updated += 1
    db.commit()
    return {"total": len(jobs), "updated": updated}


@router.post("/jobs/{job_id}/translate")
async def translate_job_to_english(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    lang = detect_listing_language(f"{job.normalized_title} {job.description}")
    if lang == "en":
        return {"job_id": job.id, "source_language": "en", "translated": False, "text": job.description, "notice": "This job description is already in English."}

    # Check persistent translation cache in Postgres/SQLAlchemy
    cached = db.query(AIAnalysis).filter_by(entity_type="job", entity_id=job.id, analysis_type="translation_en").first()
    if cached and cached.structured_result.get("text"):
        return {
            "job_id": job.id,
            "source_language": lang,
            "translated": True,
            "cached": True,
            "provider": cached.model_reference,
            "text": cached.structured_result["text"],
            "notice": "Cached English translation (machine/AI-translated). Original employer text is preserved below.",
        }

    settings = get_settings()
    translated_text = None
    provider_used = None

    if (settings.LLM_PROVIDER or "rule_based").lower() in {"gemini", "openai", "ollama"} and (settings.LLM_API_KEY or settings.LLM_PROVIDER == "ollama"):
        res = await generate_assistant_reply(
            f"Translate this job description from {lang.upper()} to clear English. Preserve proper company names, cities, and URLs verbatim. Output only the translation.\n\n{job.description[:4000]}",
            [],
        )
        if res.get("provider") != "rule_based_fallback":
            translated_text = res["reply"]
            provider_used = res["provider"]

    # Free in-platform machine translation via MyMemory (chunked safely)
    if not translated_text:
        import httpx
        chunks = []
        raw_desc = (job.description or "")[:1800]
        for i in range(0, len(raw_desc), 450):
            part = raw_desc[i:i + 450]
            if part.strip():
                chunks.append(part)
        out_parts = []
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                for ch in chunks:
                    r = await client.get(
                        "https://api.mymemory.translated.net/get",
                        params={"q": ch, "langpair": f"{lang}|en"},
                    )
                    if r.status_code == 200:
                        t = (r.json().get("responseData") or {}).get("translatedText")
                        if t:
                            out_parts.append(t)
            if out_parts:
                translated_text = " ".join(out_parts)
                provider_used = "mymemory_machine_translation"
        except Exception:
            pass

    if translated_text:
        db.add(AIAnalysis(
            entity_type="job",
            entity_id=job.id,
            analysis_type="translation_en",
            model_reference=provider_used or "machine_translation",
            structured_result={"text": translated_text, "source_language": lang},
            source_references=[job.primary_application_url],
            confidence="MEDIUM",
        ))
        db.commit()
        return {
            "job_id": job.id,
            "source_language": lang,
            "translated": True,
            "cached": False,
            "provider": provider_used,
            "text": translated_text,
            "notice": "Machine-translated into English and cached. Original employer text is preserved below.",
        }

    return {
        "job_id": job.id,
        "source_language": lang,
        "translated": False,
        "provider": "unavailable",
        "text": None,
        "notice": "Translation service is temporarily unavailable or rate-limited. Original employer description is preserved below.",
    }


@router.post("/jobs/{job_id}/cover-letter")
def generate_cover_letter(
    job_id: str,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    job = db.query(Job).options(joinedload(Job.company)).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    resume_skills = _get_active_resume_skills(db, user)
    req = job.required_skills or []
    matched = [s for s in req if any(r.lower() == s.lower() for r in resume_skills)]
    missing = [s for s in req if s not in matched]
    comp = job.company.name if job.company else "the hiring team"
    user_name = user.name if user else "Applicant"

    draft = (
        f"Dear Hiring Team at {comp},\n\n"
        f"I am excited to apply for the {job.normalized_title} role ({job.normalized_location}). "
        + (f"My background aligns closely with key requirements including {', '.join(matched[:6])}. " if matched else "")
        + f"I am drawn to this opportunity because of its focus on {job.job_category} and would welcome the chance to discuss how I can contribute to {comp}.\n\n"
        f"Thank you for your time and consideration.\n\nBest regards,\n{user_name}"
    )
    return {
        "job_id": job.id,
        "draft": draft,
        "matched_keywords": matched,
        "keywords_to_highlight_or_build": missing[:6],
        "notice": "Draft generated from verified job details and optional resume skills. Review and personalize before sending.",
    }


@router.post("/jobs/{job_id}/interview-prep")
def generate_interview_prep(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).options(joinedload(Job.company)).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    skills = (job.required_skills or [])[:6]
    comp = job.company.name if job.company else "the company"
    questions = [
        f"Walk through a real project where you applied {', '.join(skills[:2]) or job.job_category} and explain the measurable impact.",
        f"Why are you interested in the {job.normalized_title} role at {comp}?",
    ]
    for sk in skills[:4]:
        questions.append(f"Describe a challenge you solved involving {sk} and what trade-offs you considered.")
    return {
        "job_id": job.id,
        "role": job.normalized_title,
        "company": comp,
        "focus_skills": skills,
        "practice_questions": questions,
        "checklist": [
            f"Research {comp}'s products and open vacancies on the Companies page.",
            "Prepare 3–4 STAR-format stories with concrete metrics.",
            "Verify work arrangement, compensation expectations, and visa/location requirements.",
        ],
    }


class ResumeOptimizeIn(BaseModel):
    job_id: str


@router.post("/resumes/optimize")
def optimize_resume_for_job(
    body: ResumeOptimizeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter_by(id=body.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    resume_skills = _get_active_resume_skills(db, user)
    compat = score_job_compatibility(resume_skills, job.required_skills or [], job.normalized_title)
    suggestions = []
    if not resume_skills:
        suggestions.append("Upload a resume first to receive personalized ATS keyword suggestions.")
    if compat["missing_skills"]:
        suggestions.append(f"Add genuine experience or projects demonstrating: {', '.join(compat['missing_skills'][:6])}.")
    suggestions.append("Quantify achievements with concrete metrics (latency, revenue, users, time saved).")
    suggestions.append("Mirror the exact role terminology truthfully without fabricating skills.")
    return {"job_id": job.id, "compatibility": compat, "suggestions": suggestions}


@router.get("/users/me/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter_by(user_id=user.id).first()
    saved = [s.job_id for s in db.query(SavedJob).filter_by(user_id=user.id).all()]
    apps = [
        {"job_id": a.job_id, "status": a.status, "notes": a.notes, "application_date": a.application_date.isoformat() if a.application_date else None}
        for a in db.query(Application).filter_by(user_id=user.id).all()
    ]
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email, "created_at": user.created_at.isoformat()},
        "preferences": {"preferred_countries": pref.preferred_countries if pref else [], "preferred_skills": pref.preferred_skills if pref else []},
        "saved_job_ids": saved,
        "applications": apps,
    }


@router.delete("/users/me")
def delete_my_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(user)
    db.commit()
    return {"deleted": True}


@router.post("/admin/enforce-fresher-only")
def enforce_fresher_only(db: Session = Depends(get_db)):
    """Safely remove unreferenced experienced/unclear jobs while preserving all user-saved/applied records."""
    protected_ids = {r.job_id for r in db.query(SavedJob.job_id).all()} | {r.job_id for r in db.query(Application.job_id).all()}
    jobs = db.query(Job).all()
    before_total = len(jobs)
    kept = removed_exp = removed_unclear = protected = 0
    for j in jobs:
        accepted, cat, _reason = evaluate_fresher_eligibility(j.normalized_title, j.description, j.employment_type)
        if accepted:
            j.experience_level = cat
            kept += 1
        elif j.id in protected_ids:
            j.experience_level = cat
            protected += 1
        else:
            db.delete(j)
            if cat == "ELIGIBILITY_UNCLEAR":
                removed_unclear += 1
            else:
                removed_exp += 1
    db.commit()
    return {
        "before_total": before_total,
        "kept_fresher_jobs": kept,
        "removed_experienced": removed_exp,
        "removed_unclear": removed_unclear,
        "protected_user_references": protected,
        "after_total": kept + protected,
    }


@router.get("/admin/overview")
def admin_overview(db: Session = Depends(get_db)):
    ensure_connectors_seeded(db)
    conns = db.query(ConnectorRegistry).all()
    suspicious = db.query(func.count(Job.id)).filter(Job.verification_status == "SUSPICIOUS").scalar() or 0
    expired = db.query(func.count(Job.id)).filter(Job.availability_status == "EXPIRED").scalar() or 0
    runs = db.query(CollectionRun).order_by(CollectionRun.started_at.desc()).limit(10).all()
    return {
        "connectors_total": len(conns),
        "connectors_active": sum(1 for c in conns if c.status == "ACTIVE"),
        "suspicious_jobs_flagged": suspicious,
        "expired_jobs": expired,
        "recent_runs": [
            {"connector": r.connector_name, "status": r.status, "fetched": r.fetched_count, "created": r.created_count, "error": r.error_message}
            for r in runs
        ],
    }


@router.get("/roadmap/fresher")
def fresher_career_roadmap(target_role: str = Query(default="Python / AI Fresher"), db: Session = Depends(get_db)):
    """Real market-demand-grounded fresher career roadmap & beginner interview questions."""
    rows = db.query(Job.required_skills).filter(
        Job.availability_status == "ACTIVE",
        Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)),
    ).all()
    counts: dict[str, int] = {}
    for (skills,) in rows:
        if isinstance(skills, list):
            for s in skills:
                counts[s] = counts.get(s, 0) + 1
    top_skills = [{"skill": k, "demand_count": v} for k, v in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:10]]
    return {
        "target_role": target_role,
        "fresher_jobs_analyzed": len(rows),
        "top_demanded_fresher_skills": top_skills,
        "phases": [
            {"phase": "Phase 1 — Core Foundations (Weeks 1–3)", "focus": "Python, SQL, Git, Data Structures & Problem Solving", "deliverable": "20+ solved array/string/SQL problems + clean GitHub profile."},
            {"phase": "Phase 2 — Practical Build (Weeks 4–7)", "focus": "FastAPI/REST APIs, React basics, PostgreSQL, Docker basics", "deliverable": "1 deployed full-stack project with README and live demo URL."},
            {"phase": "Phase 3 — AI & Portfolio (Weeks 8–10)", "focus": "LLM APIs, RAG retrieval, embeddings, prompt safety", "deliverable": "1 evidence-backed AI portfolio project (like GlobalJobIQ)."},
            {"phase": "Phase 4 — Interview & Applications (Weeks 11–12)", "focus": "STAR HR stories, project walkthroughs, targeted fresher applications", "deliverable": "Apply daily to confirmed Fresher/Internship roles in Tamil Nadu & India."},
        ],
        "interview_tracks": {
            "Python": ["Explain list vs tuple vs set and when to use each.", "What are decorators and generators in Python?", "How do you handle exceptions and async I/O?"],
            "SQL": ["Explain INNER JOIN vs LEFT JOIN with an example.", "What is an index and when does it hurt writes?", "How do you find duplicate rows in a table?"],
            "AI / ML / LLM": ["What is Retrieval-Augmented Generation (RAG) and why reduce hallucinations?", "Explain precision vs recall with a spam-detection example.", "What are embeddings and cosine similarity?"],
            "HR / Fresher": ["Walk me through your final-year / portfolio project.", "Tell me about a bug that challenged you and how you fixed it.", "Why are you excited to start your career with us?"],
        },
    }


@router.get("/skills/demand")
def skills_demand(limit: int = Query(default=20, ge=5, le=50), db: Session = Depends(get_db)):
    """Real database-driven skill demand trends across active jobs."""
    rows = db.query(Job.required_skills).filter(Job.availability_status == "ACTIVE").all()
    counts: dict[str, int] = {}
    for (skills,) in rows:
        if isinstance(skills, list):
            for s in skills:
                if isinstance(s, str) and s.strip():
                    counts[s.strip()] = counts.get(s.strip(), 0) + 1
    top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return {"total_active_jobs_analyzed": len(rows), "skills": [{"skill": k, "count": v} for k, v in top]}


class CompareJobsIn(BaseModel):
    job_ids: list[str] = Field(min_length=2, max_length=4)


@router.post("/jobs/compare")
def compare_jobs(body: CompareJobsIn, db: Session = Depends(get_db)):
    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.id.in_(body.job_ids))
        .all()
    )
    if len(jobs) < 2:
        raise HTTPException(status_code=400, detail="Provide at least 2 valid job IDs to compare.")
    serialized = [_serialize_job(j) for j in jobs]
    skill_sets = [set(j["skills"]) for j in serialized]
    shared = sorted(set.intersection(*skill_sets)) if skill_sets else []
    return {
        "jobs": serialized,
        "shared_skills": shared,
        "comparison_summary": f"Comparing {len(serialized)} roles with {len(shared)} shared extracted skill(s).",
    }


class AnalyzeResumeTextIn(BaseModel):
    text: str = Field(min_length=20, max_length=30000)


@router.post("/resumes/analyze-text")
def analyze_resume_text_endpoint(body: AnalyzeResumeTextIn, db: Session = Depends(get_db)):
    """Guest- and user-friendly evidence-based resume analyzer with real market skill-gap check."""
    import re as _re
    analysis = analyze_resume_text(body.text)
    prof = analysis["structured_profile"]
    sections = prof.get("sections_found", {})
    score = 30
    score += 15 if sections.get("education") else 0
    score += 15 if sections.get("experience") else 0
    score += 15 if sections.get("projects") else 0
    score += 10 if sections.get("certifications") else 0
    score += 10 if prof.get("has_metrics") else 0
    score += 5 if len(analysis["explicit_skills"]) >= 5 else 0
    completeness = min(100, score)

    grad_match = _re.search(r"\b(201[89]|202[0-9]|2030)\b", body.text)
    skills_low = {s.lower() for s in analysis["explicit_skills"]}
    # Recommend roles honestly based on demonstrated skills
    recommended_roles = []
    if {"python", "sql"} & skills_low:
        recommended_roles.append("Python Developer (Fresher / Entry Level)")
    if {"machine learning", "nlp", "llm", "ai", "pytorch", "tensorflow"} & skills_low:
        recommended_roles.append("AI / ML / GenAI Intern")
    if {"sql", "excel", "tableau", "power bi", "data analysis"} & skills_low:
        recommended_roles.append("Data Analyst (Fresher)")
    if {"react", "typescript", "javascript", "html", "css"} & skills_low:
        recommended_roles.append("Frontend / Full-Stack Junior Developer")
    if not recommended_roles:
        recommended_roles.append("IT Graduate Trainee / Technical Support Entry Level")

    # Compare against real market demand in PostgreSQL
    rows = db.query(Job.required_skills).filter(Job.availability_status == "ACTIVE").all()
    market_counts: dict[str, int] = {}
    for (sks,) in rows:
        if isinstance(sks, list):
            for s in sks:
                market_counts[s] = market_counts.get(s, 0) + 1
    top_market = [k for k, _ in sorted(market_counts.items(), key=lambda kv: kv[1], reverse=True)[:12]]
    missing_market = [s for s in top_market if s.lower() not in skills_low][:6]

    ats_checks = [
        {"check": "Education section detected", "passed": bool(sections.get("education"))},
        {"check": "Projects section detected", "passed": bool(sections.get("projects"))},
        {"check": "Experience / Internship section detected", "passed": bool(sections.get("experience"))},
        {"check": "Certifications section detected", "passed": bool(sections.get("certifications"))},
        {"check": "Quantified achievements / metrics detected", "passed": bool(prof.get("has_metrics"))},
        {"check": "At least 5 technical/professional skills found", "passed": len(analysis["explicit_skills"]) >= 5},
    ]

    return {
        **analysis,
        "completeness_score": completeness,
        "graduation_year_detected": grad_match.group(1) if grad_match else None,
        "recommended_roles": recommended_roles,
        "missing_in_demand_skills": missing_market,
        "ats_checks": ats_checks,
        "notice": "All findings are extracted directly from the text you provided. No skills, experience, or achievements are invented.",
    }


class ResumeJobCompareIn(BaseModel):
    resume_text: str = Field(min_length=20, max_length=30000)
    job_id: str


@router.post("/resumes/compare-job")
def compare_resume_with_job(body: ResumeJobCompareIn, db: Session = Depends(get_db)):
    """Compare pasted/uploaded resume text against a real platform fresher job description."""
    job = db.query(Job).options(joinedload(Job.company)).filter_by(id=body.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    analysis = analyze_resume_text(body.resume_text)
    resume_skills = analysis["explicit_skills"]
    compat = score_job_compatibility(resume_skills, job.required_skills or [], job.normalized_title)
    suggestions = []
    if compat["missing_skills"]:
        suggestions.append(f"Consider adding truthful project evidence or learning: {', '.join(compat['missing_skills'][:6])}.")
    if not analysis["structured_profile"].get("has_metrics"):
        suggestions.append("Add measurable impact metrics (e.g., '% improvement', 'latency reduced', 'users served') where truthful.")
    suggestions.append("Mirror the job's exact core terminology in your summary and project bullets without fabricating experience.")
    improved_summary = (
        f"Entry-level {job.job_category} candidate targeting {job.normalized_title} at {job.company.name if job.company else 'the employer'}. "
        + (f"Demonstrated skills in {', '.join(compat['matched_skills'][:6])}." if compat["matched_skills"] else f"Currently building core skills relevant to {job.job_category}.")
    )
    return {
        "job_id": job.id,
        "job_title": job.normalized_title,
        "company": job.company.name if job.company else "Unknown",
        "compatibility": compat,
        "suggestions": suggestions,
        "improved_summary_draft": improved_summary,
        "notice": "Transparent keyword & skill comparison only — does not guarantee passing every ATS system and never fabricates qualifications.",
    }


@router.post("/resumes/extract-file")
async def extract_resume_file_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Extract and analyze an uploaded PDF or DOCX resume (works with or without login).
    Never invents skills, qualifications, projects, or experience.
    """
    fname = file.filename or "resume.pdf"
    ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    if ext not in {"pdf", "docx"}:
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload a PDF or DOCX resume.")
    content = await file.read()
    max_bytes = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail=f"File exceeds {get_settings().MAX_UPLOAD_MB} MB limit.")
    try:
        text = extract_text_from_bytes(content, ext)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse {ext.upper()} document: {str(exc)[:180]}")
    if len((text or "").strip()) < 20:
        raise HTTPException(status_code=400, detail="Could not extract readable text from this file (it may be scanned/image-only). Please upload a text-based PDF or DOCX.")

    import re as _re
    analysis = analyze_resume_text(text)
    prof = analysis["structured_profile"]
    sections = prof.get("sections_found", {})
    score = 30
    score += 15 if sections.get("education") else 0
    score += 15 if sections.get("experience") else 0
    score += 15 if sections.get("projects") else 0
    score += 10 if sections.get("certifications") else 0
    score += 10 if prof.get("has_metrics") else 0
    score += 5 if len(analysis["explicit_skills"]) >= 5 else 0
    completeness = min(100, score)

    grad_match = _re.search(r"\b(201[89]|202[0-9]|2030)\b", text)
    skills_low = {s.lower() for s in analysis["explicit_skills"]}
    recommended_roles = []
    if {"python", "sql"} & skills_low:
        recommended_roles.append("Python Developer (Fresher / Entry Level)")
    if {"machine learning", "nlp", "llm", "ai", "pytorch", "tensorflow"} & skills_low:
        recommended_roles.append("AI / ML / GenAI Intern")
    if {"sql", "excel", "tableau", "power bi", "data analysis"} & skills_low:
        recommended_roles.append("Data Analyst (Fresher)")
    if {"react", "typescript", "javascript", "html", "css"} & skills_low:
        recommended_roles.append("Frontend / Full-Stack Junior Developer")
    if not recommended_roles:
        recommended_roles.append("IT Graduate Trainee / Technical Support Entry Level")

    rows = db.query(Job.required_skills).filter(Job.availability_status == "ACTIVE").all()
    market_counts: dict[str, int] = {}
    for (sks,) in rows:
        if isinstance(sks, list):
            for s in sks:
                market_counts[s] = market_counts.get(s, 0) + 1
    top_market = [k for k, _ in sorted(market_counts.items(), key=lambda kv: kv[1], reverse=True)[:12]]
    missing_market = [s for s in top_market if s.lower() not in skills_low][:6]

    ats_checks = [
        {"check": "Education section detected", "passed": bool(sections.get("education"))},
        {"check": "Projects section detected", "passed": bool(sections.get("projects"))},
        {"check": "Experience / Internship section detected", "passed": bool(sections.get("experience"))},
        {"check": "Certifications section detected", "passed": bool(sections.get("certifications"))},
        {"check": "Quantified achievements / metrics detected", "passed": bool(prof.get("has_metrics"))},
        {"check": "At least 5 technical/professional skills found", "passed": len(analysis["explicit_skills"]) >= 5},
    ]
    return {
        "filename": fname[:255],
        "file_type": ext,
        "extracted_text": text[:30000],
        **analysis,
        "completeness_score": completeness,
        "graduation_year_detected": grad_match.group(1) if grad_match else None,
        "recommended_roles": recommended_roles,
        "missing_in_demand_skills": missing_market,
        "ats_checks": ats_checks,
        "notice": "All findings are extracted directly from your uploaded PDF/DOCX. No skills, experience, or achievements are invented.",
    }


class ResumeMultiCompareIn(BaseModel):
    resume_text: str = Field(min_length=10, max_length=30000)
    resume_skills: Optional[list[str]] = None
    job_ids: list[str] = Field(min_length=1, max_length=20)


@router.post("/resumes/compare-jobs")
def compare_resume_with_multiple_jobs(body: ResumeMultiCompareIn, db: Session = Depends(get_db)):
    """Compare uploaded resume content against multiple exact selected job IDs, sorted by relevance."""
    unique_ids = list(dict.fromkeys(jid.strip() for jid in body.job_ids if jid and jid.strip()))
    if not unique_ids:
        raise HTTPException(status_code=400, detail="Select at least one valid job ID to compare.")

    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.id.in_(unique_ids))
        .all()
    )
    by_id = {j.id: j for j in jobs}
    missing_ids = [jid for jid in unique_ids if jid not in by_id]

    analysis = analyze_resume_text(body.resume_text)
    resume_skills = list(dict.fromkeys(
        (body.resume_skills if body.resume_skills is not None else []) + analysis["explicit_skills"]
    )) if body.resume_skills else analysis["explicit_skills"]

    r_emb, emb_backend = generate_embedding(body.resume_text)
    is_sem = emb_backend in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2"}

    comparisons = []
    for jid in unique_ids:
        j = by_id.get(jid)
        if not j:
            continue
        is_fresher, elig_reason = fresher_eligibility_info(j.experience_level, j.normalized_title)
        desc = (j.description or "").strip()
        job_skills = j.required_skills or []
        match = compute_hybrid_match(
            resume_text=body.resume_text,
            resume_skills=resume_skills,
            job_title=j.normalized_title,
            job_description=desc,
            job_skills=job_skills,
            fresher_eligible=is_fresher,
            resume_embedding=r_emb,
            resume_backend=emb_backend,
        )
        comparisons.append({
            "job_id": j.id,
            "job_title": j.normalized_title,
            "company": j.company.name if j.company else "Unknown",
            "location": j.normalized_location,
            "country": j.country,
            "experience_label": EXPERIENCE_LABELS.get(j.experience_level, j.experience_level),
            "fresher_eligible": is_fresher,
            "eligibility_reason": elig_reason,
            "availability_status": j.availability_status,
            "description_available": bool(desc),
            "primary_application_url": j.primary_application_url,
            "match_score": match["match_score"],
            "is_semantic": match["is_semantic"],
            "embedding_backend": match["embedding_backend"],
            "components": match["components"],
            "matched_skills": match["matched_skills"],
            "not_found_in_resume": match["missing_skills"],
            "education_detected_in_resume": bool(analysis["structured_profile"].get("sections_found", {}).get("education")),
            "explanation": (
                match["explanation"]
                + (" Note: Skills under 'Not found in resume' may simply be omitted from your document." if match["missing_skills"] else "")
            ),
            "llm_generated": False,
        })

    comparisons.sort(key=lambda c: c["match_score"], reverse=True)
    return {
        "embedding_backend": emb_backend,
        "is_semantic": is_sem,
        "llm_generated": False,
        "resume_skills_used": resume_skills,
        "requested_count": len(unique_ids),
        "compared_count": len(comparisons),
        "missing_or_deleted_job_ids": missing_ids,
        "comparisons": comparisons,
        "notice": (
            "Sorted by relevance using neural 384-dim semantic + skill overlap scoring."
            if is_sem
            else "Sorted by relevance using non-semantic lexical 384-dim hash + skill overlap matching (not LLM-generated)."
        ),
    }


class AssistantJobExplainIn(BaseModel):
    job_id: str


@router.post("/assistant/explain-job")
def assistant_explain_job(body: AssistantJobExplainIn, db: Session = Depends(get_db)):
    """Explain an actual job listing in simple fresher-friendly language with red-flag check."""
    job = db.query(Job).options(joinedload(Job.company), joinedload(Job.verifications)).filter_by(id=body.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    is_fresher, reason = fresher_eligibility_info(job.experience_level, job.normalized_title)
    verif = job.verifications[-1] if job.verifications else None
    skills = job.required_skills or []
    return {
        "job_id": job.id,
        "title": job.normalized_title,
        "company": job.company.name if job.company else "Unknown",
        "simple_summary": f"This is a {job.work_arrangement.lower()} {job.employment_type.replace('_', ' ').lower()} role in {job.normalized_location} ({job.country}) focused on {job.job_category}.",
        "eligibility": {"fresher_eligible": is_fresher, "category": job.experience_level, "explanation": reason},
        "core_skills": skills[:8],
        "verification_status": job.verification_status,
        "red_flags": (verif.risk_indicators if verif and verif.risk_indicators else []),
        "honest_disclosure": "Analysis is rule-based directly from the stored employer listing (no generative LLM or invented company details).",
    }


class MockInterviewIn(BaseModel):
    role: str = Field(default="Python Developer Fresher", max_length=120)
    job_id: Optional[str] = None
    answer: Optional[str] = Field(default=None, max_length=3000)


@router.post("/assistant/mock-interview")
def assistant_mock_interview(body: MockInterviewIn, db: Session = Depends(get_db)):
    """Interactive rule-based technical & HR mock interview workspace."""
    skills: list[str] = []
    role_label = body.role
    if body.job_id:
        job = db.query(Job).filter_by(id=body.job_id).first()
        if job:
            role_label = job.normalized_title
            skills = (job.required_skills or [])[:5]
    questions = [
        {"type": "Technical", "question": f"Explain a real project where you used {skills[0] if skills else 'Python or SQL'}. What problem did it solve?", "sample_tip": "Use Problem → Approach → Result with one concrete metric."},
        {"type": "Technical", "question": f"What is the difference between a list/array and a hash map/dictionary, and when do you use each?", "sample_tip": "Mention O(1) average key lookup vs ordered indexing."},
        {"type": "HR", "question": f"Why are you applying for a {role_label} role and what makes you ready as a fresher?", "sample_tip": "Connect 1–2 projects, learning speed, and genuine interest in the role."},
        {"type": "HR", "question": "Tell me about a bug or setback you faced during a project and how you solved it.", "sample_tip": "Show calm debugging steps and what you learned afterward."},
    ]
    feedback = None
    if body.answer and body.answer.strip():
        words = len(body.answer.split())
        has_metric = any(ch.isdigit() for ch in body.answer)
        tips = []
        if words < 25:
            tips.append("Your answer is quite short — aim for 60–120 words using Situation, Action, and Result.")
        else:
            tips.append(f"Good length ({words} words) for a structured spoken answer.")
        if not has_metric:
            tips.append("Add a concrete number or measurable outcome (e.g., speed, count, accuracy) to make it stronger.")
        if not any(k in body.answer.lower() for k in ("built", "implemented", "fixed", "designed", "tested", "created", "learned")):
            tips.append("Use stronger action verbs (built, implemented, tested, debugged) to highlight your personal contribution.")
        feedback = {"word_count": words, "has_metrics": has_metric, "suggestions": tips}
    return {
        "role": role_label,
        "questions": questions,
        "feedback": feedback,
        "notice": "Rule-based coaching grounded in common fresher interview rubrics (no paid LLM required).",
    }


@router.get("/ai/status")
def ai_status():
    """Truthful status of AI, embedding, optional Ollama, and optional Hugging Face providers."""
    return get_ai_provider_status()


class SemanticMatchIn(BaseModel):
    resume_text: str = Field(min_length=20, max_length=30000)
    limit: int = Field(default=15, ge=1, le=50)
    country: Optional[str] = None


@router.post("/jobs/semantic-match")
def semantic_match_jobs(body: SemanticMatchIn, db: Session = Depends(get_db)):
    """Rank active strict-fresher jobs against resume text using 384-dim cosine similarity + skill overlap + fresher check."""
    analysis = analyze_resume_text(body.resume_text)
    resume_skills = analysis["explicit_skills"]
    r_emb, emb_backend = generate_embedding(body.resume_text)

    q = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
    )
    if body.country:
        norm_c = normalize_country_query(body.country)
        q = q.filter(or_(Job.country.ilike(norm_c), Job.normalized_location.ilike(f"%{norm_c}%")))
    jobs = q.all()

    ranked = []
    for j in jobs:
        is_fresher, _ = fresher_eligibility_info(j.experience_level, j.normalized_title)
        match = compute_hybrid_match(
            resume_text=body.resume_text,
            resume_skills=resume_skills,
            job_title=j.normalized_title,
            job_description=j.description or "",
            job_skills=j.required_skills or [],
            fresher_eligible=is_fresher,
            resume_embedding=r_emb,
            resume_backend=emb_backend,
        )
        item = _serialize_job(j)
        item["semantic_match"] = match
        ranked.append((match["match_score"], item))

    ranked.sort(key=lambda pair: pair[0], reverse=True)
    is_sem = emb_backend in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2"}
    return {
        "embedding_backend": emb_backend,
        "is_semantic": is_sem,
        "vector_dim": 384,
        "llm_generated": False,
        "extracted_resume_skills": resume_skills,
        "total_candidates": len(ranked),
        "items": [it for _, it in ranked[:body.limit]],
        "notice": (
            "Neural 384-dim semantic + skill overlap ranking (all-MiniLM-L6-v2)."
            if is_sem
            else "Non-semantic lexical 384-dim hash fallback + skill overlap ranking (install sentence-transformers or set HF_TOKEN for neural MiniLM embeddings)."
        ),
    }


PORTAL_INVESTIGATION_MATRIX = [
    {"portal_name": "LinkedIn Jobs", "source_url": "https://www.linkedin.com/jobs/", "access_method": "Official Partner API / Web", "authorization_status": "PARTNER_REQUIRED", "robots_policy": "DISALLOW", "http_status": None, "status": "RESTRICTED", "error_details": "robots.txt explicitly disallows automated access", "next_permitted_action": "Apply for LinkedIn Talent Solutions partner API or use JSearch aggregator"},
    {"portal_name": "Indeed India", "source_url": "https://in.indeed.com/", "access_method": "Official Publisher API / Web", "authorization_status": "PARTNER_REQUIRED", "robots_policy": "ALLOW", "http_status": 403, "status": "RESTRICTED", "error_details": "HTTP 403 Forbidden to automated requests", "next_permitted_action": "Use authorized Indeed Publisher / JSearch RapidAPI feed"},
    {"portal_name": "Naukri", "source_url": "https://www.naukri.com/fresher-jobs", "access_method": "Authorized Partner Feed / Web", "authorization_status": "PARTNER_REQUIRED", "robots_policy": "TIMEOUT", "http_status": None, "status": "RESTRICTED", "error_details": "ReadTimeout on robots.txt and listing page", "next_permitted_action": "Use employer official ATS boards or authorized Naukri API"},
    {"portal_name": "Glassdoor", "source_url": "https://www.glassdoor.co.in/", "access_method": "Official API / Web", "authorization_status": "PARTNER_REQUIRED", "robots_policy": "ALLOW", "http_status": 403, "status": "RESTRICTED", "error_details": "HTTP 403 Forbidden to automated requests", "next_permitted_action": "Use authorized JSearch RapidAPI aggregator"},
    {"portal_name": "Foundit", "source_url": "https://www.foundit.in/", "access_method": "JS SPA (No SSR JSON-LD/RSS)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No public RSS or SSR schema.org JobPosting nodes", "next_permitted_action": "GitHub Actions Playwright worker only if terms permit"},
    {"portal_name": "Shine", "source_url": "https://www.shine.com/job-search/fresher-jobs", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "Page loads JSON-LD shell without JobPosting objects", "next_permitted_action": "Official employer ATS cross-discovery or partner feed"},
    {"portal_name": "Internshala", "source_url": "https://internshala.com/internships/", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No public API, RSS, or SSR JobPosting nodes", "next_permitted_action": "Partner integration or manual outbound link"},
    {"portal_name": "Freshersworld", "source_url": "https://www.freshersworld.com/jobs/jobsearch/fresher-jobs", "access_method": "Public RSS /feed + JS HTML", "authorization_status": "PUBLIC_ACCESS_AVAILABLE", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "/feed returns 1 malformed template item (#!job_role!#)", "next_permitted_action": "Re-check /feed periodically when upstream template stabilizes"},
    {"portal_name": "TimesJobs", "source_url": "https://www.timesjobs.com/", "access_method": "JS HTML (No JSON-LD/RSS)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No public API, RSS, or JobPosting JSON-LD", "next_permitted_action": "Authorized partner feed or official employer ATS"},
    {"portal_name": "Hirist", "source_url": "https://www.hirist.tech/", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No SSR schema.org JobPosting nodes", "next_permitted_action": "Authorized partner feed or official employer ATS"},
    {"portal_name": "Instahyre", "source_url": "https://www.instahyre.com/search-jobs/", "access_method": "Web", "authorization_status": "AUTH_REQUIRED", "robots_policy": "ALLOW", "http_status": 403, "status": "RESTRICTED", "error_details": "HTTP 403 Forbidden to automated requests", "next_permitted_action": "Authorized partner API only"},
    {"portal_name": "Cutshort", "source_url": "https://cutshort.io/jobs/fresher-jobs", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No SSR schema.org JobPosting nodes", "next_permitted_action": "Authorized partner feed or official employer ATS"},
    {"portal_name": "Wellfound", "source_url": "https://wellfound.com/jobs", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No public API or SSR JobPosting nodes", "next_permitted_action": "Official startup ATS boards (Greenhouse/Lever/Ashby)"},
    {"portal_name": "Apna", "source_url": "https://apna.co/jobs", "access_method": "JS SPA (No SSR JobPosting)", "authorization_status": "NOT_CONFIGURED", "robots_policy": "ALLOW", "http_status": 200, "status": "UNAVAILABLE", "error_details": "No SSR schema.org JobPosting nodes", "next_permitted_action": "Authorized partner feed"},
    {"portal_name": "WorkIndia", "source_url": "https://www.workindia.in/jobs/", "access_method": "Web", "authorization_status": "PARTNER_REQUIRED", "robots_policy": "HTTP_403", "http_status": 403, "status": "RESTRICTED", "error_details": "HTTP 403 on robots.txt and listing page", "next_permitted_action": "Authorized partner API only"},
]


@router.get("/sources/portal-matrix")
def sources_portal_matrix():
    """Evidence-based investigation matrix for all 15 target Indian job portals."""
    return {
        "total_portals_investigated": len(PORTAL_INVESTIGATION_MATRIX),
        "last_audited_at": "2026-12-24T05:15:28Z",
        "connected_count": 0,
        "restricted_count": sum(1 for p in PORTAL_INVESTIGATION_MATRIX if p["status"] == "RESTRICTED"),
        "unavailable_count": sum(1 for p in PORTAL_INVESTIGATION_MATRIX if p["status"] == "UNAVAILABLE"),
        "portals": PORTAL_INVESTIGATION_MATRIX,
        "active_alternative_sources": "Official employer ATS boards (Greenhouse, Greenhouse India, Lever, Ashby, SmartRecruiters) + public APIs (ApprenticeshipIndia NAPS, Arbeitnow, Himalayas, Jobicy, Remotive, RemoteOK, Working Nomads).",
    }


@router.post("/sources/portals/probe")
async def probe_all_15_portals():
    """Run all 15 independent public portal adapters with strict robots/403 circuit-breakers."""
    from app.connectors.portal_adapters import run_all_portal_probes
    return await asyncio.to_thread(run_all_portal_probes)


class RagAskIn(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    resume_text: Optional[str] = Field(default=None, max_length=20000)
    country: Optional[str] = None
    top_k: int = Field(default=6, ge=1, le=12)
    history: list[dict] = Field(default_factory=list)


@router.post("/rag/ask")
async def rag_ask(
    body: RagAskIn,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    """Grounded Retrieval-Augmented Generation (RAG) endpoint with source citations & honest flags."""
    q = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.source_records), joinedload(Job.salary_records))
        .filter(Job.availability_status == "ACTIVE", Job.experience_level.in_(list(FRESHER_ACCEPTED_CATEGORIES)))
    )
    if body.country:
        norm_c = normalize_country_query(body.country)
        q = q.filter(or_(Job.country.ilike(norm_c), Job.normalized_location.ilike(f"%{norm_c}%")))
    jobs = q.order_by(Job.posting_date.desc().nullslast()).limit(150).all()
    job_dicts = [_serialize_job(j) for j in jobs]

    resume_skills = _get_active_resume_skills(db, user)
    if body.resume_text and len(body.resume_text.strip()) >= 15:
        resume_skills = list(dict.fromkeys(resume_skills + analyze_resume_text(body.resume_text)["explicit_skills"]))

    return await run_rag_query(body.question, job_dicts, resume_skills=resume_skills or None, top_k=body.top_k, history=body.history[-4:])
