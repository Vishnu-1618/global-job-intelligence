"""Pure, deterministic intelligence services: normalization, deduplication,
verification, salary parsing/currency conversion, language detection,
and international evidence extraction.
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

# Canonical English countries + cities + ISO aliases + non-English names
COUNTRY_HINTS: list[tuple[str, str]] = [
    # United States
    ("united states", "United States"), ("usa", "United States"), ("u.s.a", "United States"),
    ("us only", "United States"), ("vereinigte staaten", "United States"),
    ("new york", "United States"), ("san francisco", "United States"), ("austin", "United States"),
    ("seattle", "United States"), ("california", "United States"), ("chicago", "United States"),
    ("boston", "United States"), ("los angeles", "United States"), ("denver", "United States"),
    ("texas", "United States"), ("florida", "United States"), ("atlanta", "United States"),
    # Germany (incl. Dutch/German/French spellings)
    ("germany", "Germany"), ("deutschland", "Germany"), ("duitsland", "Germany"),
    ("allemagne", "Germany"), ("berlin", "Germany"), ("munich", "Germany"), ("münchen", "Germany"),
    ("hamburg", "Germany"), ("frankfurt", "Germany"), ("cologne", "Germany"), ("köln", "Germany"),
    ("stuttgart", "Germany"), ("düsseldorf", "Germany"), ("leipzig", "Germany"), ("karlsruhe", "Germany"),
    ("bremen", "Germany"), ("essenbach", "Germany"), ("trier", "Germany"), ("bonn", "Germany"),
    ("dortmund", "Germany"), ("nürnberg", "Germany"), ("dresden", "Germany"), ("hannover", "Germany"),
    ("mannheim", "Germany"), ("mainz", "Germany"), ("augsburg", "Germany"), ("wiesbaden", "Germany"),
    ("münster", "Germany"), ("bochum", "Germany"), ("freiburg", "Germany"), ("essen", "Germany"),
    # United Kingdom
    ("united kingdom", "United Kingdom"), ("great britain", "United Kingdom"),
    ("großbritannien", "United Kingdom"), ("vereinigtes königreich", "United Kingdom"),
    ("england", "United Kingdom"), ("scotland", "United Kingdom"), ("london", "United Kingdom"),
    ("manchester", "United Kingdom"), ("edinburgh", "United Kingdom"), ("uk", "United Kingdom"),
    # India
    ("india", "India"), ("indien", "India"), ("bengaluru", "India"), ("bangalore", "India"),
    ("mumbai", "India"), ("hyderabad", "India"), ("chennai", "India"), ("pune", "India"),
    ("delhi", "India"), ("new delhi", "India"), ("noida", "India"), ("gurgaon", "India"),
    ("gurugram", "India"), ("kolkata", "India"), ("ahmedabad", "India"), ("coimbatore", "India"),
    ("madurai", "India"), ("kochi", "India"), ("cochin", "India"), ("trivandrum", "India"),
    ("thiruvananthapuram", "India"), ("visakhapatnam", "India"), ("indore", "India"),
    ("jaipur", "India"), ("chandigarh", "India"), ("tamil nadu", "India"), ("karnataka", "India"),
    ("maharashtra", "India"), ("telangana", "India"), ("kerala", "India"), ("gujarat", "India"),
    ("uttar pradesh", "India"), ("west bengal", "India"), ("haryana", "India"), ("andhra pradesh", "India"),
    ("rajasthan", "India"),
    # Canada
    ("canada", "Canada"), ("kanada", "Canada"), ("toronto", "Canada"), ("vancouver", "Canada"),
    ("montreal", "Canada"), ("ottawa", "Canada"), ("calgary", "Canada"),
    # Australia
    ("australia", "Australia"), ("australien", "Australia"), ("sydney", "Australia"),
    ("melbourne", "Australia"), ("brisbane", "Australia"), ("perth", "Australia"),
    # Netherlands
    ("netherlands", "Netherlands"), ("nederland", "Netherlands"), ("niederlande", "Netherlands"),
    ("holland", "Netherlands"), ("amsterdam", "Netherlands"), ("rotterdam", "Netherlands"),
    ("utrecht", "Netherlands"), ("eindhoven", "Netherlands"),
    # France
    ("france", "France"), ("frankreich", "France"), ("paris", "France"), ("lyon", "France"),
    # Singapore
    ("singapore", "Singapore"), ("singapur", "Singapore"),
    # Malaysia
    ("malaysia", "Malaysia"), ("kuala lumpur", "Malaysia"), ("penang", "Malaysia"),
    # United Arab Emirates
    ("united arab emirates", "United Arab Emirates"), ("uae", "United Arab Emirates"),
    ("dubai", "United Arab Emirates"), ("abu dhabi", "United Arab Emirates"),
    # Saudi Arabia
    ("saudi arabia", "Saudi Arabia"), ("riyadh", "Saudi Arabia"), ("jeddah", "Saudi Arabia"),
    # Japan
    ("japan", "Japan"), ("tokyo", "Japan"), ("osaka", "Japan"),
    # Ireland
    ("ireland", "Ireland"), ("irland", "Ireland"), ("dublin", "Ireland"), ("cork", "Ireland"),
    # New Zealand
    ("new zealand", "New Zealand"), ("auckland", "New Zealand"), ("wellington", "New Zealand"),
    # Other European & Global markets
    ("spain", "Spain"), ("spanien", "Spain"), ("spanje", "Spain"), ("madrid", "Spain"), ("barcelona", "Spain"),
    ("switzerland", "Switzerland"), ("schweiz", "Switzerland"), ("zurich", "Switzerland"), ("zürich", "Switzerland"),
    ("austria", "Austria"), ("österreich", "Austria"), ("vienna", "Austria"), ("wien", "Austria"),
    ("belgium", "Belgium"), ("belgien", "Belgium"), ("belgie", "Belgium"), ("brussels", "Belgium"),
    ("sweden", "Sweden"), ("schweden", "Sweden"), ("stockholm", "Sweden"),
    ("norway", "Norway"), ("oslo", "Norway"),
    ("denmark", "Denmark"), ("copenhagen", "Denmark"),
    ("finland", "Finland"), ("helsinki", "Finland"),
    ("poland", "Poland"), ("polen", "Poland"), ("warsaw", "Poland"), ("krakow", "Poland"),
    ("italy", "Italy"), ("italien", "Italy"), ("milan", "Italy"), ("rome", "Italy"),
    ("portugal", "Portugal"), ("lisbon", "Portugal"), ("porto", "Portugal"),
    ("czech", "Czech Republic"), ("prague", "Czech Republic"),
    ("brazil", "Brazil"), ("são paulo", "Brazil"),
    ("mexico", "Mexico"), ("mexico city", "Mexico"),
    # Broad regions / Global
    ("europe", "Europe"), ("emea", "Europe"), ("eu only", "Europe"),
    ("apac", "APAC"), ("asia", "Asia"), ("latam", "LATAM"),
    ("worldwide", "Global"), ("anywhere", "Global"), ("global", "Global"), ("remote", "Global"),
]

ISO_COUNTRY_MAP = {
    "in": "India", "ind": "India",
    "us": "United States", "usa": "United States",
    "uk": "United Kingdom", "gb": "United Kingdom", "gbr": "United Kingdom",
    "ca": "Canada", "can": "Canada",
    "au": "Australia", "aus": "Australia",
    "de": "Germany", "deu": "Germany", "deutschland": "Germany", "duitsland": "Germany",
    "fr": "France", "fra": "France", "frankreich": "France",
    "nl": "Netherlands", "nld": "Netherlands", "nederland": "Netherlands", "holland": "Netherlands",
    "sg": "Singapore", "sgp": "Singapore",
    "my": "Malaysia", "mys": "Malaysia",
    "ae": "United Arab Emirates", "uae": "United Arab Emirates",
    "sa": "Saudi Arabia", "ksa": "Saudi Arabia",
    "jp": "Japan", "jpn": "Japan",
    "ie": "Ireland", "irl": "Ireland",
    "nz": "New Zealand", "nzl": "New Zealand",
    "es": "Spain", "ch": "Switzerland", "at": "Austria", "be": "Belgium",
    "se": "Sweden", "pl": "Poland", "it": "Italy", "pt": "Portugal",
    "global": "Global", "remote": "Global", "worldwide": "Global",
}

APPROX_FX_TO_USD = {
    "USD": 1.0, "EUR": 1.08, "GBP": 1.27, "CAD": 0.73, "AUD": 0.66,
    "INR": 0.012, "SGD": 0.74, "CHF": 1.12, "SEK": 0.095, "PLN": 0.25,
    "AED": 0.27, "SAR": 0.27, "MYR": 0.22, "JPY": 0.0067, "NZD": 0.60,
}

# Negation-aware suspicious patterns: only flag when NOT preceded by anti-scam disclaimers
NEGATION_PREFIX = r"(never|not|won't|will not|do not|don't|no|without|beware of|avoid|scam.{0,30})\s+"
SUSPICIOUS_PATTERNS = [
    (r"(pay(ment)? (fee|deposit|registration)|training fee|security deposit)", "Mentions upfront payment or fee"),
    (r"(whatsapp only|telegram only|wire transfer|western union|crypto payment)", "Requests informal or high-risk contact/payment channel"),
    (r"(guaranteed (income|job|visa)|earn \$?\d{3,},?000/month with no experience)", "Contains unrealistic guaranteed earnings or outcome claims"),
    (r"(bank account details|social security number|ssn required upfront)", "Requests sensitive financial/ID data upfront"),
]

LANGUAGE_KEYWORDS = [
    "english", "german", "french", "spanish", "dutch", "japanese", "mandarin",
    "chinese", "korean", "portuguese", "italian", "arabic", "hindi", "tamil", "polish", "swedish",
]

STANDARD_CATEGORIES = {
    "Software Engineering", "Data & AI", "Cybersecurity", "Design",
    "Product & Project", "Marketing", "Sales", "Customer Support",
    "Finance & Accounting", "HR & Recruiting", "Operations & Admin",
    "Writing & Content", "General",
}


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


def normalize_country_query(raw: str | None) -> str:
    if not raw:
        return ""
    low = raw.strip().lower()
    if low in ISO_COUNTRY_MAP:
        return ISO_COUNTRY_MAP[low]
    for needle, canonical in COUNTRY_HINTS:
        if low == needle:
            return canonical
    return raw.strip()


def detect_listing_language(text: str) -> str:
    low = f" {(text or '')[:800].lower()} "
    de_hits = sum(1 for w in [" und ", " der ", " die ", " das ", " für ", " mit ", " wir ", " suchen ", " stellenanzeige "] if w in low)
    nl_hits = sum(1 for w in [" en ", " van ", " het ", " een ", " voor ", " met ", " wij ", " gezocht "] if w in low)
    fr_hits = sum(1 for w in [" et ", " des ", " les ", " pour ", " nous ", " avec ", " recherchons "] if w in low)
    es_hits = sum(1 for w in [" y ", " el ", " los ", " las ", " para ", " con ", " buscamos "] if w in low)
    if de_hits >= 3:
        return "de"
    if nl_hits >= 3:
        return "nl"
    if fr_hits >= 3:
        return "fr"
    if es_hits >= 3:
        return "es"
    return "en"


def extract_skills(text: str) -> list[str]:
    low = f" {text.lower()} "
    found: list[str] = []
    for kw in SKILL_KEYWORDS:
        pattern = rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])"
        if re.search(pattern, low):
            canonical = (
                kw.upper()
                if kw in {"sql", "aws", "gcp", "nlp", "llm", "ai", "sre", "qa", "hr", "crm", "seo", "html", "css", "ci/cd", "ui/ux"}
                else kw.title()
            )
            if canonical == "Postgres":
                canonical = "PostgreSQL"
            if canonical == "Golang":
                canonical = "Go"
            if canonical == "Fastapi":
                canonical = "FastAPI"
            if canonical not in found:
                found.append(canonical)
    return found[:25]


def classify_category(title: str, raw_category: str = "") -> str:
    blob = f"{title} {raw_category}".lower()
    if any(k in blob for k in ["cybersecurity", "security engineer", "infosec", "penetration", "appsec", "soc analyst"]):
        return "Cybersecurity"
    if any(k in blob for k in ["data entry", "domestic data entry", "digital mitra", "office assistant", "back office", "computer operator"]):
        return "Operations & Admin"
    if any(k in blob for k in ["software", "programmer", "engineer", "developer", "backend", "frontend", "full stack", "fullstack", "devops", "sre", "qa ", "mobile", "cloud engineer", "architect", "ios", "android"]):
        return "Software Engineering"
    if any(k in blob for k in ["data ", "machine learning", "ml ", "ai ", "analytics", "scientist", "business intelligence", "bi "]):
        return "Data & AI"
    if any(k in blob for k in ["design", "ux", "ui", "product designer", "graphic", "brand designer"]):
        return "Design"
    if any(k in blob for k in ["product manager", "product owner", "program manager", "project manager", "scrum master", "product"]):
        return "Product & Project"
    if any(k in blob for k in ["writing", "writer", "editor", "copywriter", "content"]):
        return "Writing & Content"
    if any(k in blob for k in ["marketing", "seo", "growth", "social media", "brand", "gtm", "communications"]):
        return "Marketing"
    if any(k in blob for k in ["sales", "account executive", "account management", "business development", "bdr", "sdr", "partnership", "revenue"]):
        return "Sales"
    if any(k in blob for k in ["support", "customer service", "customer success", "helpdesk", "client success"]):
        return "Customer Support"
    if any(k in blob for k in ["finance", "accountant", "accounting", "audit", "bookkeep", "economics", "controller", "treasury"]):
        return "Finance & Accounting"
    if any(k in blob for k in ["hr ", "human resources", "recruit", "talent", "people ops", "people partner"]):
        return "HR & Recruiting"
    if any(k in blob for k in ["operations", "admin", "assistant", "coordinator", "legal", "compliance", "transformation", "office"]):
        return "Operations & Admin"
    if raw_category.strip().title() in STANDARD_CATEGORIES:
        return raw_category.strip().title()
    return "General"


FRESHER_ACCEPTED_CATEGORIES = {
    "FRESHER_ELIGIBLE",
    "INTERNSHIP",
    "GRADUATE_PROGRAMME",
    "GRADUATE_TRAINEE",
    "ENTRY_LEVEL_CONFIRMED",
}

FRESHER_LEVELS = FRESHER_ACCEPTED_CATEGORIES | {"FRESHER", "GRADUATE_TRAINEE", "ENTRY_LEVEL", "0_1_YEARS"}

EXPERIENCE_LABELS = {
    "FRESHER_ELIGIBLE": "Fresher Eligible",
    "INTERNSHIP": "Internship",
    "GRADUATE_PROGRAMME": "Graduate Programme",
    "GRADUATE_TRAINEE": "Graduate Trainee",
    "ENTRY_LEVEL_CONFIRMED": "Entry Level - Fresher Confirmed",
    "ENTRY_LEVEL_EXPERIENCE_REQUIRED": "Entry Level - Experience Required",
    "EXPERIENCED": "Experienced",
    "ELIGIBILITY_UNCLEAR": "Eligibility Unclear",
    "FRESHER": "Fresher Eligible",
    "ENTRY_LEVEL": "Entry Level - Fresher Confirmed",
    "0_1_YEARS": "Entry Level - Fresher Confirmed",
    "1_2_YEARS": "Entry Level - Experience Required",
    "2_3_YEARS": "Experienced",
    "3_5_YEARS": "Experienced",
    "5_PLUS_YEARS": "Experienced",
    "INTERN_OR_ENTRY": "Entry Level - Fresher Confirmed",
    "ENTRY": "Entry Level - Fresher Confirmed",
    "MID": "Experienced",
    "SENIOR": "Experienced",
    "LEAD": "Experienced",
}


def evaluate_fresher_eligibility(title: str, description: str = "", employment_type: str = "") -> tuple[bool, str, str]:
    tlow = (title or "").lower()
    dlow = (description or "").lower()
    emp = (employment_type or "").upper()
    blob = f"{tlow}\n{dlow[:4000]}"

    if re.search(r"\b(senior|sr\.?|staff|principal|lead|director|vp\b|vice president|head of|architect|distinguished|chief|manager|fellow)\b", tlow):
        if not re.search(r"\b(management trainee|graduate trainee|intern|internship)\b", tlow):
            return (False, "EXPERIENCED", "Title indicates a senior/experienced/leadership role.")

    has_mandatory_2plus = False
    for m in re.finditer(r"\b(?:at least|minimum|min\.?|requires?|required)?\s*([2-9]|1[0-5])\s*(\+|[-\u2013to]+\s*\d+)?\s*years?\b", dlow[:4000]):
        ctx = dlow[max(0, m.start() - 20):min(len(dlow), m.end() + 30)]
        if re.search(r"\b0\s*[-\u2013to]+\s*2\b|degree|bachelor|master|program|ago|founded", ctx):
            continue
        if "experience" in ctx or "+" in m.group(0):
            has_mandatory_2plus = True
            break

    if re.search(r"\b(intern|internship|co-op|co op|werkstudent|summer analyst|student researcher|research intern)\b", tlow) or "INTERN" in emp:
        if has_mandatory_2plus:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Internship title but description requires 2+ years of experience.")
        return (True, "INTERNSHIP", "Genuine internship / student / co-op opportunity.")

    if re.search(r"\b(graduate program|graduate programme|new grad|new college grad|university grad|campus hire|early career|emerging talent|apprentice|apprenticeship)\b", tlow):
        if has_mandatory_2plus:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Graduate title but description requires 2+ years of experience.")
        return (True, "GRADUATE_PROGRAMME", "Explicit graduate / new-grad / apprenticeship programme.")

    if re.search(r"\b(graduate trainee|management trainee|trainee|engineer trainee|developer trainee)\b", tlow):
        if has_mandatory_2plus:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Trainee title but description requires 2+ years of experience.")
        return (True, "GRADUATE_TRAINEE", "Explicit trainee role designed for recent graduates.")

    if re.search(r"\b(fresher|freshers|no experience|zero experience|fresh graduate|fresh graduates welcome|recent graduate)\b", blob):
        if has_mandatory_2plus:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Mentions fresher but also lists mandatory 2+ years experience.")
        return (True, "FRESHER_ELIGIBLE", "Explicitly states fresher / no-experience / fresh-graduate eligibility.")

    explicit_0_1 = bool(re.search(r"\b(0\s*[-\u2013to]+\s*1\s*years?|0\s*[-\u2013to]+\s*2\s*years?|up to 1 year|less than 1 year)\b", dlow[:4000]))
    entry_title = bool(re.search(r"\b(junior|jr\.?|entry[\s-]level|associate|l1\b|level 1|graduate)\b", tlow))

    if explicit_0_1:
        if has_mandatory_2plus:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Mentions 0-1/0-2 years but also cites mandatory 2+ years.")
        return (True, "ENTRY_LEVEL_CONFIRMED", "States 0-1 / 0-2 years experience range without conflicting senior requirements.")

    if has_mandatory_2plus:
        if entry_title:
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Junior/Entry title, but description requires 2+ years of experience.")
        return (False, "EXPERIENCED", "Description requires 2+ years of mandatory professional experience.")

    if entry_title:
        if re.search(r"\b(1\+\s*years?|minimum 1 year|at least 1 year)\b", dlow[:4000]):
            return (False, "ENTRY_LEVEL_EXPERIENCE_REQUIRED", "Junior/Entry title, but description requires 1+ year of experience.")
        if re.search(r"\b(b\.?tech|b\.?e\.?|bachelor|computer science|recent grad|entry[\s-]level|junior|jr\.?)\b", blob):
            return (True, "ENTRY_LEVEL_CONFIRMED", "Entry-level / junior title with compatible cues and no 2+ year requirement.")
        return (False, "ELIGIBILITY_UNCLEAR", "Junior/Associate title without explicit fresher confirmation.")

    return (False, "ELIGIBILITY_UNCLEAR", "No explicit fresher, internship, graduate, or 0-1 year eligibility evidence found.")


def classify_experience(title: str, description: str = "") -> str:
    _, category, _ = evaluate_fresher_eligibility(title, description)
    return category


def fresher_eligibility_info(exp_level: str, title: str = "") -> tuple[bool, str | None]:
    lvl = (exp_level or "").upper()
    if lvl in FRESHER_ACCEPTED_CATEGORIES:
        return (True, EXPERIENCE_LABELS.get(lvl, "Fresher Eligible"))
    if lvl in {"FRESHER", "INTERN_OR_ENTRY", "ENTRY_LEVEL", "ENTRY", "0_1_YEARS"}:
        return (True, f"Classified as {EXPERIENCE_LABELS.get(lvl, lvl)} ({title[:40]}).")
    return (False, None)


US_STATE_CODES = {
    "al", "ak", "az", "ar", "ca", "co", "ct", "de", "fl", "ga",
    "hi", "id", "il", "in", "ia", "ks", "ky", "la", "me", "md",
    "ma", "mi", "mn", "ms", "mo", "mt", "ne", "nv", "nh", "nj",
    "nm", "ny", "nc", "nd", "oh", "ok", "or", "pa", "ri", "sc",
    "sd", "tn", "tx", "ut", "vt", "va", "wa", "wv", "wi", "wy",
    "dc", "d.c.",
}


def infer_country(location: str | None, remote: bool = False) -> tuple[str, Optional[str]]:
    if not location:
        return ("Global" if remote else "Not Specified", None)
    loc_low = location.strip().lower()

    # Handle "City, ST" US state codes BEFORE ISO country lookup (prevents CA->Canada, IN->India, DE->Germany, HI->HI)
    parts = [p.strip() for p in re.split(r"[,;/|]", location) if p.strip()]
    if len(parts) >= 2:
        last_tok = parts[-1].strip().lower()
        if last_tok in US_STATE_CODES and not any(k in loc_low for k in ("canada", "ontario", "british columbia", "alberta", "quebec", "india", "germany")):
            city = parts[0] if parts[0].lower() not in US_STATE_CODES else None
            return ("United States", city)

    # Exact alias match first
    if loc_low in ISO_COUNTRY_MAP:
        return (ISO_COUNTRY_MAP[loc_low], None)

    for needle, country in COUNTRY_HINTS:
        if len(needle) <= 3:
            if re.search(rf"\b{re.escape(needle)}\b", loc_low):
                city = parts[0] if parts and parts[0].lower() not in {country.lower(), needle} else None
                return (country, city)
        elif needle in loc_low:
            city = parts[0] if parts and parts[0].lower() not in {country.lower(), needle, "remote", "worldwide"} else None
            return (country, city)

    if remote or "remote" in loc_low:
        return ("Global", None)

    last = parts[-1] if parts else "Global"
    norm_last = normalize_country_query(last)
    return (norm_last or "Global", parts[0] if len(parts) > 1 else None)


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

    mult = 12.0 if per == "MONTHLY" else (2080.0 if per == "HOURLY" else 1.0)
    fx = APPROX_FX_TO_USD.get(curr, 1.0)
    usd_min = round(smin * mult * fx, 0) if smin is not None else None
    usd_max = round(smax * mult * fx, 0) if smax is not None else None

    if not raw:
        if curr == "INR" and per == "ANNUAL" and (smax or smin or 0) >= 100000:
            lmin = round((smin or 0) / 100000, 1)
            lmax = round((smax or smin or 0) / 100000, 1)
            raw = f"₹{lmin}–{lmax} LPA" if smin and smax and smin != smax else f"₹{lmax} LPA"
        else:
            raw = f"{curr} {int(smin or 0):,}–{int(smax or smin or 0):,} ({per})"

    return {
        "salary_min": smin,
        "salary_max": smax,
        "currency": curr,
        "salary_period": per,
        "salary_type": "OFFICIAL_EMPLOYER_DISCLOSED",
        "normalized_annual_usd_min": usd_min,
        "normalized_annual_usd_max": usd_max,
        "raw_text": raw,
        "confidence_level": "HIGH",
        "evidence_note": f"Extracted from published source listing metadata. USD comparison uses reference FX rate ({curr}->USD={fx}).",
    }


def evaluate_verification(title: str, description: str, company_name: str, source_name: str, url: str, posting_date: Optional[datetime]) -> dict:
    evidence: list[str] = []
    risks: list[str] = []
    plain = strip_html(description)
    text = f"{title}\n{plain}".lower()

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

    # Negation-aware risk matching: skip anti-fraud disclaimers ("never ask for bank account details")
    for pat, reason in SUSPICIOUS_PATTERNS:
        for m in re.finditer(pat, text):
            ctx_start = max(0, m.start() - 75)
            prefix = text[ctx_start:m.start()]
            if re.search(NEGATION_PREFIX + r".{0,40}$", prefix):
                continue
            # Also skip standard corporate benefit/tax disclaimers mentioning "social security"
            if "social security" in m.group(0) and any(k in prefix for k in ["medicare", "tax", "benefit", "401k", "equal opportunity", "fraud"]):
                continue
            risks.append(reason)
            break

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
    elif https_ok and company_name and source_name in {"Greenhouse", "Greenhouse India", "Ashby", "Lever", "SmartRecruiters", "Stripe Careers", "GitLab Careers"}:
        status = "VERIFIED"
        confidence = "HIGH"
        explanation = (
            f"Collected directly from the employer's official public ATS career board (`{source_name}`) "
            "with a valid HTTPS application link."
        )
    elif https_ok and company_name and source_name in {"Remotive", "Arbeitnow", "Jobicy", "Jobicy India", "Jobicy Global", "Himalayas", "RemoteOK", "Working Nomads", "The Muse"}:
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
    ta, tb = normalize_key(title_a), normalize_key(title_b)
    if not ta or not tb:
        return 0.0
    title_sim = SequenceMatcher(None, ta, tb).ratio()
    if title_sim < 0.72:
        return title_sim * 0.6

    la, lb = normalize_key(loc_a), normalize_key(loc_b)
    loc_sim = 1.0 if (la == lb or ("remote" in la and "remote" in lb)) else SequenceMatcher(None, la, lb).ratio()

    da, db = normalize_key(desc_a[:600]), normalize_key(desc_b[:600])
    desc_sim = SequenceMatcher(None, da, db).ratio() if (da and db) else 0.5
    return round(0.50 * title_sim + 0.25 * loc_sim + 0.25 * desc_sim, 3)


def parse_nl_search_query(query: str) -> dict:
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

    if any(k in low for k in ["salary disclosed", "with salary", "stipend", "paid"]):
        filters["salary_disclosed"] = True

    if any(k in low for k in ["intern", "internship", "stipend"]):
        filters["experience_level"] = "INTERNSHIP"
        filters["fresher_only"] = True
    elif any(k in low for k in ["graduate", "trainee", "new grad", "campus"]):
        filters["experience_level"] = "GRADUATE_TRAINEE"
        filters["fresher_only"] = True
    elif any(k in low for k in ["fresher", "no experience", "entry level", "entry-level", "junior"]):
        filters["fresher_only"] = True
    elif "senior" in low:
        filters["experience_level"] = "3_5_YEARS"

    # City-level detection (prioritize Tamil Nadu & major Indian hubs)
    for city_kw, city_label in [
        ("chennai", "Chennai"), ("coimbatore", "Coimbatore"), ("madurai", "Madurai"),
        ("bengaluru", "Bengaluru"), ("bangalore", "Bengaluru"), ("hyderabad", "Hyderabad"),
        ("mumbai", "Mumbai"), ("pune", "Pune"), ("delhi", "Delhi"), ("noida", "Noida"),
        ("gurugram", "Gurugram"), ("gurgaon", "Gurugram"), ("kochi", "Kochi"), ("tamil nadu", "Tamil Nadu"),
    ]:
        if re.search(rf"\b{re.escape(city_kw)}\b", low):
            filters["country"] = "India"
            filters["city"] = city_label
            break

    if "country" not in filters:
        for needle, country in COUNTRY_HINTS:
            if needle not in {"global", "worldwide", "anywhere", "remote"} and re.search(rf"\b{re.escape(needle)}\b", low):
                filters["country"] = country
                break

    m_days = re.search(r"(?:last|within)\s+(\d{1,2})\s+days?", low)
    if m_days:
        filters["max_age_days"] = max(1, min(90, int(m_days.group(1))))
    elif "24 hours" in low or "today" in low:
        filters["max_age_days"] = 1

    m_sal = re.search(r"\$?(\d{2,3})\s*k", low)
    if m_sal:
        filters["min_salary_usd"] = int(m_sal.group(1)) * 1000

    stop = {
        "find", "show", "me", "jobs", "job", "for", "in", "with", "that", "and", "or", "posted",
        "within", "the", "a", "an", "remote", "hybrid", "onsite", "visa", "sponsorship", "sponsor",
        "last", "days", "day", "hours", "today", "salary", "disclosed", "above", "over", "under",
        "roles", "role", "opportunities", "openings", "entry", "level", "senior", "junior",
        "fresher", "freshers", "no", "experience", "requiring", "intern", "interns", "internship",
        "internships", "graduate", "graduates", "trainee", "stipend", "paid", "tamil", "nadu",
        "chennai", "coimbatore", "madurai", "bengaluru", "bangalore", "hyderabad", "mumbai",
        "pune", "delhi", "noida", "gurugram", "gurgaon", "kochi",
    }
    country_lower = (filters.get("country") or "").lower()
    tokens = [t for t in re.findall(r"[a-z0-9\+\.#]+", low) if t not in stop and not t.isdigit() and t != country_lower]
    if tokens:
        filters["q"] = " ".join(tokens[:6])
    return filters
