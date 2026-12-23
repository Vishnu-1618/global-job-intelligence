from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def uid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="USER")  # USER | ADMIN
    account_status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    preferences: Mapped["UserPreference"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    preferred_countries: Mapped[list] = mapped_column(JSON, default=list)
    preferred_locations: Mapped[list] = mapped_column(JSON, default=list)
    preferred_job_categories: Mapped[list] = mapped_column(JSON, default=list)
    preferred_roles: Mapped[list] = mapped_column(JSON, default=list)
    preferred_skills: Mapped[list] = mapped_column(JSON, default=list)
    salary_minimum: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_maximum: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_currency: Mapped[str] = mapped_column(String(10), default="USD")
    employment_types: Mapped[list] = mapped_column(JSON, default=list)
    work_arrangements: Mapped[list] = mapped_column(JSON, default=list)
    experience_level: Mapped[str | None] = mapped_column(String(40), nullable=True)
    default_job_age_days: Mapped[int] = mapped_column(Integer, default=15)
    notification_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="preferences")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))  # pdf | docx
    file_path: Mapped[str] = mapped_column(String(500))
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    structured_profile: Mapped[dict] = mapped_column(JSON, default=dict)
    explicit_skills: Mapped[list] = mapped_column(JSON, default=list)
    inferred_skills: Mapped[list] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    analysis_status: Mapped[str] = mapped_column(String(20), default="COMPLETED")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200), index=True)
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    official_website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    career_page_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    headquarters: Mapped[str | None] = mapped_column(String(200), nullable=True)
    company_size: Mapped[str | None] = mapped_column(String(60), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_attribution: Mapped[str] = mapped_column(String(120), default="Job Listing Metadata")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    jobs: Mapped[list["Job"]] = relationship(back_populates="company")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    normalized_title: Mapped[str] = mapped_column(String(255), index=True)
    title_key: Mapped[str] = mapped_column(String(255), index=True)
    country: Mapped[str] = mapped_column(String(100), default="Global", index=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    normalized_location: Mapped[str] = mapped_column(String(255), default="Remote / Global")
    job_category: Mapped[str] = mapped_column(String(100), default="General", index=True)
    employment_type: Mapped[str] = mapped_column(String(40), default="FULL_TIME", index=True)
    work_arrangement: Mapped[str] = mapped_column(String(30), default="REMOTE", index=True)
    experience_level: Mapped[str] = mapped_column(String(40), default="MID", index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    language_requirements: Mapped[list] = mapped_column(JSON, default=list)

    # International intelligence (evidence-backed)
    visa_sponsorship_status: Mapped[str] = mapped_column(String(40), default="NOT_STATED")  # EXPLICITLY_MENTIONED | NOT_AVAILABLE | NOT_STATED
    visa_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    relocation_status: Mapped[str] = mapped_column(String(40), default="NOT_STATED")
    relocation_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    international_eligibility: Mapped[str] = mapped_column(String(120), default="Not explicitly stated")

    # Freshness & status
    posting_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    availability_status: Mapped[str] = mapped_column(String(30), default="ACTIVE", index=True)  # ACTIVE | EXPIRED | CLOSED
    primary_application_url: Mapped[str] = mapped_column(String(1000))
    primary_source_name: Mapped[str] = mapped_column(String(80), index=True)

    # Verification summary
    verification_status: Mapped[str] = mapped_column(String(30), default="UNVERIFIED", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    company: Mapped["Company"] = relationship(back_populates="jobs")
    source_records: Mapped[list["JobSourceRecord"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    verifications: Mapped[list["JobVerification"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    salary_records: Mapped[list["SalaryRecord"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobSourceRecord(Base):
    __tablename__ = "job_source_records"
    __table_args__ = (UniqueConstraint("source_name", "external_job_id", name="uq_source_external_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    source_name: Mapped[str] = mapped_column(String(80), index=True)
    external_job_id: Mapped[str] = mapped_column(String(200))
    original_title: Mapped[str] = mapped_column(String(300))
    original_description: Mapped[str] = mapped_column(Text, default="")
    original_salary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    original_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_posting_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    original_url: Mapped[str] = mapped_column(String(1000))
    source_application_url: Mapped[str] = mapped_column(String(1000))
    source_status: Mapped[str] = mapped_column(String(30), default="ACTIVE")
    duplicate_match_score: Mapped[float] = mapped_column(Float, default=1.0)
    first_discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["Job"] = relationship(back_populates="source_records")


class JobVerification(Base):
    __tablename__ = "job_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    verification_status: Mapped[str] = mapped_column(String(30))  # VERIFIED | PARTIALLY_VERIFIED | UNVERIFIED | SUSPICIOUS | EXPIRED | CLOSED
    verification_evidence: Mapped[list] = mapped_column(JSON, default=list)
    official_source_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    risk_indicators: Mapped[list] = mapped_column(JSON, default=list)
    confidence_level: Mapped[str] = mapped_column(String(20), default="MEDIUM")
    explanation: Mapped[str] = mapped_column(Text, default="")
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["Job"] = relationship(back_populates="verifications")


class SalaryRecord(Base):
    __tablename__ = "salary_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    salary_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD")
    salary_period: Mapped[str] = mapped_column(String(20), default="ANNUAL")  # ANNUAL | MONTHLY | HOURLY
    salary_type: Mapped[str] = mapped_column(String(40), default="OFFICIAL_EMPLOYER_DISCLOSED")  # OFFICIAL_EMPLOYER_DISCLOSED | THIRD_PARTY_REPORTED | AI_ESTIMATED
    salary_source: Mapped[str] = mapped_column(String(150))
    normalized_annual_usd_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_annual_usd_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence_level: Mapped[str] = mapped_column(String(20), default="HIGH")
    evidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["Job"] = relationship(back_populates="salary_records")


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_saved_job"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_application"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="SAVED")
    # SAVED | INTERESTED | PLANNED | APPLIED | ASSESSMENT | INTERVIEW | SELECTED | REJECTED | WITHDRAWN | NO_RESPONSE
    application_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    application_source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    application_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    interview_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    interview_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FollowedCompany(Base):
    __tablename__ = "followed_companies"
    __table_args__ = (UniqueConstraint("user_id", "company_id", name="uq_user_follow_company"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    notification_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    followed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedSearch(Base):
    __tablename__ = "saved_searches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    conditions: Mapped[dict] = mapped_column(JSON, default=dict)
    notification_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    notification_type: Mapped[str] = mapped_column(String(50), default="JOB_ALERT")
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    related_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConnectorRegistry(Base):
    __tablename__ = "connector_registry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    provider_name: Mapped[str] = mapped_column(String(120))
    base_url: Mapped[str] = mapped_column(String(500))
    access_method: Mapped[str] = mapped_column(String(40), default="PUBLIC_API")
    supported_scope: Mapped[str] = mapped_column(String(200), default="Global")
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_successful_collection: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_failure: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_fetched: Mapped[int] = mapped_column(Integer, default=0)


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    connector_name: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(30), default="RUNNING")
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)
    created_count: Mapped[int] = mapped_column(Integer, default=0)
    consolidated_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIAnalysis(Base):
    __tablename__ = "ai_analysis"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    analysis_type: Mapped[str] = mapped_column(String(60))
    model_reference: Mapped[str] = mapped_column(String(120), default="rule_based")
    structured_result: Mapped[dict] = mapped_column(JSON, default=dict)
    source_references: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[str] = mapped_column(String(20), default="MEDIUM")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    entity: Mapped[str] = mapped_column(String(100))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
