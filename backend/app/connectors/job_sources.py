"""Legitimate, permitted public job-source connectors (no auth required, no scraping/bypassing).
Sources:
1. Remotive (https://remotive.com/api/remote-jobs)
2. Arbeitnow (https://www.arbeitnow.com/api/job-board-api)
3. Jobicy (https://jobicy.com/api/v2/remote-jobs)
4. The Muse (https://www.themuse.com/api/public/jobs)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.models.entities import (
    CollectionRun,
    Company,
    ConnectorRegistry,
    Job,
    JobSourceRecord,
    JobVerification,
    SalaryRecord,
)
from app.services.intelligence import (
    classify_category,
    classify_experience,
    duplicate_similarity,
    evaluate_fresher_eligibility,
    evaluate_verification,
    extract_international_evidence,
    extract_skills,
    infer_country,
    normalize_key,
    parse_salary,
    strip_html,
)

DEFAULT_CONNECTORS = [
    {
        "name": "Remotive",
        "provider_name": "Remotive Public API",
        "base_url": "https://remotive.com/api/remote-jobs",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global Remote (Tech & Non-Tech)",
    },
    {
        "name": "Arbeitnow",
        "provider_name": "Arbeitnow Job Board API",
        "base_url": "https://www.arbeitnow.com/api/job-board-api",
        "access_method": "PUBLIC_API",
        "supported_scope": "Europe & Global (with Visa metadata)",
    },
    {
        "name": "Jobicy",
        "provider_name": "Jobicy Remote Jobs API",
        "base_url": "https://jobicy.com/api/v2/remote-jobs",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global Remote (with Salary metadata)",
    },
    {
        "name": "Jobicy India",
        "provider_name": "Jobicy India Regional Feed",
        "base_url": "https://jobicy.com/api/v2/remote-jobs?geo=india",
        "access_method": "PUBLIC_API",
        "supported_scope": "India Remote & APAC Eligible",
    },
    {
        "name": "Jobicy Global",
        "provider_name": "Jobicy Multi-Region Feeds",
        "base_url": "https://jobicy.com/api/v2/remote-jobs",
        "access_method": "PUBLIC_API",
        "supported_scope": "USA, UK, Canada, Australia, Singapore, APAC",
    },
    {
        "name": "Himalayas",
        "provider_name": "Himalayas Public Jobs API",
        "base_url": "https://himalayas.app/jobs/api",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global Remote (with Salary & Seniority)",
    },
    {
        "name": "Greenhouse",
        "provider_name": "Official Greenhouse Career Boards (Stripe & GitLab)",
        "base_url": "https://boards-api.greenhouse.io/v1/boards/",
        "access_method": "OFFICIAL_CAREER_API",
        "supported_scope": "India, US, UK, Canada, Australia, Germany, Ireland, Singapore",
    },
    {
        "name": "Greenhouse India",
        "provider_name": "Official Greenhouse India Boards (Okta, MongoDB, Databricks, Twilio, Elastic, Anthropic, Datadog, Coinbase, Figma)",
        "base_url": "https://boards-api.greenhouse.io/v1/boards/",
        "access_method": "OFFICIAL_CAREER_API",
        "supported_scope": "India-Priority Official Employer Openings",
    },
    {
        "name": "Ashby",
        "provider_name": "Official Ashby Career Boards (OpenAI, Ramp, Notion, Perplexity, Cohere, LangChain, Supabase)",
        "base_url": "https://api.ashbyhq.com/posting-api/job-board/",
        "access_method": "OFFICIAL_CAREER_API",
        "supported_scope": "AI, Engineering & Fresher/Intern Openings (Global & India)",
    },
    {
        "name": "Lever",
        "provider_name": "Official Lever Career Boards (Palantir, Zoox)",
        "base_url": "https://api.lever.co/v0/postings/",
        "access_method": "OFFICIAL_CAREER_API",
        "supported_scope": "Software, Data & New-Grad Openings (Global)",
    },
    {
        "name": "SmartRecruiters",
        "provider_name": "Official SmartRecruiters India Boards (Bosch, Eurofins, Sutherland, Freshworks, Western Digital, Continental)",
        "base_url": "https://api.smartrecruiters.com/v1/companies/",
        "access_method": "OFFICIAL_CAREER_API",
        "supported_scope": "India & Tamil Nadu Official Employer Openings (Chennai, Coimbatore, Bengaluru, Pune, Hyderabad)",
    },
    {
        "name": "ApprenticeshipIndia",
        "provider_name": "Official Govt of India NAPS Apprenticeship Portal (IT-ITeS)",
        "base_url": "https://api.apprenticeshipindia.gov.in/opportunities/search",
        "access_method": "PUBLIC_API",
        "supported_scope": "India & Tamil Nadu Official Government Apprenticeships (9,900+ IT-ITeS listings with INR stipends)",
    },
    {
        "name": "RemoteOK",
        "provider_name": "RemoteOK Public JSON API",
        "base_url": "https://remoteok.com/api",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global Remote (Tech, AI, Design, Marketing & Salary metadata)",
    },
    {
        "name": "Working Nomads",
        "provider_name": "Working Nomads Public Jobs API",
        "base_url": "https://www.workingnomads.com/api/exposed_jobs/",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global Remote (Tech & Non-Tech)",
    },
    {
        "name": "Adzuna",
        "provider_name": "Adzuna Official Jobs API (requires ADZUNA_APP_ID / ADZUNA_APP_KEY)",
        "base_url": "https://api.adzuna.com/v1/api/jobs/",
        "access_method": "AUTHORIZED_API",
        "supported_scope": "India, US, UK, Canada, Australia, Germany, Singapore (ready adapter)",
        "default_status": "AUTH_REQUIRED",
        "default_enabled": False,
    },
    {
        "name": "JSearch",
        "provider_name": "JSearch / RapidAPI Aggregator (requires RAPIDAPI_KEY)",
        "base_url": "https://jsearch.p.rapidapi.com/search",
        "access_method": "AUTHORIZED_API",
        "supported_scope": "LinkedIn/Indeed/Glassdoor authorized feed (ready adapter)",
        "default_status": "AUTH_REQUIRED",
        "default_enabled": False,
    },
    {
        "name": "The Muse",
        "provider_name": "The Muse Public API",
        "base_url": "https://www.themuse.com/api/public/jobs",
        "access_method": "PUBLIC_API",
        "supported_scope": "Global / US (Tech, Business & Admin)",
    },
]


def _parse_dt(val) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, (int, float)):
        try:
            return datetime.fromtimestamp(val, tz=timezone.utc)
        except Exception:
            return None
    s = str(val).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def ensure_connectors_seeded(db: Session) -> None:
    for meta in DEFAULT_CONNECTORS:
        existing = db.query(ConnectorRegistry).filter_by(name=meta["name"]).first()
        if not existing:
            clean = {k: v for k, v in meta.items() if k not in {"default_status", "default_enabled"}}
            db.add(ConnectorRegistry(
                **clean,
                status=meta.get("default_status", "ACTIVE"),
                enabled=meta.get("default_enabled", True),
            ))
    db.commit()


async def fetch_remotive(limit: int = 40) -> list[dict]:
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get(f"https://remotive.com/api/remote-jobs?limit={limit}")
        r.raise_for_status()
        items = r.json().get("jobs", [])[:limit]
        out = []
        for it in items:
            out.append({
                "source_name": "Remotive",
                "external_job_id": str(it.get("id")),
                "title": it.get("title") or "Untitled Role",
                "company": it.get("company_name") or "Unknown",
                "company_logo": it.get("company_logo"),
                "location": it.get("candidate_required_location") or "Worldwide Remote",
                "remote": True,
                "employment_type": (it.get("job_type") or "FULL_TIME").upper().replace("-", "_"),
                "raw_category": it.get("category") or "",
                "description": it.get("description") or "",
                "raw_salary": it.get("salary") or None,
                "url": it.get("url") or "",
                "posted_at": _parse_dt(it.get("publication_date")),
                "explicit_visa": None,
            })
        return out


async def fetch_arbeitnow(limit: int = 80) -> list[dict]:
    out: list[dict] = []
    max_pages = max(1, min(3, (limit + 49) // 50))
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for page in range(1, max_pages + 1):
            if len(out) >= limit:
                break
            r = await client.get(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
            r.raise_for_status()
            items = r.json().get("data", [])
            if not items:
                break
            for it in items:
                if len(out) >= limit:
                    break
                out.append({
                    "source_name": "Arbeitnow",
                    "external_job_id": str(it.get("slug") or it.get("url")),
                    "title": it.get("title") or "Untitled Role",
                    "company": it.get("company_name") or "Unknown",
                    "company_logo": None,
                    "location": it.get("location") or ("Remote" if it.get("remote") else "Europe"),
                    "remote": bool(it.get("remote")),
                    "employment_type": "FULL_TIME",
                    "raw_category": ", ".join(it.get("tags", [])[:2]) if isinstance(it.get("tags"), list) else "",
                    "description": it.get("description") or "",
                    "raw_salary": None,
                    "url": it.get("url") or "",
                    "posted_at": _parse_dt(it.get("created_at")),
                    "explicit_visa": it.get("visa_sponsorship") if isinstance(it.get("visa_sponsorship"), bool) else None,
                })
    return out[:limit]


async def fetch_jobicy(limit: int = 40, geo: Optional[str] = None, source_label: str = "Jobicy") -> list[dict]:
    url = f"https://jobicy.com/api/v2/remote-jobs?count={limit}" + (f"&geo={geo}" if geo else "")
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get(url)
        r.raise_for_status()
        items = r.json().get("jobs", [])[:limit]
        out = []
        for it in items:
            smin = it.get("annualSalaryMin")
            smax = it.get("annualSalaryMax")
            curr = it.get("salaryCurrency") or "USD"
            raw_sal = f"{curr} {smin}-{smax}/yr" if (smin or smax) else None
            out.append({
                "source_name": source_label,
                "external_job_id": f"{geo or 'global'}:{it.get('id') or it.get('url')}",
                "title": it.get("jobTitle") or "Untitled Role",
                "company": it.get("companyName") or "Unknown",
                "company_logo": it.get("companyLogo"),
                "location": it.get("jobGeo") or ("India" if geo == "india" else "Remote / Worldwide"),
                "remote": True,
                "employment_type": (it.get("jobType", ["FULL_TIME"])[0] if isinstance(it.get("jobType"), list) and it.get("jobType") else "FULL_TIME").upper().replace("-", "_"),
                "raw_category": ", ".join(it.get("jobIndustry", [])[:2]) if isinstance(it.get("jobIndustry"), list) else "",
                "description": it.get("jobDescription") or it.get("jobExcerpt") or "",
                "raw_salary": raw_sal,
                "salary_min": float(smin) if smin else None,
                "salary_max": float(smax) if smax else None,
                "salary_currency": curr,
                "url": it.get("url") or "",
                "posted_at": _parse_dt(it.get("pubDate")),
                "explicit_visa": None,
            })
        return out


async def fetch_jobicy_india(limit: int = 35) -> list[dict]:
    return await fetch_jobicy(limit=limit, geo="india", source_label="Jobicy India")


async def fetch_jobicy_global(limit: int = 30) -> list[dict]:
    per = max(5, min(15, limit // 4))
    out: list[dict] = []
    for geo in ("uk", "canada", "australia", "singapore"):
        try:
            out.extend(await fetch_jobicy(limit=per, geo=geo, source_label="Jobicy Global"))
        except Exception:
            continue
    return out[:limit]


async def fetch_himalayas(limit: int = 30) -> list[dict]:
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get(f"https://himalayas.app/jobs/api?limit={limit}")
        r.raise_for_status()
        items = r.json().get("jobs", [])[:limit]
        out = []
        for it in items:
            locs = it.get("locationRestrictions") or []
            loc_str = ", ".join(locs[:3]) if isinstance(locs, list) and locs else "Worldwide Remote"
            smin = it.get("minSalary")
            smax = it.get("maxSalary")
            curr = it.get("currency") or "USD"
            period_label = "hr" if (smax and float(smax) < 300) else ("mo" if (smax and float(smax) < 15000) else "yr")
            raw_sal = f"{curr} {smin}-{smax}/{period_label}" if (smin or smax) else None
            out.append({
                "source_name": "Himalayas",
                "external_job_id": str(it.get("guid") or it.get("applicationLink") or it.get("title")),
                "title": it.get("title") or "Untitled Role",
                "company": it.get("companyName") or "Unknown",
                "company_logo": it.get("companyLogo"),
                "location": loc_str,
                "remote": True,
                "employment_type": (it.get("employmentType") or "FULL_TIME").upper().replace("-", "_").replace(" ", "_"),
                "raw_category": ", ".join(it.get("categories", [])[:2]) if isinstance(it.get("categories"), list) else "",
                "description": it.get("description") or it.get("excerpt") or "",
                "raw_salary": raw_sal,
                "salary_min": float(smin) if smin else None,
                "salary_max": float(smax) if smax else None,
                "salary_currency": curr,
                "url": it.get("applicationLink") or "",
                "posted_at": _parse_dt(it.get("pubDate")),
                "explicit_visa": None,
            })
        return out


FRESHER_TITLE_RE = None


def _is_fresher_candidate_title(title: str, location: str = "") -> bool:
    import re
    global FRESHER_TITLE_RE
    if FRESHER_TITLE_RE is None:
        FRESHER_TITLE_RE = re.compile(
            r"\b(intern|internship|co-op|co op|new grad|new college grad|university grad|"
            r"graduate|trainee|fresher|apprentice|apprenticeship|campus|early career|"
            r"emerging talent|entry[\s-]level|junior|jr\.?|student|werkstudent|summer analyst)\b",
            re.IGNORECASE,
        )
    return bool(FRESHER_TITLE_RE.search(title or ""))


async def fetch_greenhouse(limit: int = 180) -> list[dict]:
    """Official public Greenhouse career boards — scans FULL boards strictly for fresher/intern/new-grad roles."""
    boards = [
        ("rubrik", "Rubrik"), ("sigmoid", "Sigmoid"),
        ("stripe", "Stripe"), ("robinhood", "Robinhood"), ("databricks", "Databricks"),
        ("pinterest", "Pinterest"), ("lyft", "Lyft"), ("coinbase", "Coinbase"),
        ("airbnb", "Airbnb"), ("cloudflare", "Cloudflare"), ("mongodb", "MongoDB"),
        ("figma", "Figma"), ("duolingo", "Duolingo"), ("datadog", "Datadog"),
        ("scaleai", "Scale AI"), ("asana", "Asana"), ("instacart", "Instacart"),
        ("gitlab", "GitLab"), ("okta", "Okta"), ("twilio", "Twilio"),
        ("elastic", "Elastic"), ("anthropic", "Anthropic"),
    ]
    out: list[dict] = []
    async with httpx.AsyncClient(timeout=12, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for slug, comp_name in boards:
            if len(out) >= limit:
                break
            try:
                r = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
                if r.status_code != 200:
                    continue
                jobs = r.json().get("jobs", [])
                for it in jobs:
                    if len(out) >= limit:
                        break
                    title = it.get("title") or ""
                    if not _is_fresher_candidate_title(title):
                        continue
                    loc_name = (it.get("location") or {}).get("name") or "Global"
                    out.append({
                        "source_name": "Greenhouse",
                        "external_job_id": f"{slug}:{it.get('id')}",
                        "title": title,
                        "company": comp_name,
                        "company_logo": None,
                        "location": loc_name,
                        "remote": "remote" in loc_name.lower(),
                        "employment_type": "INTERNSHIP" if "intern" in title.lower() else "FULL_TIME",
                        "raw_category": ", ".join(d.get("name", "") for d in (it.get("departments") or [])[:2] if isinstance(d, dict)),
                        "description": f"Official {comp_name} fresher/early-career opening ({loc_name}). View full qualifications and apply directly on {comp_name}'s official Greenhouse career page.",
                        "raw_salary": None,
                        "url": it.get("absolute_url") or "",
                        "posted_at": _parse_dt(it.get("updated_at")),
                        "explicit_visa": None,
                    })
            except Exception:
                continue
    return out[:limit]


async def fetch_themuse(limit: int = 20) -> list[dict]:
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get("https://www.themuse.com/api/public/jobs?page=1")
        r.raise_for_status()
        items = r.json().get("results", [])[:limit]
        out = []
        for it in items:
            locs = [l.get("name", "") for l in it.get("locations", []) if isinstance(l, dict)]
            cats = [c.get("name", "") for c in it.get("categories", []) if isinstance(c, dict)]
            loc_str = ", ".join(locs[:2]) if locs else "Global"
            comp = it.get("company", {}) if isinstance(it.get("company"), dict) else {}
            url = (it.get("refs") or {}).get("landing_page", "")
            out.append({
                "source_name": "The Muse",
                "external_job_id": str(it.get("id") or url),
                "title": it.get("name") or "Untitled Role",
                "company": comp.get("name") or "Unknown",
                "company_logo": None,
                "location": loc_str,
                "remote": "remote" in loc_str.lower() or "flexible" in loc_str.lower(),
                "employment_type": "FULL_TIME",
                "raw_category": ", ".join(cats[:2]),
                "description": it.get("contents") or "",
                "raw_salary": None,
                "url": url,
                "posted_at": _parse_dt(it.get("publication_date")),
                "explicit_visa": None,
            })
        return out


async def fetch_greenhouse_india(limit: int = 50) -> list[dict]:
    """Official public Greenhouse career boards filtered strictly to India/Tamil Nadu openings."""
    boards = [
        ("rubrik", "Rubrik"),
        ("sigmoid", "Sigmoid"),
        ("okta", "Okta"),
        ("mongodb", "MongoDB"),
        ("databricks", "Databricks"),
        ("twilio", "Twilio"),
        ("elastic", "Elastic"),
        ("anthropic", "Anthropic"),
        ("datadog", "Datadog"),
        ("coinbase", "Coinbase"),
        ("figma", "Figma"),
    ]
    india_tokens = (
        "india", "bengaluru", "bangalore", "chennai", "coimbatore", "madurai",
        "hyderabad", "mumbai", "pune", "delhi", "noida", "gurgaon", "gurugram",
        "kochi", "kolkata", "ahmedabad", "tamil nadu",
    )
    out: list[dict] = []
    per_board = max(5, limit // 5)
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for slug, comp_name in boards:
            if len(out) >= limit:
                break
            try:
                r = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
                if r.status_code != 200:
                    continue
                jobs = r.json().get("jobs", [])
                in_jobs = [
                    j for j in jobs
                    if any(k in ((j.get("location") or {}).get("name") or "").lower() for k in india_tokens)
                    and _is_fresher_candidate_title(j.get("title") or "")
                ][:per_board]
                for it in in_jobs:
                    if len(out) >= limit:
                        break
                    loc_name = (it.get("location") or {}).get("name") or "India"
                    out.append({
                        "source_name": "Greenhouse India",
                        "external_job_id": f"{slug}:{it.get('id')}",
                        "title": it.get("title") or "Untitled Role",
                        "company": comp_name,
                        "company_logo": None,
                        "location": loc_name,
                        "remote": "remote" in loc_name.lower(),
                        "employment_type": "FULL_TIME",
                        "raw_category": ", ".join(d.get("name", "") for d in (it.get("departments") or [])[:2] if isinstance(d, dict)),
                        "description": f"Official {comp_name} India career opening ({loc_name}). Review full responsibilities, qualifications, and submit directly on {comp_name}'s official Greenhouse career page.",
                        "raw_salary": None,
                        "url": it.get("absolute_url") or "",
                        "posted_at": _parse_dt(it.get("updated_at")),
                        "explicit_visa": None,
                    })
            except Exception:
                continue
    return out[:limit]


async def fetch_ashby(limit: int = 50) -> list[dict]:
    """Official public Ashby ATS boards (AI & high-growth companies), prioritizing India + Fresher/Intern roles."""
    boards = [
        ("openai", "OpenAI"),
        ("ramp", "Ramp"),
        ("notion", "Notion"),
        ("perplexity", "Perplexity"),
        ("cohere", "Cohere"),
        ("langchain", "LangChain"),
        ("supabase", "Supabase"),
    ]
    out: list[dict] = []
    per_board = max(5, limit // 4)
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for slug, comp_name in boards:
            if len(out) >= limit:
                break
            try:
                r = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
                if r.status_code != 200:
                    continue
                jobs = r.json().get("jobs", [])
                for it in jobs:
                    if len(out) >= limit:
                        break
                    title = it.get("title") or ""
                    if not _is_fresher_candidate_title(title):
                        continue
                    loc_name = it.get("location") or ("Remote" if it.get("isRemote") else "Global")
                    url = it.get("jobUrl") or it.get("applyUrl") or ""
                    out.append({
                        "source_name": "Ashby",
                        "external_job_id": f"{slug}:{it.get('id') or url}",
                        "title": title,
                        "company": comp_name,
                        "company_logo": None,
                        "location": loc_name,
                        "remote": bool(it.get("isRemote")) or "remote" in loc_name.lower(),
                        "employment_type": "INTERNSHIP" if "intern" in title.lower() else (it.get("employmentType") or "FULL_TIME").upper().replace(" ", "_"),
                        "raw_category": it.get("department") or it.get("team") or "",
                        "description": (it.get("descriptionPlain") or f"Official {comp_name} early-career opening ({loc_name}).")[:4000],
                        "raw_salary": None,
                        "url": url,
                        "posted_at": _parse_dt(it.get("publishedAt")),
                        "explicit_visa": None,
                    })
            except Exception:
                continue
    return out[:limit]


async def fetch_lever(limit: int = 80) -> list[dict]:
    """Official public Lever ATS boards, prioritizing India-first + Intern/New-Grad/Entry roles."""
    boards = [
        ("paytm", "Paytm"),
        ("zeta", "Zeta"),
        ("fampay", "FamPay"),
        ("palantir", "Palantir"),
        ("zoox", "Zoox"),
    ]
    out: list[dict] = []
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for slug, comp_name in boards:
            if len(out) >= limit:
                break
            try:
                r = await client.get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
                if r.status_code != 200 or not isinstance(r.json(), list):
                    continue
                jobs = r.json()
                for it in jobs:
                    if len(out) >= limit:
                        break
                    title = it.get("text") or ""
                    if not _is_fresher_candidate_title(title):
                        continue
                    cats = it.get("categories") or {}
                    loc_name = cats.get("location") or "Global"
                    url = it.get("hostedUrl") or it.get("applyUrl") or ""
                    out.append({
                        "source_name": "Lever",
                        "external_job_id": f"{slug}:{it.get('id') or url}",
                        "title": title,
                        "company": comp_name,
                        "company_logo": None,
                        "location": loc_name,
                        "remote": "remote" in loc_name.lower() or str(it.get("workplaceType", "")).lower() == "remote",
                        "employment_type": "INTERNSHIP" if "intern" in title.lower() else (cats.get("commitment") or "FULL_TIME").upper().replace("-", "_").replace(" ", "_"),
                        "raw_category": cats.get("team") or cats.get("department") or "",
                        "description": (it.get("descriptionPlain") or f"Official {comp_name} early-career opening ({loc_name}).")[:4000],
                        "raw_salary": None,
                        "url": url,
                        "posted_at": _parse_dt((it.get("createdAt") or 0) / 1000) if it.get("createdAt") else None,
                        "explicit_visa": None,
                    })
            except Exception:
                continue
    return out[:limit]


async def fetch_smartrecruiters(limit: int = 80) -> list[dict]:
    """Official public SmartRecruiters India API (BoschGroup, Eurofins, Sutherland, Freshworks, WesternDigital, Continental).
    Prioritizes Tamil Nadu (Chennai, Coimbatore, Madurai) + Fresher/Intern/Graduate roles first.
    """
    boards = [
        ("BoschGroup", "Bosch"),
        ("Eurofins", "Eurofins"),
        ("Sutherland", "Sutherland"),
        ("Freshworks", "Freshworks"),
        ("WesternDigital", "Western Digital"),
        ("Continental", "Continental"),
    ]
    tn_tokens = ("chennai", "coimbatore", "madurai", "tamil nadu", "trichy", "salem")
    fresher_tokens = ("intern", "trainee", "graduate", "fresher", "junior", "entry", "associate", "0-1", "campus")
    out: list[dict] = []
    per_board = max(10, limit // 2)
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for slug, comp_name in boards:
            if len(out) >= limit:
                break
            try:
                r = await client.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?country=in&limit=100")
                if r.status_code != 200:
                    continue
                jobs = r.json().get("content", [])
                jobs = [
                    j for j in jobs
                    if _is_fresher_candidate_title(str(j.get("name", "")))
                    or "entry" in str((j.get("experienceLevel") or {}).get("label", "")).lower()
                    or "intern" in str((j.get("typeOfEmployment") or {}).get("label", "")).lower()
                ]
                jobs.sort(
                    key=lambda j: 1 if any(k in str((j.get("location") or {}).get("city", "")).lower() for k in tn_tokens) else 0,
                    reverse=True,
                )
                for it in jobs[:per_board]:
                    if len(out) >= limit:
                        break
                    loc = it.get("location") or {}
                    city = loc.get("city") or ""
                    region = loc.get("region") or ""
                    loc_name = ", ".join(p for p in [city, region, "India"] if p) or "India"
                    jid = str(it.get("id") or "")
                    ref = it.get("ref") or ""
                    public_url = f"https://jobs.smartrecruiters.com/{slug}/{jid}" if jid else ref
                    exp_label = (it.get("experienceLevel") or {}).get("label") or ""
                    emp_type = ((it.get("typeOfEmployment") or {}).get("label") or "FULL_TIME").upper().replace(" ", "_").replace("-", "_")
                    dept = (it.get("department") or {}).get("label") or ""
                    full_desc = ""
                    if jid:
                        try:
                            dr = await client.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{jid}")
                            if dr.status_code == 200:
                                secs = (dr.json().get("jobAd") or {}).get("sections") or {}
                                joined = "\n\n".join(
                                    (v.get("text") or "") for v in secs.values() if isinstance(v, dict) and v.get("text")
                                )
                                full_desc = strip_html(joined)[:4000]
                        except Exception:
                            full_desc = ""
                    out.append({
                        "source_name": "SmartRecruiters",
                        "external_job_id": f"{slug}:{jid}",
                        "title": it.get("name") or "Untitled Role",
                        "company": comp_name,
                        "company_logo": None,
                        "location": loc_name,
                        "remote": bool(loc.get("remote")),
                        "employment_type": emp_type,
                        "raw_category": dept,
                        "description": full_desc or f"Official {comp_name} India career opening in {loc_name}. Experience level: {exp_label or 'See official posting'}. Apply directly on {comp_name}'s official SmartRecruiters career portal.",
                        "raw_salary": None,
                        "url": public_url,
                        "posted_at": _parse_dt(it.get("releasedDate")),
                        "explicit_visa": None,
                    })
            except Exception:
                continue
    return out[:limit]


async def fetch_adzuna_adapter(limit: int = 25) -> list[dict]:
    """Ready-to-activate Adzuna official API adapter (requires ADZUNA_APP_ID & ADZUNA_APP_KEY)."""
    from app.core.config import get_settings
    s = get_settings()
    if not s.ADZUNA_APP_ID or not s.ADZUNA_APP_KEY:
        return []
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"https://api.adzuna.com/v1/api/jobs/in/search/1",
            params={"app_id": s.ADZUNA_APP_ID, "app_key": s.ADZUNA_APP_KEY, "results_per_page": min(limit, 50)},
        )
        r.raise_for_status()
        out = []
        for it in r.json().get("results", [])[:limit]:
            loc_name = (it.get("location") or {}).get("display_name") or "India"
            smin, smax = it.get("salary_min"), it.get("salary_max")
            out.append({
                "source_name": "Adzuna",
                "external_job_id": str(it.get("id")),
                "title": it.get("title") or "Untitled Role",
                "company": (it.get("company") or {}).get("display_name") or "Unknown",
                "location": loc_name,
                "remote": "remote" in loc_name.lower(),
                "employment_type": (it.get("contract_time") or "FULL_TIME").upper(),
                "raw_category": (it.get("category") or {}).get("label") or "",
                "description": it.get("description") or "",
                "raw_salary": f"INR {smin}-{smax}/yr" if (smin or smax) else None,
                "salary_min": float(smin) if smin else None,
                "salary_max": float(smax) if smax else None,
                "salary_currency": "INR",
                "url": it.get("redirect_url") or "",
                "posted_at": _parse_dt(it.get("created")),
            })
        return out


async def fetch_remoteok(limit: int = 50) -> list[dict]:
    """RemoteOK public JSON API (attribution preserved via direct listing URL)."""
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get("https://remoteok.com/api")
        r.raise_for_status()
        data = r.json()
        items = [it for it in data if isinstance(it, dict) and it.get("position") and it.get("url")][:limit]
        out = []
        for it in items:
            smin = it.get("salary_min") or None
            smax = it.get("salary_max") or None
            raw_sal = f"USD {smin}-{smax}/yr" if (smin and smax and (float(smin) > 0 or float(smax) > 0)) else None
            tags = it.get("tags") or []
            out.append({
                "source_name": "RemoteOK",
                "external_job_id": str(it.get("id") or it.get("url")),
                "title": it.get("position") or "Untitled Role",
                "company": it.get("company") or "Unknown",
                "company_logo": it.get("company_logo") or None,
                "location": it.get("location") or "Worldwide Remote",
                "remote": True,
                "employment_type": "FULL_TIME",
                "raw_category": ", ".join(tags[:3]) if isinstance(tags, list) else "",
                "description": it.get("description") or "",
                "raw_salary": raw_sal,
                "salary_min": float(smin) if smin and float(smin) > 0 else None,
                "salary_max": float(smax) if smax and float(smax) > 0 else None,
                "salary_currency": "USD",
                "url": it.get("url") or "",
                "posted_at": _parse_dt(it.get("date") or it.get("epoch")),
                "explicit_visa": None,
            })
        return out


async def fetch_workingnomads(limit: int = 40) -> list[dict]:
    """Working Nomads public JSON API."""
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        r = await client.get("https://www.workingnomads.com/api/exposed_jobs/")
        r.raise_for_status()
        items = r.json()[:limit] if isinstance(r.json(), list) else []
        out = []
        for it in items:
            if not isinstance(it, dict) or not it.get("url"):
                continue
            out.append({
                "source_name": "Working Nomads",
                "external_job_id": str(it.get("url")),
                "title": it.get("title") or "Untitled Role",
                "company": it.get("company_name") or "Unknown",
                "company_logo": None,
                "location": it.get("location") or "Worldwide Remote",
                "remote": True,
                "employment_type": "FULL_TIME",
                "raw_category": it.get("category_name") or "",
                "description": it.get("description") or "",
                "raw_salary": None,
                "url": it.get("url") or "",
                "posted_at": _parse_dt(it.get("pub_date")),
                "explicit_visa": None,
            })
        return out


async def fetch_apprenticeship_india(limit: int = 80) -> list[dict]:
    """Official Government of India NAPS Apprenticeship Portal (IT-ITeS sector: 5c4065aec8eeab70b57e8495).
    Returns real, fresh Indian & Tamil Nadu apprenticeship/fresher opportunities with verified INR stipends.
    """
    it_sector = "5c4065aec8eeab70b57e8495"
    pages = max(1, min(3, (limit + 49) // 50))
    tn_tokens = ("tamil nadu", "chennai", "coimbatore", "madurai", "trichy", "tiruchirappalli", "salem", "hosur", "krishnagiri", "erode", "vellore", "tirunelveli")
    out: list[dict] = []
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "GlobalJobIntelligence/1.0"}) as client:
        for page in range(1, pages + 1):
            if len(out) >= limit:
                break
            r = await client.get(
                "https://api.apprenticeshipindia.gov.in/opportunities/search",
                params={"page": page, "page_size": 50, "sector_id": it_sector},
            )
            if r.status_code != 200:
                break
            items = r.json().get("data", [])
            if not items:
                break
            # Sort Tamil Nadu listings first within each page
            items.sort(
                key=lambda it: 1 if any(k in str(it.get("locations") or "").lower() for k in tn_tokens) else 0,
                reverse=True,
            )
            for it in items:
                if len(out) >= limit:
                    break
                oid = str(it.get("id") or "").strip()
                title = (it.get("name") or "").strip()
                if not oid or not title:
                    continue
                est = it.get("establishment") or {}
                comp = (est.get("establishment_name") or "Registered Indian Employer").strip()
                loc_obj = ((it.get("locations") or [{}])[0] or {}).get("address") or {}
                city = (loc_obj.get("city") or loc_obj.get("district_name") or "").strip()
                state = (loc_obj.get("state_name") or "").strip()
                loc_str = ", ".join(p for p in [city, state, "India"] if p) or "India"
                smin = it.get("stipend_from")
                smax = it.get("stipend_upto")
                raw_sal = f"INR {smin}-{smax}/mo" if (smin or smax) else None
                created_raw = (it.get("created_at") or {}).get("date") if isinstance(it.get("created_at"), dict) else it.get("created_at")
                course = (it.get("course") or {}).get("name") or title
                sector_nm = ((it.get("course") or {}).get("sector") or {}).get("name") or "IT-ITeS"
                desc = (
                    f"Official Government of India NAPS Apprenticeship opportunity (fresher/trainee eligible, no prior experience required). "
                    f"Employer: {comp}. Location: {loc_str}. Sector: {sector_nm}. Course/Track: {course}. "
                    + (f"Monthly stipend: INR {smin}–{smax}/mo. " if (smin or smax) else "")
                    + "Apply directly on the official Ministry of Skill Development & Entrepreneurship ApprenticeshipIndia portal."
                )
                out.append({
                    "source_name": "ApprenticeshipIndia",
                    "external_job_id": oid,
                    "title": f"{title} (Apprentice)" if "apprentice" not in title.lower() and "trainee" not in title.lower() else title,
                    "company": comp,
                    "company_logo": None,
                    "location": loc_str,
                    "remote": False,
                    "employment_type": "APPRENTICESHIP",
                    "raw_category": sector_nm,
                    "description": desc,
                    "raw_salary": raw_sal,
                    "salary_min": float(smin) if smin else None,
                    "salary_max": float(smax) if smax else None,
                    "salary_currency": "INR",
                    "url": f"https://www.apprenticeshipindia.gov.in/apprenticeship/opportunity-view/{oid}",
                    "posted_at": _parse_dt(created_raw),
                    "explicit_visa": None,
                })
    return out[:limit]


FETCHERS = {
    "Remotive": fetch_remotive,
    "Arbeitnow": fetch_arbeitnow,
    "Jobicy": fetch_jobicy,
    "Jobicy India": fetch_jobicy_india,
    "Jobicy Global": fetch_jobicy_global,
    "Himalayas": fetch_himalayas,
    "Greenhouse": fetch_greenhouse,
    "Greenhouse India": fetch_greenhouse_india,
    "Ashby": fetch_ashby,
    "Lever": fetch_lever,
    "SmartRecruiters": fetch_smartrecruiters,
    "ApprenticeshipIndia": fetch_apprenticeship_india,
    "RemoteOK": fetch_remoteok,
    "Working Nomads": fetch_workingnomads,
    "Adzuna": fetch_adzuna_adapter,
    "The Muse": fetch_themuse,
}


def upsert_raw_listing(db: Session, raw: dict) -> str:
    """STRICT FRESHER-ONLY PRE-INSERTION PIPELINE.
    Rejects experienced/ambiguous jobs BEFORE writing to jobs, companies, or source_records.
    Returns: 'created' | 'consolidated' | 'updated' | 'rejected_experienced' | 'rejected_unclear'
    """
    source_name = raw["source_name"]
    ext_id = raw["external_job_id"]
    now = datetime.now(timezone.utc)

    clean_desc = strip_html(raw.get("description"))
    title = (raw.get("title") or "Untitled Role").strip()
    emp_type = (raw.get("employment_type") or "FULL_TIME").upper()

    # MANDATORY PRE-INSERTION ELIGIBILITY GATE
    accepted, elig_category, _elig_reason = evaluate_fresher_eligibility(title, clean_desc, emp_type)
    if not accepted:
        return "rejected_unclear" if elig_category == "ELIGIBILITY_UNCLEAR" else "rejected_experienced"

    existing_src = db.query(JobSourceRecord).filter_by(source_name=source_name, external_job_id=ext_id).first()
    if existing_src:
        existing_src.last_checked_at = now
        return "updated"

    comp_name = (raw.get("company") or "Unknown").strip()
    comp_key = normalize_key(comp_name) or "unknown"
    company = db.query(Company).filter_by(normalized_name=comp_key).first()
    if not company:
        company = Company(
            name=comp_name,
            normalized_name=comp_key,
            industry=raw.get("raw_category") or None,
            logo_url=raw.get("company_logo"),
            source_attribution=f"Discovered via {source_name}",
        )
        db.add(company)
        db.flush()

    title_key = normalize_key(title)
    loc = (raw.get("location") or "Remote / Global").strip()
    country, city = infer_country(loc, bool(raw.get("remote")))

    # Multi-signal duplicate candidate check within same company
    candidates = db.query(Job).filter(Job.company_id == company.id).limit(25).all()
    matched_job: Optional[Job] = None
    best_score = 0.0
    for cand in candidates:
        sc = duplicate_similarity(title, loc, clean_desc, cand.normalized_title, cand.normalized_location, cand.description)
        if sc >= 0.80 and sc > best_score:
            best_score = sc
            matched_job = cand

    posted_at = raw.get("posted_at")
    if matched_job:
        db.add(JobSourceRecord(
            job_id=matched_job.id,
            source_name=source_name,
            external_job_id=ext_id,
            original_title=title[:300],
            original_description=clean_desc[:12000],
            original_salary=raw.get("raw_salary"),
            original_location=loc[:255],
            original_posting_date=posted_at,
            original_url=raw.get("url") or "",
            source_application_url=raw.get("url") or "",
            duplicate_match_score=best_score,
            last_checked_at=now,
        ))
        return "consolidated"

    intel_intl = extract_international_evidence(clean_desc, raw.get("explicit_visa"), loc)
    verif = evaluate_verification(title, clean_desc, comp_name, source_name, raw.get("url") or "", posted_at)
    skills = extract_skills(f"{title}\n{clean_desc}")
    category = classify_category(title, raw.get("raw_category") or "")
    exp = elig_category
    work_mode = "REMOTE" if raw.get("remote") or "remote" in loc.lower() else ("HYBRID" if "hybrid" in loc.lower() else "ONSITE")

    job = Job(
        company_id=company.id,
        normalized_title=title[:255],
        title_key=title_key[:255],
        country=country[:100],
        city=city[:120] if city else None,
        normalized_location=loc[:255],
        job_category=category[:100],
        employment_type=(raw.get("employment_type") or "FULL_TIME")[:40],
        work_arrangement=work_mode,
        experience_level=exp,
        description=clean_desc[:12000],
        required_skills=skills,
        language_requirements=intel_intl["language_requirements"],
        visa_sponsorship_status=intel_intl["visa_sponsorship_status"],
        visa_evidence=intel_intl["visa_evidence"],
        relocation_status=intel_intl["relocation_status"],
        relocation_evidence=intel_intl["relocation_evidence"],
        international_eligibility=intel_intl["international_eligibility"],
        posting_date=posted_at,
        availability_status="EXPIRED" if verif["verification_status"] == "EXPIRED" else "ACTIVE",
        primary_application_url=raw.get("url") or "",
        primary_source_name=source_name,
        verification_status=verif["verification_status"],
    )
    db.add(job)
    db.flush()

    db.add(JobSourceRecord(
        job_id=job.id,
        source_name=source_name,
        external_job_id=ext_id,
        original_title=title[:300],
        original_description=clean_desc[:12000],
        original_salary=raw.get("raw_salary"),
        original_location=loc[:255],
        original_posting_date=posted_at,
        original_url=raw.get("url") or "",
        source_application_url=raw.get("url") or "",
        duplicate_match_score=1.0,
        last_checked_at=now,
    ))

    db.add(JobVerification(
        job_id=job.id,
        verification_status=verif["verification_status"],
        verification_evidence=verif["verification_evidence"],
        official_source_reference=verif["official_source_reference"],
        risk_indicators=verif["risk_indicators"],
        confidence_level=verif["confidence_level"],
        explanation=verif["explanation"],
    ))

    sal = parse_salary(
        raw.get("raw_salary"),
        raw.get("salary_min"),
        raw.get("salary_max"),
        raw.get("salary_currency"),
    )
    if sal:
        db.add(SalaryRecord(
            job_id=job.id,
            company_id=company.id,
            salary_source=source_name,
            **sal,
        ))
    return "created"


async def sync_all_sources(db: Session, limit_per_source: int = 35, only_source: Optional[str] = None) -> list[dict]:
    """Run enabled connectors (or a single connector) with fault isolation."""
    ensure_connectors_seeded(db)
    q = db.query(ConnectorRegistry).filter_by(enabled=True)
    if only_source:
        q = q.filter(ConnectorRegistry.name.ilike(only_source.strip()))
    connectors = q.all()
    results = []
    for conn in connectors:
        fetcher = FETCHERS.get(conn.name)
        if not fetcher:
            continue
        run = CollectionRun(connector_name=conn.name, status="RUNNING")
        db.add(run)
        db.commit()
        try:
            items = await fetcher(limit=limit_per_source)
            created = consolidated = rejected_exp = rejected_unclear = 0
            for raw in items:
                if not raw.get("url"):
                    continue
                outcome = upsert_raw_listing(db, raw)
                if outcome == "created":
                    created += 1
                elif outcome == "consolidated":
                    consolidated += 1
                elif outcome == "rejected_experienced":
                    rejected_exp += 1
                elif outcome == "rejected_unclear":
                    rejected_unclear += 1
            now = datetime.now(timezone.utc)
            run.status = "COMPLETED"
            run.fetched_count = len(items)
            run.created_count = created
            run.consolidated_count = consolidated
            run.error_message = f"Rejected experienced={rejected_exp}, unclear={rejected_unclear}" if (rejected_exp or rejected_unclear) else None
            run.completed_at = now
            conn.status = "ACTIVE"
            conn.last_successful_collection = now
            conn.last_failure = None
            conn.total_fetched = (conn.total_fetched or 0) + len(items)
            db.commit()
            results.append({
                "source": conn.name, "status": "COMPLETED",
                "fetched": len(items), "created": created, "consolidated": consolidated,
                "rejected_experienced": rejected_exp, "rejected_unclear": rejected_unclear,
            })
        except Exception as exc:
            db.rollback()
            now = datetime.now(timezone.utc)
            run = db.query(CollectionRun).filter_by(id=run.id).first()
            if run:
                run.status = "FAILED"
                run.error_message = str(exc)[:500]
                run.completed_at = now
            conn = db.query(ConnectorRegistry).filter_by(name=conn.name).first()
            if conn:
                conn.status = "FAILED"
                conn.last_failure = str(exc)[:500]
            db.commit()
            results.append({"source": conn.name, "status": "FAILED", "error": str(exc)[:200]})
    return results
