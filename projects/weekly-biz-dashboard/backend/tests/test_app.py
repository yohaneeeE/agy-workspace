"""Unit and API integration tests for Weekly Business Dashboard."""

from __future__ import annotations

import io
from email.message import EmailMessage
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.main import create_app
from app.parsers.structured import parse_csv_bytes, parse_xlsx_bytes
from app.parsers.unstructured import parse_unstructured_text
from app.services.analytics import detect_numeric_anomalies


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Provide a FastAPI TestClient backed by a fresh temporary SQLite DB."""
    db_file = tmp_path / "test_weekly.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("IMAP_USER", "")
    monkeypatch.setenv("IMAP_PASSWORD", "")
    monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
    monkeypatch.setenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")
    monkeypatch.setenv("ENABLE_WEEKLY_SCHEDULER", "false")
    app = create_app()
    with TestClient(app) as tc:
        yield tc


def test_parse_csv_long_and_wide() -> None:
    long_csv = (
        b"week_start,category,metric_name,value,unit,notes\n"
        b"2026-11-18,Sales & Revenue,Total Revenue,$10500,USD,Strong week\n"
    )
    long_metrics = parse_csv_bytes(long_csv)
    assert len(long_metrics) == 1
    assert long_metrics[0].week_start == "2026-11-16"  # normalized to Monday
    assert long_metrics[0].value_num == 10500.0
    assert long_metrics[0].unit == "USD"

    wide_csv = b"date,Total Revenue,Orders\n2026-11-23,$12000,150\n"
    wide_metrics = parse_csv_bytes(wide_csv)
    assert len(wide_metrics) == 2
    assert {m.metric_name for m in wide_metrics} == {"Total Revenue", "Orders"}


def test_parse_xlsx_bytes() -> None:
    wb = Workbook()
    ws = wb.active
    ws.append(["week_start", "category", "metric_name", "value", "unit"])
    ws.append(["2026-11-23", "Expenses", "Cloud Hosting", 420.5, "USD"])
    buf = io.BytesIO()
    wb.save(buf)

    metrics = parse_xlsx_bytes(buf.getvalue())
    assert len(metrics) == 1
    assert metrics[0].metric_name == "Cloud Hosting"
    assert metrics[0].value_num == 420.5


def test_unstructured_fallback_parser() -> None:
    email_text = "Week Start: 2026-11-30\n- Total Revenue: $15,000\n- Support Tickets: 28\n"
    metrics, source = parse_unstructured_text(email_text)
    assert source == "fallback"
    assert len(metrics) == 2
    assert metrics[0].week_start == "2026-11-30"
    assert metrics[0].value_num == 15000.0


def test_anomaly_detection() -> None:
    prev = [{"metric_name": "Revenue", "value_num": 1000.0, "unit": "USD"}]
    curr = [{"metric_name": "Revenue", "value_num": 1400.0, "unit": "USD"}]
    anomalies = detect_numeric_anomalies(curr, prev, threshold_pct=20.0)
    assert len(anomalies) == 1
    assert anomalies[0]["change_pct"] == 40.0
    assert anomalies[0]["direction"] == "up"


def test_api_sample_dashboard_chat_and_sheets(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Load 3 weeks of sample data
    sample = client.post("/api/sync/sample")
    assert sample.status_code == 200
    body = sample.json()
    assert body["loaded_files"] == 3
    assert body["records_count"] == 18

    # Idempotency check: loading sample again adds 0 duplicates
    sample_again = client.post("/api/sync/sample")
    assert sample_again.status_code == 200
    assert sample_again.json()["records_count"] == 0

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    dash_data = dash.json()
    assert dash_data["active_week"] == "2026-11-30"
    assert len(dash_data["weeks"]) == 3
    assert len(dash_data["kpi_cards"]) >= 4
    assert dash_data["analysis"] is not None

    # Records search & filter
    recs = client.get("/api/records?q=Total%20Revenue")
    assert recs.status_code == 200
    assert recs.json()["count"] == 3

    cat_recs = client.get("/api/records?category=Expenses")
    assert cat_recs.status_code == 200
    assert cat_recs.json()["count"] == 3

    # Text ingestion & duplicate check
    text_res = client.post(
        "/api/sync/text",
        json={
            "subject": "Manual Week 4",
            "sender": "owner@biz.local",
            "week_start": "2026-12-07",
            "body": "Total Revenue: $20,000\nOrders Completed: 240",
            "auto_sync_sheets": False,
        },
    )
    assert text_res.status_code == 200
    assert text_res.json()["records_count"] == 2

    # Upload .eml file
    msg = EmailMessage()
    msg["Subject"] = "Weekly Report - Dec 14"
    msg["From"] = "finance@biz.local"
    msg["Message-ID"] = "<eml-test-1@local>"
    msg.set_content("Week Start: 2026-12-14\nTotal Revenue: $21,500")
    upload_res = client.post(
        "/api/sync/upload",
        files={"file": ("weekly.eml", msg.as_bytes(), "message/rfc822")},
        data={"auto_sync_sheets": "false"},
    )
    assert upload_res.status_code == 200
    assert upload_res.json()["status"] == "ingested"

    # Chat Q&A fallback
    chat_res = client.post("/api/chat", json={"question": "What was Total Revenue?"})
    assert chat_res.status_code == 200
    assert "Total Revenue" in chat_res.json()["reply"]["content"]

    # Google Sheets reports not_configured cleanly without credentials
    sheets_res = client.post("/api/sheets/sync")
    assert sheets_res.status_code == 200
    assert sheets_res.json()["status"] == "not_configured"

    # Unsupported upload extension returns clean 400 error
    bad_upload = client.post(
        "/api/sync/upload",
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400


def test_sheets_sync_marks_records_synced(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Google Sheets sync formats rows and marks SQLite records synced."""
    client.post("/api/sync/sample")

    creds_file = tmp_path / "creds.json"
    creds_file.write_text('{"type": "service_account"}', encoding="utf-8")
    monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_PATH", str(creds_file))
    monkeypatch.setenv("GOOGLE_SHEETS_SPREADSHEET_ID", "sheet-123")

    appended_batches: list[list[list[object]]] = []

    class FakeWorksheet:
        def row_values(self, _idx: int) -> list[str]:
            return []

        def append_row(self, _row: list[object], value_input_option: str = "") -> None:
            pass

        def insert_row(self, _row: list[object], index: int = 1, value_input_option: str = "") -> None:
            pass

        def append_rows(self, rows: list[list[object]], value_input_option: str = "") -> None:
            appended_batches.append(rows)

    class FakeSpreadsheet:
        def worksheet(self, _name: str) -> FakeWorksheet:
            return FakeWorksheet()

    class FakeGspreadClient:
        def open_by_key(self, _key: str) -> FakeSpreadsheet:
            return FakeSpreadsheet()

    monkeypatch.setattr("app.services.sheets_sync.Credentials.from_service_account_file", lambda *_a, **_kw: object())
    monkeypatch.setattr("app.services.sheets_sync.gspread.authorize", lambda _c: FakeGspreadClient())

    sync_res = client.post("/api/sheets/sync")
    assert sync_res.status_code == 200
    assert sync_res.json()["status"] == "synced"
    assert sync_res.json()["synced_count"] == 18
    assert len(appended_batches) == 1
    assert len(appended_batches[0]) == 18

    dash = client.get("/api/dashboard").json()
    assert dash["unsynced_records"] == 0


