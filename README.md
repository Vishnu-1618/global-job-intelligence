# GlobalJobIQ — AI-Powered Global Job Intelligence & Personal Career Assistant

A modular, source-transparent global job discovery and career intelligence platform built with **React + Vite + TypeScript + Tailwind CSS** and **Python FastAPI + SQLAlchemy (SQLite / PostgreSQL + pgvector)**.

## Key Features
- **Resume-Independent Global Discovery:** Browse, filter, and search real international jobs without uploading a resume (default 15-day configurable window).
- **Legitimate Public Job-Source Connectors:** Remotive, Arbeitnow, Jobicy, and The Muse (no scraping, no CAPTCHA/auth bypassing).
- **Multi-Source Consolidation:** Deduplicates matching vacancies across sources while preserving every original listing URL and source record.
- **Evidence-Based Verification:** Distinguishes `VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED`, `SUSPICIOUS`, `EXPIRED`, and `CLOSED` with transparent evidence and risk indicators.
- **Salary & International Intelligence:** Separates employer-disclosed salaries with currency normalization and flags explicit visa sponsorship, relocation, and language evidence.
- **Optional Resume Intelligence:** PDF/DOCX parsing (backend) or instant text extraction (browser), explicit vs inferred skills, compatibility scoring, and skill-gap analysis.
- **Application Tracker & AI Career Assistant:** Human-controlled application tracking (never auto-marks applied on external click), saved jobs, company following, notifications, and an evidence-based career assistant with a provider-independent LLM adapter (`rule_based`, `gemini`, `openai`, `ollama`).
- **Real Analytics Dashboard:** Live country, category, source, and verification distributions with Recharts.

## Quick Start (Local Development)

### Backend (FastAPI)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`  
Run tests: `pytest -v`

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

## Deployment
- **Frontend:** Deployed via **Vercel** (`frontend/` root directory, SPA rewrite in `frontend/vercel.json`).
- **Database:** Production PostgreSQL + `pgvector` schema provided in `backend/schema.sql` (Supabase compatible).
- **Backend:** One-click Blueprint provided in `render.yaml` and container build in `backend/Dockerfile`.
- **Environment variables:** See `.env.example` (never commit `.env` or secrets).
