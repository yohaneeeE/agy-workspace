"""Application settings loaded safely from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")


def _resolve_path(raw: str) -> Path:
    """Resolve a configured path relative to PROJECT_ROOT if not absolute."""
    path = Path(raw)
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the backend service."""

    database_path: Path
    gemini_api_key: str
    gemini_model: str
    imap_host: str
    imap_port: int
    imap_user: str
    imap_password: str
    imap_folder: str
    imap_subject_filter: str
    imap_allowed_sender: str
    enable_weekly_scheduler: bool
    weekly_sync_day: str
    weekly_sync_hour: int
    weekly_sync_minute: int
    sheets_credentials_path: str
    sheets_credentials_json: str
    sheets_spreadsheet_id: str
    sheets_worksheet_name: str
    frontend_origin: str

    @property
    def gemini_configured(self) -> bool:
        """Return True if a Gemini API key is configured."""
        return bool(self.gemini_api_key.strip())

    @property
    def imap_configured(self) -> bool:
        """Return True if IMAP email polling credentials are configured."""
        return bool(self.imap_host.strip() and self.imap_user.strip() and self.imap_password.strip())

    @property
    def sheets_configured(self) -> bool:
        """Return True if Google Sheets credentials (JSON env or file) and spreadsheet ID exist."""
        if not self.sheets_spreadsheet_id.strip():
            return False
        if self.sheets_credentials_json.strip():
            return True
        if not self.sheets_credentials_path.strip():
            return False
        return _resolve_path(self.sheets_credentials_path).exists()

    def resolved_sheets_credentials(self) -> Path:
        """Return the resolved path to the Google service account JSON file."""
        return _resolve_path(self.sheets_credentials_path)


def get_settings() -> Settings:
    """Build Settings from current environment variables."""
    return Settings(
        database_path=_resolve_path(os.getenv("DATABASE_PATH", "backend/data/weekly_biz.db")),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        imap_host=os.getenv("IMAP_HOST", "imap.gmail.com"),
        imap_port=int(os.getenv("IMAP_PORT", "993")),
        imap_user=os.getenv("IMAP_USER", ""),
        imap_password=os.getenv("IMAP_PASSWORD", ""),
        imap_folder=os.getenv("IMAP_FOLDER", "INBOX"),
        imap_subject_filter=os.getenv("IMAP_SUBJECT_FILTER", "Weekly Report"),
        imap_allowed_sender=os.getenv("IMAP_ALLOWED_SENDER", ""),
        enable_weekly_scheduler=os.getenv("ENABLE_WEEKLY_SCHEDULER", "true").lower() == "true",
        weekly_sync_day=os.getenv("WEEKLY_SYNC_DAY", "mon"),
        weekly_sync_hour=int(os.getenv("WEEKLY_SYNC_HOUR", "8")),
        weekly_sync_minute=int(os.getenv("WEEKLY_SYNC_MINUTE", "0")),
        sheets_credentials_path=os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", ""),
        sheets_credentials_json=os.getenv("GOOGLE_SHEETS_CREDENTIALS_JSON", ""),
        sheets_spreadsheet_id=os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", ""),
        sheets_worksheet_name=os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME", "WeeklyRecords"),
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:3000"),
    )
