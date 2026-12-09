# Project Report — Weekly Business Pulse (`weekly-biz-dashboard`)

Generated in **Phase 7 (`reporter`)** following the 7-phase workflow in `agy.md`.

---

## 1. Executive Summary

Built **Weekly Business Pulse**, a fullstack AI business analytics dashboard inside `projects/weekly-biz-dashboard/` designed to teach **AI Engineering** and **Fullstack Web Development** using a **100% free, no-subscription** stack.

The application ingests weekly business reports from email (body text plus `.csv`, `.xlsx`, `.pdf`, and `.eml` attachments), normalizes flexible business metrics into SQLite, syncs records automatically to Google Sheets, and presents KPI cards, trend charts, AI weekly executive summaries, anomaly alerts, and data-grounded AI Q&A.

---

## 2. Phases Completed

1. **Intake (`pm`)**: Defined requirements for flexible business metrics, weekly Gmail/IMAP polling + local test mode, Google Sheets sync, KPI/chart dashboard, AI weekly summary/anomalies, and AI Q&A chat.
2. **Understand (`presenters`)**: Installed **Python 3.12.10** (`pip 25.0.1`) and **Node.js v26.14.0** (`npm 11.18.0`) via `winget`, and mapped out hybrid parsing (deterministic code for spreadsheets, Gemini structured JSON for unstructured text/PDFs).
3. **Plan (`planner`)**: Designed a flexible 4-table SQLite schema (`ingestions`, `metric_records`, `weekly_analyses`, `chat_messages`), idempotent deduplication via `message_id`, and a modular FastAPI + Next.js layout.
4. **Build (`devs`)**: Implemented backend parsers, analytics, AI analyst, IMAP poller, Google Sheets sync, FastAPI endpoints, sample data, and the Next.js TypeScript/Tailwind/Recharts frontend.
5. **Testing (`tester`)**: Verified backend unit & API tests (`pytest`), Next.js production build & TypeScript checks (`npm run build`), and `.gitignore` secret protection (`.env`, `credentials.json`, `*.db`).
6. **Deploy (`devops`)**: Created `start-dev.ps1` and `README.md` with local run commands and free-tier deployment instructions (Vercel + Render / local Windows startup).
7. **Report (`reporter`)**: Produced this project report.

---

## 3. Files Created

* **Workspace & Config**:
  * `agy.md` — 7-phase workflow and agent/skill instructions
  * `GEMINI.md` — Updated to auto-include `@[agy.md](./agy.md)`
  * `.gitignore` — Updated to exclude `.env`, `credentials.json`, `*service_account*.json`, `*.db`, `backend/data/`, and `.next/`
* **Project Root (`projects/weekly-biz-dashboard/`)**:
  * `.env.example`, `README.md`, `start-dev.ps1`, `REPORT.md`
  * `sample_data/week1_report.csv`, `sample_data/week2_report.csv`, `sample_data/week3_email.txt`
* **Backend (`projects/weekly-biz-dashboard/backend/`)**:
  * `requirements.txt`
  * `app/config.py`, `app/models.py`, `app/db.py`, `app/main.py`
  * `app/parsers/structured.py`, `app/parsers/unstructured.py`
  * `app/services/analytics.py`, `app/services/ai_analyst.py`, `app/services/sheets_sync.py`, `app/services/email_imap.py`
  * `tests/test_app.py`
* **Frontend (`projects/weekly-biz-dashboard/frontend/`)**:
  * `package.json`, `tsconfig.json`, `next.config.ts`, `tailwind.config.ts`, `postcss.config.mjs`
  * `src/app/layout.tsx`, `src/app/globals.css`, `src/app/page.tsx`, `src/lib/api.ts`
  * `src/components/SyncBar.tsx`, `src/components/KpiGrid.tsx`, `src/components/TrendCharts.tsx`, `src/components/AiSummaryCard.tsx`, `src/components/RecordsTable.tsx`, `src/components/AiChatPanel.tsx`

---

## 4. Verification Results Observed

* **Backend Test Suite (`backend\.venv\Scripts\pytest.exe -v`)**: **6 passed** (`test_parse_csv_long_and_wide`, `test_parse_xlsx_bytes`, `test_unstructured_fallback_parser`, `test_anomaly_detection`, `test_api_sample_dashboard_chat_and_sheets`, `test_sheets_sync_marks_records_synced`).
  * *Note*: Google Sheets sync was verified using a mocked `gspread` client and dummy service account file; live Google Sheets and live Gmail IMAP require your own `.env` credentials.
* **Frontend Production Build (`npm run build`)**: Compiled cleanly (`next build` exited with code 0; TypeScript validation, linting, and static page generation `4/4` succeeded).
* **Live FastAPI HTTP Smoke Check (`uvicorn app.main:app`)**: Responded `200 OK` on `GET /api/health` (`{"status":"ok",...}`).

---

## 5. How to Run & Next Steps

1. Start the app locally anytime from `projects/weekly-biz-dashboard/`:
   ```powershell
   .\start-dev.ps1
   ```
2. Open **http://localhost:3000** and click **Load Sample Data** to explore the 3-week demo immediately.
3. Follow `README.md` to add your free **Gemini API key**, **Google Sheets Service Account JSON**, and **Gmail App Password** into `.env` when ready for live weekly automation.
