"""Permitted public-page Playwright browser ingestion adapter.

Design principles:
- Runs safely as a standalone GitHub Actions / local scheduled worker so Render's
  free-tier memory is never exhausted by Chromium.
- Strictly respects robots.txt, timeouts, rate limits, and exponential backoff.
- ZERO CAPTCHA bypass, ZERO auth bypass, ZERO stealth fingerprinting, ZERO proxy rotation.
- Fails gracefully and returns empty list when Playwright is not installed or a site blocks access.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

logger = logging.getLogger(__name__)


@dataclass
class BrowserSourceConfig:
    name: str
    start_url: str
    enabled: bool = True
    max_pages: int = 2
    timeout_ms: int = 20000
    rate_limit_seconds: float = 2.0
    max_retries: int = 2
    cache_ttl_seconds: int = 3600
    next_selector: Optional[str] = None
    card_selector: str = "article, .job-card, [data-job-id]"
    headers: dict[str, str] = field(default_factory=lambda: {
        "User-Agent": "GlobalJobIQ-PublicFresherBot/1.0 (+https://github.com/Vishnu-1618/global-job-intelligence)"
    })


def fetch_static_with_conditional(
    url: str,
    cache_dir: Optional[Path] = None,
    timeout: float = 15.0,
    user_agent: str = "GlobalJobIQ-PublicFresherBot/1.0",
) -> dict:
    """Conditional HTTP GET using ETag / Last-Modified headers for low-bandwidth incremental sync.
    Immediately stops on 401/403 and marks source RESTRICTED / AUTH_REQUIRED (no bypass/retry).
    """
    headers = {"User-Agent": user_agent}
    meta_fp = _cache_path(cache_dir, f"meta:{url}") if cache_dir else None
    if meta_fp and meta_fp.exists():
        try:
            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
            if meta.get("etag"):
                headers["If-None-Match"] = meta["etag"]
            if meta.get("last_modified"):
                headers["If-Modified-Since"] = meta["last_modified"]
        except Exception:
            pass
    try:
        r = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
        if r.status_code == 304:
            return {"status": "NOT_MODIFIED", "http_status": 304, "text": ""}
        if r.status_code == 401:
            return {"status": "AUTH_REQUIRED", "http_status": 401, "text": ""}
        if r.status_code == 403:
            return {"status": "RESTRICTED", "http_status": 403, "text": ""}
        if r.status_code >= 400:
            return {"status": "FAILED", "http_status": r.status_code, "text": ""}
        if meta_fp:
            try:
                meta_fp.parent.mkdir(parents=True, exist_ok=True)
                meta_fp.write_text(
                    json.dumps({
                        "etag": r.headers.get("etag"),
                        "last_modified": r.headers.get("last-modified"),
                        "ts": time.time(),
                    }),
                    encoding="utf-8",
                )
            except Exception:
                pass
        return {"status": "OK", "http_status": r.status_code, "text": r.text}
    except Exception as exc:
        return {"status": "FAILED", "http_status": 0, "error": str(exc)[:200], "text": ""}


def is_robots_allowed(url: str, user_agent: str = "GlobalJobIQ-PublicFresherBot") -> bool:
    """Check target site's robots.txt before automated fetching. Defaults to False on 403/disallow."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        r = httpx.get(robots_url, timeout=8, headers={"User-Agent": user_agent})
        if r.status_code in (401, 403):
            return False
        if r.status_code >= 400:
            # No robots.txt published -> conservatively allow public page access
            return True
        rp.parse(r.text.splitlines())
        return rp.can_fetch(user_agent, url)
    except Exception:
        return False


def _cache_path(cache_dir: Path, key: str) -> Path:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return cache_dir / f"{digest}.json"


def load_cached_items(cache_dir: Optional[Path], key: str, ttl_seconds: int) -> Optional[list[dict]]:
    if not cache_dir:
        return None
    fp = _cache_path(cache_dir, key)
    if not fp.exists():
        return None
    try:
        payload = json.loads(fp.read_text(encoding="utf-8"))
        if time.time() - payload.get("ts", 0) <= ttl_seconds:
            return payload.get("items")
    except Exception:
        return None
    return None


