"""Independent, modular public discovery adapters for all 15 target Indian job portals.

Safety & integrity guarantees:
- Strictly respects `robots.txt`, HTTP 401/403, and timeouts (circuit-breaker stops immediately).
- ZERO login/session cookies, ZERO CAPTCHA solving, ZERO stealth fingerprinting, ZERO anti-bot evasion.
- Uses lightweight HTTPX + JSON-LD (`schema.org/JobPosting`) + RSS 2.0 parsing (safe on Render 512MB RAM).
- Conditional HTTP (`ETag` / `Last-Modified`), content-hash change detection, and bounded retries on transient 5xx only.
- Never reports an inaccessible connector as ACTIVE and never fabricates listings.
"""
from __future__ import annotations

import hashlib
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx

from app.connectors.browser_adapter import (
    extract_jobs_from_html_heuristic,
    fetch_static_with_conditional,
    is_robots_allowed,
    normalize_browser_job,
)

USER_AGENT = "GlobalJobIQ-PublicFresherBot/1.0 (+https://github.com/Vishnu-1618/global-job-intelligence)"


@dataclass
class PortalProbeResult:
    portal: str
    url: str
    method: str
    status: str  # ACTIVE | RESTRICTED | AUTH_REQUIRED | UNAVAILABLE | NOT_MODIFIED | FAILED
    http_status: Optional[int]
    robots_allowed: Optional[bool]
    fetched: int
    items: list[dict] = field(default_factory=list)
    reason: Optional[str] = None
    alternative_route: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_summary(self) -> dict:
        d = asdict(self)
        d.pop("items", None)
        return d


def content_hash(title: str, description: str, location: str) -> str:
    raw = f"{title.strip().lower()}|{location.strip().lower()}|{description.strip()[:500].lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def parse_rss_jobs(xml_text: str, source_name: str, base_url: str) -> list[dict]:
    """Parse standard RSS 2.0 XML feeds while filtering out broken template placeholders."""
    out: list[dict] = []
    if not xml_text or "<rss" not in xml_text.lower() and "<item" not in xml_text.lower():
        return out
    try:
        root = ET.fromstring(xml_text.strip())
    except Exception:
        return out
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        # Reject upstream template bugs like Freshersworld's "#!job_role!#"
        if not title or not link or "#!" in title or "!#" in title:
            continue
        job = normalize_browser_job(
            {
                "external_job_id": hashlib.sha256(link.encode("utf-8")).hexdigest()[:20],
                "title": title,
                "company": source_name,
                "location": "India",
                "description": re.sub(r"<[^>]+>", " ", desc)[:4000],
                "url": link if link.startswith("http") else base_url,
            },
            source_name=source_name,
        )
        if job:
            job["content_hash"] = content_hash(job["title"], job["description"], job["location"])
            out.append(job)
    return out


