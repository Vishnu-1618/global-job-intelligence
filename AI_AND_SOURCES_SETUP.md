# GlobalJobIQ — Free AI Providers & Source Limitations

## 1. Zero-Key Default Mode (Production Safe on Render 512MB RAM)
GlobalJobIQ runs fully without paid API keys:
- **Embeddings (`backend/app/services/embeddings.py`):** 384-dimensional normalized vectors compatible with the legacy `job-scraper` repo's `Xenova/all-MiniLM-L6-v2` (`vector(384)` in Supabase pgvector). Uses deterministic feature-hashing (`deterministic_hash_384`) when `sentence-transformers` is not installed so Render memory stays low.
- **Hybrid Resume-to-Job Matching (`POST /api/v1/jobs/semantic-match`):** Combines 384-dim cosine similarity (40%), skill overlap (35%), title keyword match (15%), and fresher eligibility (10%). Always sets `llm_generated: false` transparently.
- **Assistant & Interview Prep:** Rule-based grounded answers, career roadmap (`GET /api/v1/roadmap/fresher`), and mock interview evaluation (`POST /api/v1/assistant/mock-interview`).

## 2. Optional Local LLM (Ollama on Intel i3-1115G4 / 8GB RAM)
Install Ollama locally (never on Render free tier):
```powershell
ollama pull qwen2.5:1.5b
```
Set in `backend/.env`:
```env
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:1.5b
OLLAMA_BASE_URL=http://localhost:11434
```
Check status at `GET /api/v1/ai/status`. If Ollama is stopped, GlobalJobIQ automatically falls back to deterministic rule-based intelligence.

## 3. Optional Hugging Face Provider
Set in environment (never commit to Git):
```env
LLM_PROVIDER=huggingface
HF_TOKEN=<your_token>
HF_MODEL=Qwen/Qwen2.5-1.5B-Instruct
```
If no token is set or the API returns errors/quota limits, the backend silently falls back to `rule_based` without incurring charges.

## 4. Source Statuses & Limitations
- **`ACTIVE`:** Public official ATS APIs (`Greenhouse`, `Greenhouse India`, `Lever`, `Ashby`, `SmartRecruiters`) and public job APIs (`Arbeitnow`, `Himalayas`, `Jobicy`, `Jobicy India`, `Jobicy Global`, `Remotive`, `RemoteOK`, `Working Nomads`).
- **`AUTH_REQUIRED`:** `Adzuna` (`ADZUNA_APP_ID` / `ADZUNA_APP_KEY`), `JSearch` (`RAPIDAPI_KEY`).
- **`RESTRICTED`:** `LinkedIn` (`robots.txt` disallows), `Indeed India` (`403`), `Glassdoor` (`403`), `Instahyre` (`403`), `WorkIndia` (`403`), `Naukri` (timeout), `The Muse` (`403`).
- Browser ingestion (`backend/app/connectors/browser_adapter.py`) supports `robots.txt` checks, schema.org `JobPosting` JSON-LD extraction, `ETag`/`Last-Modified` conditional requests, and `401`/`403` circuit-breakers. Run Chromium only via GitHub Actions or local worker — never inside Render's 512MB container.
