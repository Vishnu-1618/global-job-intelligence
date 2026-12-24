# PROJECT_EXECUTION_STATE

## Production Status — VERIFIED & LIVE (Commit `5e4d167`)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `5e4d167`, CI passing)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (HTTP `200`, `FastAPI Backend Live`)
- **Render Backend:** `https://global-job-intelligence-api.onrender.com` (HTTP `200`, `database_engine: "postgresql"`, `REQUIRE_POSTGRES=true`)
- **Supabase PostgreSQL + pgvector:** `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, Postgres `17.12.0.012`, `pgvector 0.8.2`, **17/17 tables RLS enabled**)
- **Scheduled Sync:** `.github/workflows/scheduled-sync.yml` (every 12h per-source across all **13 active connectors**)

## Verified Live Production Totals (Supabase PostgreSQL)
- **`503` total jobs** (**`474` active**, **`29` `EXPIRED`**)
- **`607` source records preserved** (**`104` cross-source duplicates consolidated**)
- **`197` companies**, **`426` last 15d** (strict `posting_date >= cutoff`), **`324` last 7d**, **`169` last 24h**, **`0` unknown dates**
- **`132` active India-based jobs (`#1 country`)**, **`3` `VERIFIED` Tamil Nadu (Coimbatore) Bosch jobs**, **`282` remote jobs**
- **`38` active fresher-friendly jobs** (**`15` active internships**), **`185` `VERIFIED`**, **`43` published salaries**, **`5` visa sponsorship stated**
- **13/13 working connectors:** Greenhouse India (100), Arbeitnow (65), Jobicy (65), SmartRecruiters (60), RemoteOK (50), Ashby (46), Jobicy Global (45), Himalayas (40), Working Nomads (35), Greenhouse (34), Lever (30), Jobicy India (25), Remotive (12)
- **New APIs verified live:** `GET /api/v1/skills/demand` (474 jobs analyzed: AI 186, Python 55, Go 68, etc.), `POST /api/v1/resumes/analyze-text` (completeness 75%, graduation year 2025, fresher role recs, missing market skills), `POST /api/v1/jobs/compare`
- **Adapters / restricted sources:** Adzuna (`ADZUNA_APP_ID`/`ADZUNA_APP_KEY`), JSearch (`RAPIDAPI_KEY`), The Muse (`403 Forbidden`), LinkedIn/Indeed/Naukri/Glassdoor/Foundit/Shine/Internshala/Freshersworld/TimesJobs/Hirist/Instahyre/Cutshort/Wellfound (not scraped/bypassed).