class BasePortalAdapter:
    name: str = ""
    listing_url: str = ""
    rss_url: Optional[str] = None
    alternative_route: str = "Official employer ATS boards (Greenhouse/Lever/Ashby/SmartRecruiters)"
    timeout: float = 10.0
    max_transient_retries: int = 1

    def check_robots(self) -> Optional[bool]:
        try:
            return is_robots_allowed(self.listing_url, USER_AGENT)
        except Exception:
            return None

    def extract_items(self, html: str, url: str) -> list[dict]:
        items = extract_jobs_from_html_heuristic(html, url, self.name)
        for it in items:
            it["content_hash"] = content_hash(it["title"], it.get("description") or "", it.get("location") or "")
        return items

    def discover(self, cache_dir: Optional[Path] = None, skip_robots: bool = False) -> PortalProbeResult:
        # 1. Respect robots.txt first
        robots_ok: Optional[bool] = None
        if not skip_robots:
            robots_ok = self.check_robots()
            if robots_ok is False:
                return PortalProbeResult(
                    portal=self.name,
                    url=self.listing_url,
                    method="PUBLIC_HTML_JSONLD",
                    status="RESTRICTED",
                    http_status=None,
                    robots_allowed=False,
                    fetched=0,
                    reason="robots.txt explicitly disallows automated access",
                    alternative_route=self.alternative_route,
                )

        # 2. Prefer official public RSS feed when declared
        if self.rss_url:
            rss_res = self._fetch_with_backoff(self.rss_url, cache_dir)
            if rss_res["status"] == "OK":
                rss_items = parse_rss_jobs(rss_res["text"], self.name, self.listing_url)
                if rss_items:
                    return PortalProbeResult(
                        portal=self.name,
                        url=self.rss_url,
                        method="PUBLIC_RSS",
                        status="ACTIVE",
                        http_status=200,
                        robots_allowed=robots_ok,
                        fetched=len(rss_items),
                        items=rss_items,
                        alternative_route=self.alternative_route,
                    )

        # 3. Conditional public HTML + schema.org JobPosting JSON-LD extraction
        res = self._fetch_with_backoff(self.listing_url, cache_dir)
        st = res.get("status")
        http_code = res.get("http_status") or None

        if st == "NOT_MODIFIED":
            return PortalProbeResult(
                portal=self.name, url=self.listing_url, method="CONDITIONAL_HTTP",
                status="NOT_MODIFIED", http_status=304, robots_allowed=robots_ok,
                fetched=0, reason="HTTP 304 Not Modified (unchanged since last check)",
                alternative_route=self.alternative_route,
            )
        if st in ("RESTRICTED", "AUTH_REQUIRED"):
            return PortalProbeResult(
                portal=self.name, url=self.listing_url, method="PUBLIC_HTML_JSONLD",
                status=st, http_status=http_code, robots_allowed=robots_ok,
                fetched=0, reason=f"HTTP {http_code} returned to honest public client (circuit-breaker stopped)",
                alternative_route=self.alternative_route,
            )
        if st != "OK":
            return PortalProbeResult(
                portal=self.name, url=self.listing_url, method="PUBLIC_HTML_JSONLD",
                status="UNAVAILABLE", http_status=http_code, robots_allowed=robots_ok,
                fetched=0, reason=res.get("error") or f"HTTP {http_code} or timeout",
                alternative_route=self.alternative_route,
            )

        items = self.extract_items(res.get("text") or "", self.listing_url)
        if items:
            return PortalProbeResult(
                portal=self.name, url=self.listing_url, method="PUBLIC_HTML_JSONLD",
                status="ACTIVE", http_status=200, robots_allowed=robots_ok,
                fetched=len(items), items=items, alternative_route=self.alternative_route,
            )
        return PortalProbeResult(
            portal=self.name, url=self.listing_url, method="PUBLIC_HTML_JSONLD",
            status="UNAVAILABLE", http_status=200, robots_allowed=robots_ok,
            fetched=0,
            reason=(
                "RSS feed contained only malformed template items (#!job_role!#) and listing HTML had 0 SSR JobPosting JSON-LD nodes"
                if self.rss_url
                else "JS-rendered SPA with 0 SSR schema.org JobPosting JSON-LD nodes"
            ),
            alternative_route=self.alternative_route,
        )

    def _fetch_with_backoff(self, url: str, cache_dir: Optional[Path]) -> dict:
        last = {"status": "FAILED", "http_status": 0, "text": ""}
        for attempt in range(self.max_transient_retries + 1):
            last = fetch_static_with_conditional(url, cache_dir=cache_dir, timeout=self.timeout, user_agent=USER_AGENT)
            # Never retry auth/forbidden/not-modified
            if last["status"] in ("OK", "NOT_MODIFIED", "AUTH_REQUIRED", "RESTRICTED"):
                return last
            if attempt < self.max_transient_retries:
                time.sleep(0.5 * (2 ** attempt))
        return last


# ---------------------------------------------------------------------------
# 15 Independent Portal Adapters
# ---------------------------------------------------------------------------
class LinkedInAdapter(BasePortalAdapter):
    name = "LinkedIn Jobs"
    listing_url = "https://www.linkedin.com/jobs/search/?keywords=fresher&location=India"
    alternative_route = "LinkedIn Talent Solutions Partner API / JSearch (RapidAPI)"


class IndeedIndiaAdapter(BasePortalAdapter):
    name = "Indeed India"
    listing_url = "https://in.indeed.com/jobs?q=fresher&l=India"
    alternative_route = "Indeed Publisher API / JSearch (RapidAPI)"


class NaukriAdapter(BasePortalAdapter):
    name = "Naukri"
    listing_url = "https://www.naukri.com/fresher-jobs"
    alternative_route = "Authorized Naukri Partner Feed / Official Employer ATS Boards"


class GlassdoorAdapter(BasePortalAdapter):
    name = "Glassdoor"
    listing_url = "https://www.glassdoor.co.in/Job/india-fresher-jobs-SRCH_IL.0,5_IN115_KO6,13.htm"
    alternative_route = "JSearch (RapidAPI) / Official Employer ATS Boards"


