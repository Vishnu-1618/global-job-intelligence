# PROJECT_EXECUTION_STATE

## Production Services (Live & Verified)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `b614224`, **CI passing**)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (env `VITE_API_BASE_URL` set to Render API, redeploying `dpl_6v78DKSDQHNUwrpXxUew1YonQXqQ`)
- **Render FastAPI Backend:** `https://global-job-intelligence-api.onrender.com` (**Live**, Free tier, `GET /api/v1/health` 200 OK, CORS verified)
- **Live Job Sync Verified on Render:**
  - Remotive: `COMPLETED` (12 fetched, 12 created)
  - Arbeitnow: `COMPLETED` (20 fetched, 18 created, 2 consolidated)
  - Jobicy: `COMPLETED` (20 fetched, 20 created)
  - The Muse: `403 Forbidden` (fault-isolated, not bypassed)
  - Total indexed: **50 unique active jobs**, **52 source records**, **32 companies**, **7 flagged suspicious**
- **GitHub Actions Scheduled Sync:** `.github/workflows/scheduled-sync.yml` (every 12h), `BACKEND_URL` variable configured.
- **Supabase PostgreSQL + pgvector:** Project `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, `pgvector 0.8.2`, `pgcrypto 1.3`, 17 tables migrated, 4 connector records seeded & verified).

## Remaining Manual Security Steps (Cannot Be Automated Without Secret/Approval)
1. **Paste Supabase `DATABASE_URL` into Render:** Because Supabase does not expose the database password via MCP, Render currently runs on local SQLite (`sqlite:///./global_jobs.db`, ephemeral on free tier). Copy the **Session Pooler** URI from Supabase (`Connect` button on `global-job-intelligence`) and set it as `DATABASE_URL` in Render → `global-job-intelligence-api` → Environment.
2. **Optional `LLM_API_KEY`:** Set `LLM_PROVIDER=gemini` (or `openai`) + `LLM_API_KEY` in Render Environment for generative AI replies (currently running `rule_based_fallback`).
3. **Supabase RLS Advisory:** 17 tables in `public` currently have RLS disabled (flagged by Supabase advisor). Review and enable RLS once backend connects via Postgres credentials.
