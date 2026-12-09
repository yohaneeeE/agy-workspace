# Weekly Business Pulse (`weekly-biz-dashboard`)

A beginner-friendly, **100% free / no-subscription** AI Engineering + Fullstack Web Development project.  
It ingests weekly business reports sent via **email** (body text + `.csv`, `.xlsx`, `.pdf` attachments), stores normalized records in **SQLite**, syncs them automatically to **Google Sheets**, and renders an interactive **Next.js** dashboard with **Gemini AI** weekly summaries, anomaly alerts, and Q&A chat.

---

## Architecture

* **Backend & AI (`backend/`)**: Python 3.12 + FastAPI + SQLite + `google-genai` (Gemini Free Tier) + `openpyxl` + `pypdf` + `gspread` + `APScheduler`
* **Frontend (`frontend/`)**: Next.js + React + TypeScript + Tailwind CSS + Recharts
* **Sample Data (`sample_data/`)**: 3 realistic weekly reports (`week1_report.csv`, `week2_report.csv`, `week3_email.txt`)

---

## Quick Start (Local Test Mode — Zero Keys Needed)

1. **Copy environment template** (optional for basic local testing):
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Install backend dependencies**:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. **Install frontend dependencies**:
   ```powershell
   cd ..\frontend
   npm install
   ```
4. **Run both servers**:
   ```powershell
   cd ..
   .\start-dev.ps1
   ```
5. Open **http://localhost:3000** and click **Load Sample Data** or **Upload / Test Email**.

---

## Connecting Free External Services (No Subscription Required)

### 1. Gemini API (Free Tier)
1. Visit [Google AI Studio](https://aistudio.google.com/) and create a free API key.
2. Put it in `.env`:
   ```env
   GEMINI_API_KEY=your_free_key_here
   ```

### 2. Google Sheets Sync (Free Google Cloud Service Account)
1. Go to [Google Cloud Console](https://console.cloud.google.com/) -> create a free project -> enable **Google Sheets API**.
2. Create a **Service Account** -> generate a JSON key -> save it inside `backend/credentials.json` (never commit this file; `.gitignore` ignores `*.json` credentials or keep it outside git).
3. Create a Google Sheet and **Share** it (Editor access) with the service account's `client_email`.
4. Set in `.env`:
   ```env
   GOOGLE_SHEETS_CREDENTIALS_PATH=backend/credentials.json
   GOOGLE_SHEETS_SPREADSHEET_ID=your_sheet_id_from_url
   GOOGLE_SHEETS_WORKSHEET_NAME=WeeklyRecords
   ```

### 3. Weekly Gmail IMAP Polling (Free App Password)
1. Enable 2-Step Verification on your Google Account and create an **App Password** for Mail.
2. Set in `.env`:
   ```env
   IMAP_HOST=imap.gmail.com
   IMAP_PORT=993
   IMAP_USER=your_email@gmail.com
   IMAP_PASSWORD=your_16_char_app_password
   IMAP_SUBJECT_FILTER=Weekly Report
   ```

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

```powershell
cd frontend
npm run build
```

---

## Deploying on Render (100% Free Tier)

A root Blueprint file (`render.yaml` at the `agy-workspace` root) is included to deploy both the FastAPI backend (`weekly-biz-dashboard-api`) and Next.js frontend (`weekly-biz-dashboard-web`) on Render's free plan:

1. Push `agy-workspace` to a GitHub repository (make sure `.env` and `credentials.json` are **not** committed—`.gitignore` already excludes them).
2. In [Render Dashboard](https://dashboard.render.com/), click **New + → Blueprint** and select your repository.
3. Fill in the prompted environment variables:
   * **Backend (`weekly-biz-dashboard-api`)**:
     * `GEMINI_API_KEY` (optional, from Google AI Studio)
     * `IMAP_USER`, `IMAP_PASSWORD` (Gmail App Password)
     * `GOOGLE_SHEETS_CREDENTIALS_JSON` (paste the full contents of your Google Service Account JSON)
     * `GOOGLE_SHEETS_SPREADSHEET_ID`
     * `FRONTEND_ORIGIN` (set to your deployed frontend URL, e.g. `https://weekly-biz-dashboard-web.onrender.com`)
   * **Frontend (`weekly-biz-dashboard-web`)**:
     * `NEXT_PUBLIC_API_URL` (set to your deployed backend URL, e.g. `https://weekly-biz-dashboard-api.onrender.com`, then trigger a manual deploy/rebuild so Next.js bakes in the URL).
4. **Free-tier notes**:
   * Render free web services spin down after 15 minutes of inactivity and reset `/tmp/weekly_biz.db` on redeploy—your **Google Sheet** retains all synced weekly records permanently.
   * Because free services sleep when idle, click **Sync Inbox** when opening the dashboard (or use a free cron service like `cron-job.org` to `POST` to `/api/sync/imap` weekly).
