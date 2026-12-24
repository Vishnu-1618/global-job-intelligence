"""Scheduled worker for official Government of India ApprenticeshipIndia (NAPS IT-ITeS) sync.

Usage (India-IP self-hosted runner, Windows Task Scheduler, or GitHub Actions):
    BACKEND_URL=https://global-job-intelligence-api.onrender.com \
    INGEST_SECRET=<secret> \
    python -m scripts.sync_naps_worker --limit 150
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.connectors.job_sources import fetch_apprenticeship_india  # noqa: E402


async def run(limit: int, batch_size: int = 50) -> int:
    backend = (os.getenv("BACKEND_URL") or "").strip().rstrip("/")
    secret = (os.getenv("INGEST_SECRET") or "").strip()
    if not backend:
        print("BACKEND_URL is not set. Exiting cleanly without posting.")
        return 0
    if not secret:
        print("ERROR: INGEST_SECRET is not set. Refusing to send unauthenticated batch.")
        return 2

    items = await fetch_apprenticeship_india(limit=limit)
    if not items:
        print("INFO: api.apprenticeshipindia.gov.in returned 0 items (likely non-India cloud IP restriction). Nothing ingested.")
        return 0

    payload_items = []
    for it in items:
        row = {
            "external_job_id": str(it["external_job_id"]),
            "title": it["title"],
            "company": it["company"],
            "location": it.get("location") or "India",
            "remote": bool(it.get("remote")),
            "employment_type": it.get("employment_type") or "APPRENTICESHIP",
            "raw_category": it.get("raw_category") or "",
            "description": it.get("description") or "",
            "raw_salary": it.get("raw_salary"),
            "salary_min": it.get("salary_min"),
            "salary_max": it.get("salary_max"),
            "salary_currency": it.get("salary_currency") or "INR",
            "url": it["url"],
            "posted_at": it["posted_at"].isoformat() if it.get("posted_at") else None,
        }
        payload_items.append(row)

    headers = {"X-Ingest-Secret": secret, "Content-Type": "application/json"}
    endpoint = f"{backend}/api/v1/sources/ingest-batch"
    totals = {"created": 0, "consolidated": 0, "updated": 0, "rejected": 0}
    async with httpx.AsyncClient(timeout=120) as client:
        for i in range(0, len(payload_items), batch_size):
            batch = payload_items[i : i + batch_size]
            r = await client.post(endpoint, json={"source_name": "ApprenticeshipIndia", "items": batch}, headers=headers)
            if r.status_code != 200:
                print(f"Batch {i // batch_size + 1} failed: HTTP {r.status_code}")
                return 1
            d = r.json()
            totals["created"] += d.get("created", 0)
            totals["consolidated"] += d.get("consolidated", 0)
            totals["updated"] += d.get("updated", 0)
            totals["rejected"] += d.get("rejected_experienced", 0) + d.get("rejected_unclear", 0)
            print(f"Batch {i // batch_size + 1}: created={d.get('created',0)} updated={d.get('updated',0)} consolidated={d.get('consolidated',0)}")

    print(f"NAPS sync done: {totals}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync ApprenticeshipIndia (NAPS IT-ITeS) to GlobalJobIQ")
    parser.add_argument("--limit", type=int, default=150, help="Max records to fetch (default 150)")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(limit=max(1, min(300, args.limit)))))


if __name__ == "__main__":
    main()
