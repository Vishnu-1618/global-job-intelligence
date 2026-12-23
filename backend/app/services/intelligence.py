"""Pure, deterministic intelligence services: normalization, deduplication,
verification, salary parsing/currency conversion, and international evidence extraction.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Optional
from urllib.parse import urlparse

SKILL_KEYWORDS = [
    "python", "javascript", "typescript", "react", "vue", "angular", "next.js", "node.js",
    "fastapi", "django", "flask", "java", "spring", "kotlin", "swift", "go", "golang",
    "rust", "c++", "c#", ".net", "php", "laravel", "ruby", "rails", "sql", "postgresql",
    "postgres", "mysql", "mongodb", "redis", "elasticsearch", "graphql", "rest api",
    "docker", "kubernetes", "aws", "azure", "gcp", "terraform", "ci/cd", "git", "linux",
    "machine learning", "deep learning", "nlp", "llm", "ai", "pytorch", "tensorflow",
    "scikit-learn", "pandas", "numpy", "data analysis", "data engineering", "spark",
    "tableau", "power bi", "excel", "figma", "ui/ux", "tailwind", "html", "css",
    "cybersecurity", "devops", "sre", "qa", "selenium", "playwright", "pytest",
    "product management", "project management", "agile", "scrum", "jira",
    "marketing", "seo", "content writing", "copywriting", "sales", "crm", "salesforce",
    "customer support", "accounting", "finance", "hr", "recruiting", "operations",
    "supply chain", "communication", "leadership",
]

COUNTRY_HINTS = [
    ("united states", "United States"), ("usa", "United States"), ("us only", "United States"),
    ("new york", "United States"), ("san francisco", "United States"), ("austin", "United States"),
    ("seattle", "United States"), ("california", "United States"),
    ("united kingdom", "United Kingdom"), ("london", "United Kingdom"), ("uk", "United Kingdom"),
    ("germany", "Germany"), ("berlin", "Germany"), ("munich", "Germany"), ("hamburg", "Germany"),
    ("canada", "Canada"), ("toronto", "Canada"), ("vancouver", "Canada"),
    ("india", "India"), ("bengaluru", "India"), ("bangalore", "India"), ("mumbai", "India"),
    ("hyderabad", "India"), ("chennai", "India"), ("pune", "India"), ("delhi", "India"),
    ("netherlands", "Netherlands"), ("amsterdam", "Netherlands"),
    ("france", "France"), ("paris", "France"),
    ("spain", "Spain"), ("madrid", "Spain"), ("barcelona", "Spain"),
    ("ireland", "Ireland"), ("dublin", "Ireland"),
    ("australia", "Australia"), ("sydney", "Australia"), ("melbourne", "Australia"),
    ("singapore", "Singapore"),
    ("sweden", "Sweden"), ("stockholm", "Sweden"),
    ("switzerland", "Switzerland"), ("zurich", "Switzerland"),
    ("poland", "Poland"), ("warsaw", "Poland"),
    ("europe", "Europe"), ("emea", "Europe"), ("apac", "APAC"), ("latam", "LATAM"),
    ("worldwide", "Global"), ("anywhere", "Global"), ("global", "Global"),
]

# Approximate FX rates to USD (clearly flagged as reference rates for comparison)
APPROX_FX_TO_USD = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "CAD": 0.73,
    "AUD": 0.66,
    "INR": 0.012,
    "SGD": 0.74,
    "CHF": 1.12,
    "SEK": 0.095,
    "PLN": 0.25,
}

SUSPICIOUS_PATTERNS = [
    (r"pay(ment)? (fee|deposit|registration)|training fee|security deposit", "Mentions upfront payment or fee"),
    (r"whatsapp only|telegram only|wire transfer|western union|crypto payment", "Requests informal or high-risk contact/payment channel"),
    (r"guaranteed (income|job|visa)|earn \$?\d{3,},?000/month with no experience", "Contains unrealistic guaranteed earnings or outcome claims"),
    (r"bank account details|social security number|ssn required upfront", "Requests sensitive financial/ID data upfront"),
]

LANGUAGE_KEYWORDS = [
    "english", "german", "french", "spanish", "dutch", "japanese", "mandarin",
    "chinese", "korean", "portuguese", "italian", "arabic", "hindi", "tamil", "polish", "swedish",
]


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<(br|p|div|li|h[1-6])[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_key(text: str | None) -> str:
    if not text:
        return ""
    s = re.sub(r"[^a-z0-9\s]+", " ", text.lower())
    return re.sub(r"\s+", " ", s).strip()


def extract_skills(text: str) -> list[str]:
    low = f" {text.lower()} "
    found: list[str] = []
    for kw in SKILL_KEYWORDS:
        pattern = rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])"
        if re.search(pattern, low):
            canonical = kw.upper() if kw in {"sql", "aws", "gcp", "nlp", "llm", "ai", "sre", "qa", "hr", "crm", "seo", "html", "css", "ci/cd", "ui/ux"} else kw.title()
            if canonical == "Postgres":
                canonical = "PostgreSQL"
            if canonical == "Golang":
                canonical = "Go"
            if canonical not in found:
                found.append(canonical)
    return found[:25]


def classify_category(title: str, raw_category: str = "") -> str:
    blob = f"{title} {raw_category}".lower()
    if any(k in blob for k in ["software", "engineer", "developer", "backend", "frontend", "full stack", "fullstack", "devops", "sre", "qa", "mobile", "cloud"]):
        return "Software Engineering"
    if any(k in blob for k in ["data", "machine learning", "ml", "ai ", "analytics", "scientist", "bi "]):
        return "Data & AI"
    if any(k in blob for k in ["design", "ux", "ui", "product designer", "graphic"]):
        return "Design"
    if any(k in blob for k in ["product manager", "product owner", "program manager", "project manager"]):
        return "Product & Project"
    if any(k in blob for k in ["marketing", "seo", "content", "growth", "social media", "brand"]):
        return "Marketing"
    if any(k in blob for k in ["sales", "account executive", "business development", "bdr", "sdr"]):
        return "Sales"
    if any(k in blob for k in ["support", "customer success", "helpdesk"]):
        return "Customer Support"
    if any(k in blob for k in ["finance", "accountant", "accounting", "audit", "bookkeep"]):
        return "Finance & Accounting"
    if any(k in blob for k in ["hr", "human resources", "recruit", "talent", "people ops"]):
        return "HR & Recruiting"
    if any(k in blob for k in ["operations", "admin", "assistant", "coordinator", "legal", "compliance"]):
        return "Operations & Admin"
    if raw_category and len(raw_category.strip()) <= 40:
        return raw_category.strip().title()
    return "General"


def classify_experience(title: str, description: str = "") -> str:
    low = f"{title} {description[:500]}".lower()
    if any(k in low for k in ["intern", "internship", "graduate", "fresher", "trainee"]):
        return "INTERN_OR_ENTRY"
    if any(k in low for k in ["junior", "jr.", "entry level", "entry-level", "associate"]):
        return "ENTRY"
    if any(k in low for k in ["staff", "principal", "director", "vp ", "head of", "architect"]):
        return "LEAD"
    if any(k in low for k in ["senior", "sr.", "sr ", "lead "]):
        return "SENIOR"
    return "MID"


def infer_country(location: str | None, remote: bool = False) -> tuple[str, Optional[str]]:
    if not location:
        return ("Global" if remote else "Not Specified", None)
    loc_low = location.lower()
    for needle, country in COUNTRY_HINTS:
        if needle in loc_low:
            parts = [p.strip() for p in re.split(r"[,;/|]", location) if p.strip()]
            city = parts[0] if parts and parts[0].lower() != country.lower() else None
            return (country, city)
    parts = [p.strip() for p in re.split(r"[,;/|]", location) if p.strip()]
    return (parts[-1] if parts else "Global", parts[0] if len(parts) > 1 else None)


def extract_international_evidence(description: str, explicit_visa: Optional[bool] = None, location: str = "") -> dict:
    text = strip_html(description)
    low = text.lower()

    visa_status = "NOT_STATED"
    visa_evidence = None
    if explicit_visa is True:
        visa_status = "EXPLICITLY_MENTIONED"
        visa_evidence = "Marked as visa sponsorship available by the source listing metadata."
    elif re.search(r"visa sponsor(ship)? (is )?(available|provided|offered|supported)|((we|company|employer) )?(offer|provide|support)s?.{0,25}visa sponsor|will sponsor.{0,20}visa|relocation and visa", low):
        m = re.search(r"[^.!?\n]{0,60}visa sponsor[^.!?\n]{0,80}", text, flags=re.IGNORECASE)
        visa_status = "EXPLICITLY_MENTIONED"
        visa_evidence = m.group(0).strip() if m else "Job description explicitly mentions visa sponsorship."
    elif re.search(r"no visa sponsor|unable to sponsor|cannot sponsor|must be authorized to work without", low):
        m = re.search(r"[^.!?\n]{0,60}(no visa|unable to sponsor|cannot sponsor|authorized to work)[^.!?\n]{0,80}", text, flags=re.IGNORECASE)
        visa_status = "NOT_AVAILABLE"
        visa_evidence = m.group(0).strip() if m else "Job description states sponsorship is not available."

    reloc_status = "NOT_STATED"
    reloc_evidence = None
    if re.search(r"relocation (assistance|package|support|bonus|provided|available)", low):
        m = re.search(r"[^.!?\n]{0,60}relocation[^.!?\n]{0,80}", text, flags=re.IGNORECASE)
        reloc_status = "EXPLICITLY_MENTIONED"
        reloc_evidence = m.group(0).strip() if m else "Job description mentions relocation support."

    languages = [lang.title() for lang in LANGUAGE_KEYWORDS if re.search(rf"\b{lang}\b", low)]

    if visa_status == "EXPLICITLY_MENTIONED":
        eligibility = "Visa sponsorship explicitly stated"
    elif visa_status == "NOT_AVAILABLE":
        eligibility = "Local work authorization required"
    elif any(k in location.lower() for k in ["worldwide", "anywhere", "global"]):
        eligibility = "Open remote geography stated (verify local tax/work rules)"
    else:
        eligibility = "Not explicitly stated"

    return {
        "visa_sponsorship_status": visa_status,
        "visa_evidence": visa_evidence,
        "relocation_status": reloc_status,
        "relocation_evidence": reloc_evidence,
        "international_eligibility": eligibility,
        "language_requirements": languages[:6],
    }


def parse_salary(raw_salary: str | None, salary_min: Optional[float] = None, salary_max: Optional[float] = None, currency: Optional[str] = None, period: str = "ANNUAL") -> Optional[dict]:
    curr = (currency or "USD").upper()
    smin, smax = salary_min, salary_max
    per = (period or "ANNUAL").upper()
    raw = (raw_salary or "").strip()

    if smin is None and smax is None and raw:
        if "€" in raw or "eur" in raw.lower():
            curr = "EUR"
        elif "£" in raw or "gbp" in raw.lower():
            curr = "GBP"
        elif "₹" in raw or "inr" in raw.lower():
            curr = "INR"
        elif "cad" in raw.lower() or "c$" in raw.lower():
            curr = "CAD"
        elif "aud" in raw.lower() or "a$" in raw.lower():
            curr = "AUD"
        else:
            curr = "USD"

        if any(k in raw.lower() for k in ["/hr", "per hour", "hourly"]):
            per = "HOURLY"
        elif any(k in raw.lower() for k in ["/mo", "per month", "monthly"]):
            per = "MONTHLY"

        nums = re.findall(r"(\d[\d,\.]*)\s*(k)?", raw, flags=re.IGNORECASE)
        parsed = []
        for val_s, k_flag in nums:
            try:
                v = float(val_s.replace(",", ""))
                if k_flag:
                    v *= 1000
                if v > 0:
                    parsed.append(v)
            except ValueError:
                pass
        if len(parsed) >= 2:
            smin, smax = min(parsed[0], parsed[1]), max(parsed[0], parsed[1])
        elif len(parsed) == 1:
            smin = smax = parsed[0]

    if smin is None and smax is None:
        return None

    mult = 1.0
    if per == "MONTHLY":
        mult = 12.0
    elif per == "HOURLY":
        mult = 2080.0

    fx = APPROX_FX_TO_USD.get(curr, 1.0)
    usd_min = round(smin * mult * fx, 0) if smin is not None else None
    usd_max = round(smax * mult * fx, 0) if smax is not None else None

    return {
        "salary_min": smin,
        "salary_max": smax,
        "currency": curr,
        "salary_period": per,
        "salary_type": "OFFICIAL_EMPLOYER_DISCLOSED",
        "normalized_annual_usd_min": usd_min,
        "normalized_annual_usd_max": usd_max,
        "raw_text": raw or f"{curr} {smin or ''}-{smax or ''} ({per})",
        "confidence_level": "HIGH",
        "evidence_note": f"Extracted from published source listing metadata. USD comparison uses reference FX rate ({curr}->USD={fx}).",
    }


def evaluate_verification(title: str, description: str, company_name: str, source_name: str, url: str, posting_date: Optional[datetime]) -> dict:
    evidence: list[str] = []
    risks: list[str] = []
    text = f"{title}\n{strip_html(description)}".lower()

    parsed = urlparse(url or "")
    https_ok = parsed.scheme == "https" and bool(parsed.netloc)
    if https_ok:
        evidence.append(f"Valid HTTPS source URL on domain `{parsed.netloc}`.")
    else:
        risks.append("Missing or non-HTTPS source application URL.")

    if company_name and company_name.lower() not in {"unknown", "confidential", "n/a"}:
        evidence.append(f"Employer identified as `{company_name}` via `{source_name}`.")
    else:
        risks.append("Employer identity is missing or confidential.")

    for pat, reason in SUSPICIOUS_PATTERNS:
        if re.search(pat, text):
            risks.append(reason)

    is_expired = False
    if posting_date:
        now = datetime.now(timezone.utc)
        pdt = posting_date if posting_date.tzinfo else posting_date.replace(tzinfo=timezone.utc)
        age_days = (now - pdt).days
        if age_days > 60:
            is_expired = True
            risks.append(f"Original posting date is {age_days} days old (>60 days).")
        else:
            evidence.append(f"Posting date recorded ({pdt.strftime('%Y-%m-%d')}, {age_days}d ago).")

    if is_expired:
        status = "EXPIRED"
        confidence = "MEDIUM"
        explanation = "Marked EXPIRED because the original posting date exceeds the 60-day active window."
    elif any("fee" in r.lower() or "payment" in r.lower() or "sensitive" in r.lower() or "unrealistic" in r.lower() for r in risks):
        status = "SUSPICIOUS"
        confidence = "MEDIUM"
        explanation = "Flagged SUSPICIOUS due to risk indicators found in listing content. Review carefully before applying."
    elif https_ok and company_name and source_name in {"Remotive", "Arbeitnow", "Jobicy", "The Muse"}:
        status = "PARTIALLY_VERIFIED"
        confidence = "MEDIUM"
        explanation = (
            f"Collected from permitted public source `{source_name}` with a valid HTTPS URL and named employer. "
            "Not labelled VERIFIED because direct official company career-page cross-check has not been performed yet."
        )
    else:
        status = "UNVERIFIED"
        confidence = "LOW"
        explanation = "Insufficient independent evidence to verify this listing. Unverified does not mean fake."

    return {
        "verification_status": status,
        "verification_evidence": evidence,
        "risk_indicators": risks,
        "confidence_level": confidence,
        "official_source_reference": url if https_ok else None,
        "explanation": explanation,
    }


def duplicate_similarity(title_a: str, loc_a: str, desc_a: str, title_b: str, loc_b: str, desc_b: str) -> float:
    """Multi-signal duplicate confidence score (0.0 to 1.0). Company match is checked before calling."""
    ta, tb = normalize_key(title_a), normalize_key(title_b)
    if not ta or not tb:
        return 0.0
    title_sim = SequenceMatcher(None, ta, tb).ratio()
    if title_sim < 0.72:
        return title_sim * 0.6

    la, lb = normalize_key(loc_a), normalize_key(loc_b)
    loc_sim = 1.0 if (la == lb or "remote" in la and "remote" in lb) else SequenceMatcher(None, la, lb).ratio()

    da, db = normalize_key(desc_a[:600]), normalize_key(desc_b[:600])
    if da and db:
        desc_sim = SequenceMatcher(None, da, db).ratio()
    else:
        desc_sim = 0.5

    return round(0.50 * title_sim + 0.25 * loc_sim + 0.25 * desc_sim, 3)


def parse_nl_search_query(query: str) -> dict:
    """Convert a natural-language job query into structured search filters."""
    low = query.lower()
    filters: dict = {}

    if any(k in low for k in ["remote", "work from home", "wfh"]):
        filters["work_arrangement"] = "REMOTE"
    elif "hybrid" in low:
        filters["work_arrangement"] = "HYBRID"
    elif any(k in low for k in ["onsite", "on-site", "in office"]):
        filters["work_arrangement"] = "ONSITE"

    if any(k in low for k in ["visa", "sponsor", "sponsorship"]):
        filters["visa_only"] = True

    if any(k in low for k in ["fresher", "intern", "entry level", "entry-level", "junior"]):
        filters["experience_level"] = "ENTRY"
    elif "senior" in low:
        filters["experience_level"] = "SENIOR"

    for needle, country in COUNTRY_HINTS:
        if needle not in {"global", "worldwide", "anywhere"} and re.search(rf"\b{re.escape(needle)}\b", low):
            filters["country"] = country
            break

    m_days = re.search(r"last\s+(\d{1,2})\s+days?", low)
    if m_days:
        filters["max_age_days"] = max(1, min(90, int(m_days.group(1))))

    m_sal = re.search(r"\$?(\d{2,3})\s*k", low)
    if m_sal:
        filters["min_salary_usd"] = int(m_sal.group(1)) * 1000

    # Strip filler words for keyword query
    stop = {
        "find", "show", "me", "jobs", "job", "for", "in", "with", "that", "and", "or",
        "the", "a", "an", "remote", "hybrid", "onsite", "visa", "sponsorship", "sponsor",
        "last", "days", "day", "salary", "above", "over", "under", "roles", "role",
        "opportunities", "openings", "entry", "level", "senior", "junior",
    }
    tokens = [t for t in re.findall(r"[a-z0-9\+\.#]+", low) if t not in stop and not t.isdigit() and t != filters.get("country", "").lower()]
    if tokens:
        filters["q"] = " ".join(tokens[:6])
    return filters
