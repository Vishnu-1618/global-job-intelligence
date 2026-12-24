# PROJECT_EXECUTION_STATE

## Production Status — VERIFIED & LIVE (Commit `57a9d54`)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `57a9d54`)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (HTTP `200`, `FastAPI Backend Live`)
- **Render Backend:** `https://global-job-intelligence-api.onrender.com` (HTTP `200`, `database_engine: "postgresql"`, `REQUIRE_POSTGRES=true`)
- **Supabase PostgreSQL + pgvector:** `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, Postgres `17.12.0.012`, `pgvector 0.8.2`, **17/17 tables RLS enabled**)
- **Scheduled Sync:** `.github/workflows/scheduled-sync.yml` (every 12h per-source across all **11 active connectors** — confirmed running automatically!)

## Verified Live Production Totals
- **`393` total jobs** (**`364` active**, **`29` `EXPIRED`**)
- **`482` source records preserved** (**`89` cross-source duplicates consolidated**)
- **`154` companies**, **`326` last 15d (`MATCH=True` with `/jobs?max_age_days=15`)**, **`259` last 7d**, **`169` last 24h**, **`0` unknown posting dates**
- **`101` active India-based jobs (`104` total — #1 country)**, **`3` real `VERIFIED` Tamil Nadu (Coimbatore) Bosch jobs**, **`197` remote jobs**
- **`33` active fresher-friendly jobs** (**`15` internships**, **`16` entry level**, **`2` graduate/trainee**), **`154` `VERIFIED`**, **`205` `PARTIALLY_VERIFIED`**, **`5` `SUSPICIOUS`**, **`24` published salaries**, **`4` visa sponsorship stated**

## 11 Working Permitted Connectors
Arbeitnow (65), Jobicy (65), SmartRecruiters (60), Greenhouse India (60), Ashby (46), Jobicy Global (45), Himalayas (40), Greenhouse (34), Lever (30), Jobicy India (25), Remotive (12).

## Adapters / Restricted Sources (Never Falsely Marked Active)
- **Adzuna:** Ready adapter (`ADZUNA_APP_ID`, `ADZUNA_APP_KEY`), status `AUTH_REQUIRED`
- **JSearch / RapidAPI:** Ready adapter config (`RAPIDAPI_KEY`), status `AUTH_REQUIRED`
- **The Muse:** `403 Forbidden`, disabled & fault-isolated
- **LinkedIn / Indeed / Naukri / Glassdoor / Foundit / Shine / Internshala / Freshersworld / TimesJobs / Hirist / Instahyre / Cutshort / Wellfound:** Not scraped or bypassed (require authorized partner APIs).

## Major UX Upgrades Delivered
- **Distinct `GlobalSearchPage` (`/search`) vs `Discover Jobs` (`/jobs`):** Natural-language hero, example queries, live **Query Interpretation chips**, **Save Search**, and distinct discovery flow.
- **Clickable Dashboard KPIs & `Jobs by Experience Level` chart:** Every KPI card links directly to its exact filtered `/jobs?...` view.
- **Strict 15-Day Filter:** Unknown posting dates excluded from recent counts (`Dashboard recent_15d_jobs=326 == /jobs?max_age_days=15 total=326`).
- **Tests:** Local `pytest -v` **8/8 passed**; `tsc -b` + `vite build` **0 errors**.