def test_sheets_sync_from_json_env(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Google Sheets sync works when credentials are supplied via env JSON (Render)."""
    client.post("/api/sync/sample")
    monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_JSON", '{"type": "service_account"}')
    monkeypatch.setenv("GOOGLE_SHEETS_SPREADSHEET_ID", "sheet-env-456")

    class FakeWorksheet:
        def row_values(self, _idx: int) -> list[str]:
            return []

        def append_row(self, _row: list[object], value_input_option: str = "") -> None:
            pass

        def insert_row(self, _row: list[object], index: int = 1, value_input_option: str = "") -> None:
            pass

        def append_rows(self, _rows: list[list[object]], value_input_option: str = "") -> None:
            pass

    class FakeSpreadsheet:
        def worksheet(self, _name: str) -> FakeWorksheet:
            return FakeWorksheet()

    class FakeGspreadClient:
        def open_by_key(self, _key: str) -> FakeSpreadsheet:
            return FakeSpreadsheet()

    monkeypatch.setattr("app.services.sheets_sync.Credentials.from_service_account_info", lambda *_a, **_kw: object())
    monkeypatch.setattr("app.services.sheets_sync.gspread.authorize", lambda _c: FakeGspreadClient())

    sync_res = client.post("/api/sheets/sync")
    assert sync_res.status_code == 200
    assert sync_res.json()["status"] == "synced"
    assert sync_res.json()["synced_count"] == 18
