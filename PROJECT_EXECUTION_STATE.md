# PROJECT_EXECUTION_STATE

## Production Status — INDIA-FIRST STRICT FRESHER PLATFORM VERIFIED (Commit `8efa50a`)
- **GitHub:** `https://github.com/Vishnu-1618/global-job-intelligence` (`main`, commit `8efa50a`)
- **Vercel Frontend:** `https://global-job-intelligence-eight.vercel.app` (HTTP `200`, `GlobalJobIQ — Fresher AI Intelligence`)
- **Render Backend:** `https://global-job-intelligence-api.onrender.com` (HTTP `200`, `database_engine: "postgresql"`, `REQUIRE_POSTGRES=true`, `llm_provider: "rule_based"`)
- **Supabase PostgreSQL + pgvector:** `global-job-intelligence` (`vowalufzkxyinzldehaw`, `ap-south-1`, `ACTIVE_HEALTHY`, Postgres `17.12.0.012`, `pgvector 0.8.2`, **17/17 tables RLS enabled**)

## Verified Production Totals (Post-`8efa50a` ApprenticeshipIndia NAPS Live Ingestion)
- **`333` total fresher-only jobs** (**`294` active**, **`39` `EXPIRED`**, **`0` non-fresher rows**)
- **`156` active India fresher jobs** (**`14.2×` jump** from `11`!)
- **`4` active Tamil Nadu onsite fresher jobs** (`Hosur`: Software Programmer_V1, `Chennai` ×2: Data Entry Operator_V2 & Digital Mitra, `Madurai`: Data Entry Operator_V2) — **all with real INR stipends!**
- **`145` jobs with real disclosed INR stipends** (`0 → 145`!)
- **`228` recent ≤15d**, **`188` ≤7d**, **`50` ≤24h**, **`0` unknown posting dates**
- **`131` Internship**, **`163` Full-Time & Apprenticeship Fresher**
- **`404` source records preserved** (**`55` multi-source consolidated jobs**), **`171` official/registered employers**
- **`143` `VERIFIED` official ATS**, **`145` official Govt of India NAPS IT-ITeS listings**
- **Local vs Production AI Status:**
  - **Local machine:** `sentence-transformers` installed & verified with genuine **`all-MiniLM-L6-v2` 384-dim neural embeddings (`is_semantic: True`)**; `ollama` not installed.
  - **Render 512MB production:** `deterministic_hash_384` (`is_semantic: False`), `llm_provider: "rule_based"`, `llm_generation_active: false`, `paid_api_key_required: false`.
- **Tests:** Local `python -m pytest -v` **26/26 passed** (`test_core.py` updated to 17 connectors).

## Honest Remaining Limitations
- **5,000–10,000 fresher target & India/TN volume:** Maximized legitimate no-auth official fresher boards (**`20` → `138` active**). Under strict fresher-only filtering, `india_jobs` is `2` (`tamil_nadu_jobs: 0`). Scaling Indian fresher coverage requires authorized commercial APIs (`ADZUNA_APP_ID`/`ADZUNA_APP_KEY`, `RAPIDAPI_KEY` for JSearch, or Naukri/Internshala/LinkedIn partner APIs).
- **LLM Generation / Translation:** `pgvector 0.8.2` is installed, but `llm_generation: false` transparently reports rule-based/hybrid retrieval until optional `LLM_API_KEY` is added on Render. MyMemory free translation is rate-limited from Render's shared cloud IP.
