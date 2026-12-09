"""Google Sheets sync service using a free Google Cloud Service Account."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import gspread
from google.oauth2.service_account import Credentials

from ..config import Settings
from ..db import get_unsynced_records, mark_records_synced

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEET_HEADERS = [
    "Record ID",
    "Week Start",
    "Category",
    "Metric Name",
    "Numeric Value",
    "Display Value",
    "Unit",
    "Notes",
    "Source Type",
    "Sender",
    "Email Subject",
]


def sync_unsynced_to_sheets(settings: Settings) -> dict[str, Any]:
    """Push any unsynced SQLite metric records to the configured Google Sheet."""
    unsynced = get_unsynced_records(settings.database_path)
    if not unsynced:
        return {"synced_count": 0, "status": "up_to_date", "message": "All records are already synced."}

    if not settings.sheets_configured:
        return {
            "synced_count": 0,
            "status": "not_configured",
            "message": (
                "Google Sheets is not configured yet. Set GOOGLE_SHEETS_CREDENTIALS_PATH "
                "and GOOGLE_SHEETS_SPREADSHEET_ID in .env."
            ),
            "pending_count": len(unsynced),
        }

    try:
        if settings.sheets_credentials_json.strip():
            info = json.loads(settings.sheets_credentials_json)
            creds = Credentials.from_service_account_info(info, scopes=SCOPES)
        else:
            creds_path: Path = settings.resolved_sheets_credentials()
            creds = Credentials.from_service_account_file(str(creds_path), scopes=SCOPES)
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(settings.sheets_spreadsheet_id)

        try:
            worksheet = spreadsheet.worksheet(settings.sheets_worksheet_name)
        except gspread.WorksheetNotFound:
            worksheet = spreadsheet.add_worksheet(title=settings.sheets_worksheet_name, rows=1000, cols=len(SHEET_HEADERS))

        existing_first_row = worksheet.row_values(1)
        if existing_first_row != SHEET_HEADERS:
            if not existing_first_row:
                worksheet.append_row(SHEET_HEADERS, value_input_option="USER_ENTERED")
            else:
                worksheet.insert_row(SHEET_HEADERS, index=1, value_input_option="USER_ENTERED")

        rows_to_append: list[list[Any]] = []
        synced_ids: list[int] = []
        for rec in unsynced:
            rows_to_append.append(
                [
                    rec["id"],
                    rec["week_start"],
                    rec["category"],
                    rec["metric_name"],
                    rec["value_num"] if rec["value_num"] is not None else "",
                    rec["value_text"],
                    rec["unit"],
                    rec["notes"],
                    rec["source_type"],
                    rec["sender"],
                    rec["subject"],
                ]
            )
            synced_ids.append(int(rec["id"]))

        worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        mark_records_synced(settings.database_path, synced_ids)
    except Exception as exc:
        return {
            "synced_count": 0,
            "status": "error",
            "message": f"Google Sheets sync failed: {exc}",
            "pending_count": len(unsynced),
        }

    return {
        "synced_count": len(synced_ids),
        "status": "synced",
        "message": f"Synced {len(synced_ids)} record(s) to Google Sheet '{settings.sheets_worksheet_name}'.",
    }