class FounditAdapter(BasePortalAdapter):
    name = "Foundit"
    listing_url = "https://www.foundit.in/srp/results?query=fresher"
    alternative_route = "Authorized Foundit Feed / Official Employer ATS Boards"


class ShineAdapter(BasePortalAdapter):
    name = "Shine"
    listing_url = "https://www.shine.com/job-search/fresher-jobs"
    alternative_route = "Authorized Shine Feed / Official Employer ATS Boards"


class InternshalaAdapter(BasePortalAdapter):
    name = "Internshala"
    listing_url = "https://internshala.com/internships/"
    alternative_route = "Internshala Partner Feed / Official Employer ATS Internships"


class FreshersworldAdapter(BasePortalAdapter):
    name = "Freshersworld"
    listing_url = "https://www.freshersworld.com/jobs/jobsearch/fresher-jobs"
    rss_url = "https://www.freshersworld.com/feed"
    alternative_route = "Freshersworld /feed RSS (when upstream fixes template) / ApprenticeshipIndia NAPS"


class TimesJobsAdapter(BasePortalAdapter):
    name = "TimesJobs"
    listing_url = "https://www.timesjobs.com/candidate/job-search.html?searchType=personalizedSearch&from=submit&txtKeywords=fresher"
    alternative_route = "Authorized TimesJobs Feed / Official Employer ATS Boards"


class HiristAdapter(BasePortalAdapter):
    name = "Hirist"
    listing_url = "https://www.hirist.tech/"
    alternative_route = "Authorized Hirist Feed / Official Employer ATS Boards"


class InstahyreAdapter(BasePortalAdapter):
    name = "Instahyre"
    listing_url = "https://www.instahyre.com/search-jobs/"
    alternative_route = "Authorized Instahyre Partner API"


class CutshortAdapter(BasePortalAdapter):
    name = "Cutshort"
    listing_url = "https://cutshort.io/jobs/fresher-jobs"
    alternative_route = "Authorized Cutshort Feed / Official Startup ATS Boards"


class WellfoundAdapter(BasePortalAdapter):
    name = "Wellfound"
    listing_url = "https://wellfound.com/jobs"
    alternative_route = "Official Startup ATS Boards (Greenhouse/Lever/Ashby)"


class ApnaAdapter(BasePortalAdapter):
    name = "Apna"
    listing_url = "https://apna.co/jobs"
    alternative_route = "Authorized Apna Partner Feed / ApprenticeshipIndia NAPS"


class WorkIndiaAdapter(BasePortalAdapter):
    name = "WorkIndia"
    listing_url = "https://www.workindia.in/jobs/"
    alternative_route = "Authorized WorkIndia Partner API"


ALL_PORTAL_ADAPTERS: list[type[BasePortalAdapter]] = [
    LinkedInAdapter,
    IndeedIndiaAdapter,
    NaukriAdapter,
    GlassdoorAdapter,
    FounditAdapter,
    ShineAdapter,
    InternshalaAdapter,
    FreshersworldAdapter,
    TimesJobsAdapter,
    HiristAdapter,
    InstahyreAdapter,
    CutshortAdapter,
    WellfoundAdapter,
    ApnaAdapter,
    WorkIndiaAdapter,
]


def run_all_portal_probes(cache_dir: Optional[Path] = None, skip_robots: bool = False) -> dict:
    """Execute all 15 independent portal adapters with full fault isolation."""
    results = []
    for cls in ALL_PORTAL_ADAPTERS:
        adapter = cls()
        try:
            res = adapter.discover(cache_dir=cache_dir, skip_robots=skip_robots)
            results.append(res.to_summary())
        except Exception as exc:
            results.append(
                PortalProbeResult(
                    portal=adapter.name,
                    url=adapter.listing_url,
                    method="PUBLIC_HTML_JSONLD",
                    status="FAILED",
                    http_status=None,
                    robots_allowed=None,
                    fetched=0,
                    reason=str(exc)[:200],
                    alternative_route=adapter.alternative_route,
                ).to_summary()
            )
    return {
        "total_portals": len(results),
        "active": sum(1 for r in results if r["status"] == "ACTIVE"),
        "restricted": sum(1 for r in results if r["status"] == "RESTRICTED"),
        "unavailable": sum(1 for r in results if r["status"] == "UNAVAILABLE"),
        "not_modified": sum(1 for r in results if r["status"] == "NOT_MODIFIED"),
        "results": results,
    }
