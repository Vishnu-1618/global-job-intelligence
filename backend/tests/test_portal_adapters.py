from unittest.mock import patch

from app.connectors.portal_adapters import (
    ALL_PORTAL_ADAPTERS,
    FreshersworldAdapter,
    InternshalaAdapter,
    LinkedInAdapter,
    IndeedIndiaAdapter,
    content_hash,
    parse_rss_jobs,
)


def test_all_15_independent_portal_adapters_registered():
    assert len(ALL_PORTAL_ADAPTERS) == 15
    names = {cls().name for cls in ALL_PORTAL_ADAPTERS}
    for expected in [
        "LinkedIn Jobs", "Indeed India", "Naukri", "Glassdoor", "Foundit",
        "Shine", "Internshala", "Freshersworld", "TimesJobs", "Hirist",
        "Instahyre", "Cutshort", "Wellfound", "Apna", "WorkIndia",
    ]:
        assert expected in names


def test_content_hash_detects_changes():
    h1 = content_hash("Python Intern", "Build FastAPI services", "Chennai")
    h2 = content_hash("Python Intern", "Build FastAPI services", "Chennai")
    h3 = content_hash("Python Intern", "Build Django services", "Chennai")
    assert h1 == h2
    assert h1 != h3


def test_parse_rss_filters_malformed_template_items():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Feed</title>
      <item>
        <title><![CDATA[#&#33;job_role!# Opening]]></title>
        <link>https://www.freshersworld.com/jobs/bad</link>
        <description>Template bug</description>
      </item>
      <item>
        <title>Python Developer Fresher</title>
        <link>https://www.freshersworld.com/jobs/python-fresher-1</link>
        <description>Open for 2026 graduates in Chennai.</description>
      </item>
    </channel></rss>"""
    xml_fixed = xml.replace("#&#33;job_role!#", "#!job_role!#")
    items = parse_rss_jobs(xml_fixed, "Freshersworld", "https://www.freshersworld.com")
    assert len(items) == 1
    assert items[0]["title"] == "Python Developer Fresher"
    assert items[0]["url"] == "https://www.freshersworld.com/jobs/python-fresher-1"


def test_linkedin_stops_immediately_on_robots_disallow():
    adapter = LinkedInAdapter()
    with patch.object(adapter, "check_robots", return_value=False):
        res = adapter.discover()
        assert res.status == "RESTRICTED"
        assert res.robots_allowed is False
        assert res.fetched == 0


def test_indeed_stops_immediately_on_403_no_retry():
    adapter = IndeedIndiaAdapter()
    calls = []
    def fake_fetch(url, **kwargs):
        calls.append(url)
        return {"status": "RESTRICTED", "http_status": 403, "text": ""}
    with patch.object(adapter, "check_robots", return_value=True), \
         patch("app.connectors.portal_adapters.fetch_static_with_conditional", side_effect=fake_fetch):
        res = adapter.discover()
        assert res.status == "RESTRICTED"
        assert res.http_status == 403
        assert len(calls) == 1  # circuit-breaker: zero retries on 403


def test_internshala_extracts_valid_jsonld_jobposting():
    html = """
    <html><head><script type="application/ld+json">
    {"@type":"JobPosting","title":"AI Intern","description":"Fresher Python intern","hiringOrganization":{"name":"Startup TN"},"jobLocation":{"address":{"addressLocality":"Coimbatore","addressRegion":"Tamil Nadu","addressCountry":"IN"}},"url":"https://internshala.com/internship/detail/123"}
    </script></head></html>
    """
    adapter = InternshalaAdapter()
    with patch.object(adapter, "check_robots", return_value=True), \
         patch("app.connectors.portal_adapters.fetch_static_with_conditional", return_value={"status": "OK", "http_status": 200, "text": html}):
        res = adapter.discover()
        assert res.status == "ACTIVE"
        assert res.fetched == 1
        assert res.items[0]["company"] == "Startup TN"
        assert "Coimbatore" in res.items[0]["location"]


def test_freshersworld_handles_304_not_modified():
    adapter = FreshersworldAdapter()
    with patch.object(adapter, "check_robots", return_value=True), \
         patch("app.connectors.portal_adapters.fetch_static_with_conditional", return_value={"status": "NOT_MODIFIED", "http_status": 304, "text": ""}):
        res = adapter.discover()
        assert res.status == "NOT_MODIFIED"
        assert res.http_status == 304
