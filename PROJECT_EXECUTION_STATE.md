# PROJECT_EXECUTION_STATE

## Production Status — FRESHER-ONLY PLATFORM VERIFIED & LIVE (Commit `d88da73`)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `d88da73`)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (HTTP `200`, `GlobalJobIQ — Fresher AI Intelligence`)
- **Render Backend:** `https://global-job-intelligence-api.onrender.com` (HTTP `200`, `database_engine: "postgresql"`, `REQUIRE_POSTGRES=true`)
- **Supabase PostgreSQL + pgvector:** `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, Postgres `17.12.0.012`, `pgvector 0.8.2`, **17/17 tables RLS enabled**, DB size **`16 MB`**)
- **Scheduled Sync:** `.github/workflows/scheduled-sync.yml` (every 12h per-source across all active connectors with mandatory pre-insertion fresher gate)

## Strict Fresher-Only Ingestion & Cleanup Verification
- **8-category classifier:** Accepts ONLY `FRESHER_ELIGIBLE`, `INTERNSHIP`, `GRADUATE_PROGRAMME`, `GRADUATE_TRAINEE`, `ENTRY_LEVEL_CONFIRMED`. Rejects `ENTRY_LEVEL_EXPERIENCE_REQUIRED`, `EXPERIENCED`, and `ELIGIBILITY_UNCLEAR` BEFORE database insertion.
- **Live pre-insertion gate test (`Ashby`):** `fetched: 40, created: 0, rejected_experienced: 21, rejected_unclear: 3`.
- **Database cleanup executed safely:**
  - Before: `508` total jobs (`0` user saved/application references affected)
  - Removed: **`471`** unreferenced experienced/unclear jobs
  - After: **`37` confirmed fresher-only jobs** (`20` active + `17` expired), **`47` source records preserved**, **`9` companies**, DB size **`16 MB`**
- **Live `/api/v1/jobs` breakdown (ZERO experienced jobs returned):**
  - `15 x INTERNSHIP`
  - `3 x ENTRY_LEVEL_CONFIRMED`
  - `2 x GRADUATE_TRAINEE`
- **New AI Career Feature:** `/roadmap` (**Fresher Career Roadmap & Interview Prep**) backed by `GET /api/v1/roadmap/fresher` analyzing live fresher-only skill demand (`AI: 7`, `Operations: 7`, `Communication: 4`, `Finance: 3`).
- **Tests:** Local `pytest -v` **8/8 passed** (`3.10s`); `tsc -b` + `vite build` **0 errors** (`8.60s`).

## Honest Remaining Limitations
- **Volume vs 5,000–10,000 target:** Strict fresher-only rejection honestly leaves **37 confirmed fresher records** (`20` active) from currently connected no-auth global APIs. Scaling to thousands of genuine fresher jobs requires authorized Indian fresher APIs (e.g., Adzuna, JSearch, Internshala/Naukri/LinkedIn partnerships) — never fabricated jobs or stealth scraping.
- **Embeddings / Generative LLM:** `pgvector 0.8.2` column is ready (`0` embeddings generated yet because no embedding model/API key is deployed on Render free tier 512 MB RAM). Grounded `rule_based_fallback` remains active until optional `LLM_API_KEY` is added.
