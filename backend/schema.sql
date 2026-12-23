-- Production PostgreSQL + pgvector schema for Supabase
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

CREATE TABLE IF NOT EXISTS users (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(255) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'USER',
  account_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS companies (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(200) NOT NULL,
  normalized_name VARCHAR(200) UNIQUE NOT NULL,
  official_website VARCHAR(500),
  career_page_url VARCHAR(500),
  industry VARCHAR(120),
  headquarters VARCHAR(200),
  company_size VARCHAR(60),
  description TEXT,
  logo_url VARCHAR(500),
  source_attribution VARCHAR(120) DEFAULT 'Job Listing Metadata',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS jobs (
  id VARCHAR(36) PRIMARY KEY,
  company_id VARCHAR(36) NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  normalized_title VARCHAR(255) NOT NULL,
  title_key VARCHAR(255) NOT NULL,
  country VARCHAR(100) DEFAULT 'Global',
  city VARCHAR(120),
  normalized_location VARCHAR(255) DEFAULT 'Remote / Global',
  job_category VARCHAR(100) DEFAULT 'General',
  employment_type VARCHAR(40) DEFAULT 'FULL_TIME',
  work_arrangement VARCHAR(30) DEFAULT 'REMOTE',
  experience_level VARCHAR(40) DEFAULT 'MID',
  description TEXT DEFAULT '',
  required_skills JSONB DEFAULT '[]'::jsonb,
  language_requirements JSONB DEFAULT '[]'::jsonb,
  visa_sponsorship_status VARCHAR(40) DEFAULT 'NOT_STATED',
  visa_evidence TEXT,
  relocation_status VARCHAR(40) DEFAULT 'NOT_STATED',
  relocation_evidence TEXT,
  international_eligibility VARCHAR(120) DEFAULT 'Not explicitly stated',
  posting_date TIMESTAMPTZ,
  source_updated_at TIMESTAMPTZ,
  availability_status VARCHAR(30) DEFAULT 'ACTIVE',
  primary_application_url VARCHAR(1000) NOT NULL,
  primary_source_name VARCHAR(80) NOT NULL,
  verification_status VARCHAR(30) DEFAULT 'UNVERIFIED',
  embedding vector(384),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jobs_country ON jobs(country);
CREATE INDEX IF NOT EXISTS idx_jobs_category ON jobs(job_category);
CREATE INDEX IF NOT EXISTS idx_jobs_posting_date ON jobs(posting_date DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_verification ON jobs(verification_status);
CREATE INDEX IF NOT EXISTS idx_jobs_title_key ON jobs(title_key);

CREATE TABLE IF NOT EXISTS job_source_records (
  id VARCHAR(36) PRIMARY KEY,
  job_id VARCHAR(36) NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  source_name VARCHAR(80) NOT NULL,
  external_job_id VARCHAR(200) NOT NULL,
  original_title VARCHAR(300) NOT NULL,
  original_description TEXT DEFAULT '',
  original_salary VARCHAR(200),
  original_location VARCHAR(255),
  original_posting_date TIMESTAMPTZ,
  original_url VARCHAR(1000) NOT NULL,
  source_application_url VARCHAR(1000) NOT NULL,
  source_status VARCHAR(30) DEFAULT 'ACTIVE',
  duplicate_match_score DOUBLE PRECISION DEFAULT 1.0,
  first_discovered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(source_name, external_job_id)
);

CREATE TABLE IF NOT EXISTS job_verifications (
  id VARCHAR(36) PRIMARY KEY,
  job_id VARCHAR(36) NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  verification_status VARCHAR(30) NOT NULL,
  verification_evidence JSONB DEFAULT '[]'::jsonb,
  official_source_reference VARCHAR(1000),
  risk_indicators JSONB DEFAULT '[]'::jsonb,
  confidence_level VARCHAR(20) DEFAULT 'MEDIUM',
  explanation TEXT DEFAULT '',
  verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS salary_records (
  id VARCHAR(36) PRIMARY KEY,
  job_id VARCHAR(36) NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  company_id VARCHAR(36) NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  salary_min DOUBLE PRECISION,
  salary_max DOUBLE PRECISION,
  currency VARCHAR(10) DEFAULT 'USD',
  salary_period VARCHAR(20) DEFAULT 'ANNUAL',
  salary_type VARCHAR(40) DEFAULT 'OFFICIAL_EMPLOYER_DISCLOSED',
  salary_source VARCHAR(150) NOT NULL,
  normalized_annual_usd_min DOUBLE PRECISION,
  normalized_annual_usd_max DOUBLE PRECISION,
  raw_text VARCHAR(255),
  confidence_level VARCHAR(20) DEFAULT 'HIGH',
  evidence_note TEXT,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