def save_cached_items(cache_dir: Optional[Path], key: str, items: list[dict]) -> None:
    if not cache_dir:
        return
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        _cache_path(cache_dir, key).write_text(
            json.dumps({"ts": time.time(), "items": items}, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def normalize_browser_job(raw: dict, source_name: str) -> Optional[dict]:
    """Normalize structured extraction from a permitted public job page into GlobalJobIQ schema."""
    title = (raw.get("title") or "").strip()
    url = (raw.get("url") or "").strip()
    if not title or not url:
        return None
    company = (raw.get("company") or "Unknown").strip()
    location = (raw.get("location") or "India").strip()
    description = (raw.get("description") or "").strip()
    emp_type = (raw.get("employment_type") or ("INTERNSHIP" if "intern" in title.lower() else "FULL_TIME")).upper().replace(" ", "_").replace("-", "_")
    ext_id = str(raw.get("external_job_id") or hashlib.sha256(url.encode("utf-8")).hexdigest()[:20])
    return {
        "source_name": source_name,
        "external_job_id": ext_id,
        "title": title,
        "company": company,
        "company_logo": raw.get("company_logo"),
        "location": location,
        "remote": "remote" in location.lower(),
        "employment_type": emp_type,
        "raw_category": raw.get("category") or "",
        "description": description or f"Public {company} opening discovered via {source_name} ({location}). View full details on the original listing.",
        "raw_salary": raw.get("raw_salary"),
        "url": url,
        "posted_at": raw.get("posted_at"),
        "explicit_visa": None,
    }


def extract_jobs_from_html_heuristic(html: str, base_url: str, source_name: str) -> list[dict]:
    """Lightweight HTML extractor for testing/offline parsing of permitted public career pages (JSON-LD JobPosting)."""
    import re
    results: list[dict] = []
    # Prefer structured schema.org JobPosting JSON-LD (cleanest, officially published for indexing)
    for match in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I):
        blob = match.group(1).strip()
        try:
            data = json.loads(blob)
        except Exception:
            continue
        nodes = data if isinstance(data, list) else (data.get("@graph", [data]) if isinstance(data, dict) else [])
        for node in nodes:
            if not isinstance(node, dict) or node.get("@type") != "JobPosting":
                continue
            org = node.get("hiringOrganization") or {}
            loc = node.get("jobLocation") or {}
            if isinstance(loc, list):
                loc = loc[0] if loc else {}
            addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
            loc_str = ", ".join(p for p in [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")] if p) or "India"
            item = normalize_browser_job({
                "external_job_id": node.get("identifier", {}).get("value") if isinstance(node.get("identifier"), dict) else None,
                "title": node.get("title"),
                "company": org.get("name") if isinstance(org, dict) else str(org),
                "location": loc_str,
                "employment_type": node.get("employmentType") if isinstance(node.get("employmentType"), str) else "FULL_TIME",
                "description": node.get("description") or "",
                "url": node.get("url") or base_url,
                "posted_at": None,
            }, source_name)
            if item:
                results.append(item)
    return results


async def fetch_with_playwright(
    config: BrowserSourceConfig,
    extractor: Optional[Callable[[str, str, str], list[dict]]] = None,
    cache_dir: Optional[Path] = None,
    check_robots: bool = True,
) -> dict:
    """Fetch public job listings using Playwright when installed & permitted.

    Returns health dict: {source, status, items, reason, pages_visited}.
    """
    if not config.enabled:
        return {"source": config.name, "status": "DISABLED", "items": [], "reason": "Disabled in config", "pages_visited": 0}

    cached = load_cached_items(cache_dir, config.start_url, config.cache_ttl_seconds)
    if cached is not None:
        return {"source": config.name, "status": "CACHED", "items": cached, "reason": "Served from cache", "pages_visited": 0}

    if check_robots and not is_robots_allowed(config.start_url):
        return {"source": config.name, "status": "BLOCKED_ROBOTS", "items": [], "reason": "robots.txt disallows automated access", "pages_visited": 0}

    try:
        from playwright.async_api import async_playwright  # type: ignore
    except ImportError:
        return {"source": config.name, "status": "UNAVAILABLE", "items": [], "reason": "playwright not installed in this runtime (use GitHub Actions worker)", "pages_visited": 0}

    parse_fn = extractor or extract_jobs_from_html_heuristic
    collected: list[dict] = []
    pages_visited = 0
    last_error: Optional[str] = None

    for attempt in range(config.max_retries + 1):
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(extra_http_headers=config.headers)
                page = await context.new_page()
                page.set_default_timeout(config.timeout_ms)
                await page.goto(config.start_url, wait_until="domcontentloaded")
                for _ in range(max(1, config.max_pages)):
                    pages_visited += 1
                    html = await page.content()
                    collected.extend(parse_fn(html, page.url, config.name))
                    if not config.next_selector:
                        break
                    btn = page.locator(config.next_selector).first
                    if await btn.count() == 0 or not await btn.is_visible():
                        break
                    await asyncio.sleep(config.rate_limit_seconds)
                    await btn.click()
                    await page.wait_for_load_state("domcontentloaded")
                await browser.close()
            save_cached_items(cache_dir, config.start_url, collected)
            return {"source": config.name, "status": "COMPLETED", "items": collected, "reason": None, "pages_visited": pages_visited}
        except Exception as exc:
            last_error = str(exc)[:300]
            if attempt < config.max_retries:
                await asyncio.sleep(min(10.0, (2 ** attempt) * config.rate_limit_seconds))

    return {"source": config.name, "status": "FAILED", "items": [], "reason": last_error, "pages_visited": pages_visited}
