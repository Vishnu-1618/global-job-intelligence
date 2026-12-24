# PROJECT_EXECUTION_STATE

## Final Production Status — VERIFIED & LIVE (Commit `80a530e`)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `80a530e`, CI passing)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (HTTP `200`, `FastAPI Backend Live`)
- **Render Backend:** `https://global-job-intelligence-api.onrender.com` (HTTP `200`, `database_engine: "postgresql"`, `REQUIRE_POSTGRES=true`)
- **Supabase PostgreSQL + pgvector:** `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, Postgres `17.12.0.012`, `pgvector 0.8.2`, **17/17 tables RLS enabled**)
- **Scheduled Sync:** `.github/workflows/scheduled-sync.yml` (every 12h per-source across all **10 active connectors**)

## Verified Production Totals (Supabase PostgreSQL)
- **`271` total jobs** (**`242` active**, **`29` `EXPIRED`** auto-detected)
- **`328` source records preserved** (**`57` duplicates consolidated**)
- **`98` companies**, **`210` last 15d**, **`164` last 7d**, **`110` last 24h**
- **Fresher & India priority:** **`26` active fresher/entry-level jobs** (**`14` active internships**, **`12` entry level**, **`6` graduate/trainee** total), **`55` active India jobs (`58` total — #1 country)**, **`145` remote jobs**
- **Verification:** **`108` `VERIFIED`** (official Greenhouse, Ashby, Lever boards), **`130` `PARTIALLY_VERIFIED`**, **`29` `EXPIRED`**, **`4` `SUSPICIOUS`**
- **Salaries:** **`18` published salaries** (INR/LPA & hourly `/hr` formatting implemented)
- **10/10 working connectors:** Greenhouse India (60), Ashby (45), Jobicy (35), Arbeitnow (35), Greenhouse (34), Jobicy Global (32), Lever (30), Jobicy India (25), Himalayas (20), Remotive (12)
- **Blocked/restricted (not scraped):** The Muse (`403 Forbidden`), LinkedIn, Indeed, Naukri, Glassdoor, Foundit, Shine, Wellfound, Internshala, Freshersworld, TimesJobs, Hirist, Instahyre, Adzuna, JSearch/RapidAPI (require authorized API keys/partnerships).

## Honest Remaining Limitations
- **Tamil Nadu tier-2 cities** (`Chennai`, `Coimbatore`, `Madurai`): Public no-auth global/ATS APIs return mainly Bengaluru/Gurugram/Hyderabad/Remote-India listings; deeper Tamil Nadu coverage requires authorized commercial Indian job-board APIs.
- **Inline translation & generative AI:** MyMemory worked locally (`HTTP 200`) but returned `unavailable` from Render's shared egress IP; chat/inline translation run in honest fallback mode until optional `LLM_PROVIDER` + `LLM_API_KEY` are added in Render Environment.
- **Guest user state:** Saved jobs, applications, and pasted resumes use `localStorage` for guests (JWT auth backend endpoints ready for accounts).
