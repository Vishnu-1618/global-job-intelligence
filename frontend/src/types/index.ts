export interface SalaryInfo {
  salary_min: number | null;
  salary_max: number | null;
  currency: string;
  salary_period: string;
  salary_type: 'OFFICIAL_EMPLOYER_DISCLOSED' | 'THIRD_PARTY_REPORTED' | 'AI_ESTIMATED';
  salary_source: string;
  normalized_annual_usd_min?: number | null;
  normalized_annual_usd_max?: number | null;
  confidence_level: string;
  evidence_note?: string | null;
  display: string;
}

export interface SourceRecord {
  id: string;
  source_name: string;
  external_job_id: string;
  original_title: string;
  original_salary?: string | null;
  original_location?: string | null;
  original_posting_date?: string | null;
  original_url: string;
  source_application_url: string;
  source_status: string;
  duplicate_match_score: number;
  first_discovered_at?: string | null;
  last_checked_at?: string | null;
}

export interface VerificationInfo {
  status: 'VERIFIED' | 'PARTIALLY_VERIFIED' | 'UNVERIFIED' | 'SUSPICIOUS' | 'EXPIRED' | 'CLOSED';
  evidence: string[];
  risk_indicators: string[];
  confidence_level: string;
  explanation: string;
  verified_at?: string | null;
}

export interface CompatibilityInfo {
  available: boolean;
  score: number | null;
  matched_skills: string[];
  missing_skills: string[];
  explanation: string;
}

export interface Job {
  id: string;
  title: string;
  company_id: string;
  company: string;
  company_logo?: string | null;
  country: string;
  city?: string | null;
  location: string;
  category: string;
  employment_type: string;
  work_arrangement: string;
  experience_level: string;
  experience_label?: string;
  fresher_eligible?: boolean;
  fresher_reason?: string | null;
  skills: string[];
  language_requirements: string[];
  listing_language?: string;
  location_tier?: 'TAMIL_NADU' | 'INDIA' | 'GLOBAL_REMOTE' | 'INTERNATIONAL';
  visa_sponsorship_status: string;
  visa_evidence?: string | null;
  relocation_status: string;
  relocation_evidence?: string | null;
  international_eligibility: string;
  posting_date?: string | null;
  availability_status: string;
  verification_status: string;
  primary_application_url: string;
  primary_source_name: string;
  sources: string[];
  source_count: number;
  salary_display?: string | null;
  salary?: SalaryInfo | null;
  compatibility?: CompatibilityInfo | null;
  summary: string;
  description?: string;
  source_records?: SourceRecord[];
  verification?: VerificationInfo;
}

export interface CompanyItem {
  id: string;
  name: string;
  industry?: string | null;
  official_website?: string | null;
  career_page_url?: string | null;
  logo_url?: string | null;
  active_jobs_count: number;
  source_attribution: string;
}

export interface ApplicationItem {
  id: string;
  job_id: string;
  job_title: string;
  company: string;
  status: string;
  application_date?: string | null;
  application_url?: string | null;
  interview_date?: string | null;
  interview_notes?: string | null;
  follow_up_date?: string | null;
  notes?: string | null;
  updated_at?: string | null;
}

export interface ResumeProfile {
  id: string;
  filename: string;
  file_type: string;
  summary: string;
  explicit_skills: string[];
  inferred_skills: string[];
  structured_profile: {
    word_count: number;
    email_detected?: string | null;
    sections_found: Record<string, boolean>;
    has_metrics?: boolean;
  };
  is_active: boolean;
  uploaded_at: string;
}

export interface DashboardAnalytics {
  totals: {
    total_jobs: number;
    active_jobs: number;
    recent_15d_jobs: number;
    jobs_7d?: number;
    jobs_24h?: number;
    fresher_jobs?: number;
    internships?: number;
    india_jobs?: number;
    tamil_nadu_jobs?: number;
    posting_date_unknown?: number;
    verified_jobs?: number;
    remote_jobs?: number;
    total_companies: number;
    total_source_records: number;
    visa_sponsored_jobs: number;
    jobs_with_salary: number;
  };
  user_stats: {
    saved_jobs: number;
    applications: number;
    interviews: number;
    offers: number;
  };
  by_country: { name: string; count: number }[];
  by_category: { name: string; count: number }[];
  by_source: { name: string; count: number }[];
  by_verification: { name: string; count: number }[];
  by_experience?: { name: string; count: number }[];
  by_employment_type?: { name: string; count: number }[];
}

export interface SourceConnector {
  name: string;
  provider_name: string;
  base_url: string;
  access_method: string;
  supported_scope: string;
  status: string;
  enabled: boolean;
  last_successful_collection?: string | null;
  total_fetched: number;
}
