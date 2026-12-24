# Windows Scheduled Sync Guide — ApprenticeshipIndia (NAPS IT-ITeS)

Because `api.apprenticeshipindia.gov.in` blocks US/EU cloud IPs (`HTTP 403` on GitHub-hosted runners and `0` items on Render), the cleanest zero-cost way to keep India & Tamil Nadu apprenticeship jobs fresh is running `sync_naps_worker.py` twice daily on your Windows laptop using **Task Scheduler**.

## Step 1 — Set the same `INGEST_SECRET` in Render & GitHub (one time)
Generate a strong random secret locally (do **not** paste it in chat or commit it to Git):
```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
Save that **exact value** as `INGEST_SECRET` in:
1. **Render:** `global-job-intelligence-api` → **Environment** → Add `INGEST_SECRET` → Save & redeploy.
2. **GitHub:** `Vishnu-1618/global-job-intelligence` → **Settings → Secrets and variables → Actions → New repository secret** → `INGEST_SECRET`.

## Step 2 — Run the one-time Windows setup script
```powershell
cd "D:\AI-Powered Global Job Intelligence & Personal Career Assistant"
powershell -ExecutionPolicy Bypass -File .\scripts\setup_naps_scheduler.ps1
```
This script:
- Verifies Python, worker dependencies, India-IP NAPS API access, and Render backend health.
- Saves `BACKEND_URL` and `INGEST_SECRET` in **Windows User Environment Variables** (hidden input, never printed or committed).
- Registers (or replaces cleanly with **no duplicates**) the **`GlobalJobIQ-NAPS-Sync`** Task Scheduler job to run daily at **09:00 AM and 09:00 PM**.

## Step 3 — Run one authenticated test sync
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_naps_sync.ps1
```
Check safe logs (never contains secrets):
```powershell
Get-Content .\backend\logs\naps_sync.log -Tail 20
```

## Notes
- Duplicate listings are automatically consolidated or skipped by `(source_name, external_job_id)`.
- Every job still passes the strict fresher-only pre-insertion gate before entering Supabase.
- To check prerequisites without changing anything:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_naps_scheduler.ps1 -CheckOnly
```
