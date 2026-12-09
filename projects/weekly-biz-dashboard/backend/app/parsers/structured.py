"""Deterministic parsers for CSV and Excel (.xlsx) business spreadsheets."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timedelta
from typing import Any

from openpyxl import load_workbook

from ..models import ExtractedMetric

_DATE_COLUMNS = {"date", "week", "week_start", "period", "week_of", "reporting_week"}
_METRIC_NAME_COLUMNS = {"metric", "metric_name", "kpi", "name", "item", "indicator"}
_VALUE_COLUMNS = {"value", "amount", "total", "metric_value", "count", "score"}
_CATEGORY_COLUMNS = {"category", "department", "group", "type", "segment"}
_UNIT_COLUMNS = {"unit", "currency", "units"}
_NOTES_COLUMNS = {"notes", "note", "comment", "comments", "description"}


def normalize_week_start(raw: Any, fallback: str | None = None) -> str:
    """Normalize a date/week value into Monday YYYY-MM-DD format."""
    if isinstance(raw, datetime):
        dt = raw.date()
        return (dt - timedelta(days=dt.weekday())).isoformat()
    if isinstance(raw, date):
        return (raw - timedelta(days=raw.weekday())).isoformat()

    text = str(raw or "").strip()
    if text:
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d, %Y", "%B %d, %Y"):
            try:
                dt = datetime.strptime(text, fmt).date()
                return (dt - timedelta(days=dt.weekday())).isoformat()
            except ValueError:
                continue
        iso_match = re.search(r"(\d{4}-\d{2}-\d{2})", text)
        if iso_match:
            dt = datetime.strptime(iso_match.group(1), "%Y-%m-%d").date()
            return (dt - timedelta(days=dt.weekday())).isoformat()

    if fallback:
        return fallback
    today = date.today()
    return (today - timedelta(days=today.weekday())).isoformat()


def parse_number_and_unit(raw: Any, default_unit: str = "") -> tuple[float | None, str, str]:
    """Extract numeric value, display text, and inferred unit from a cell."""
    if raw is None:
        return None, "", default_unit
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        num = float(raw)
        text = str(int(num)) if num.is_integer() else f"{num:.2f}"
        return num, text, default_unit

    text = str(raw).strip()
    if not text:
        return None, "", default_unit

    unit = default_unit
    if not unit:
        if "$" in text:
            unit = "USD"
        elif "€" in text:
            unit = "EUR"
        elif "₱" in text:
            unit = "PHP"
        elif "%" in text:
            unit = "%"

    cleaned = re.sub(r"[,$€£₱%\s]", "", text)
    try:
        return float(cleaned), text, unit
    except ValueError:
        return None, text, unit


def _rows_to_metrics(
    headers: list[str],
    rows: list[list[Any]],
    default_week: str,
) -> list[ExtractedMetric]:
    """Convert normalized table headers and rows into ExtractedMetric objects."""
    clean_headers = [str(h or "").strip() for h in headers]
    lower_map = {h.lower().replace(" ", "_"): idx for idx, h in enumerate(clean_headers) if h}

    def find_col(candidates: set[str]) -> int | None:
        for cand in candidates:
            if cand in lower_map:
                return lower_map[cand]
        return None

    date_idx = find_col(_DATE_COLUMNS)
    metric_idx = find_col(_METRIC_NAME_COLUMNS)
    value_idx = find_col(_VALUE_COLUMNS)
    cat_idx = find_col(_CATEGORY_COLUMNS)
    unit_idx = find_col(_UNIT_COLUMNS)
    notes_idx = find_col(_NOTES_COLUMNS)

    metrics: list[ExtractedMetric] = []

    # Long format: explicit metric + value columns
    if metric_idx is not None and value_idx is not None:
        for row in rows:
            if not any(cell is not None and str(cell).strip() for cell in row):
                continue
            name = str(row[metric_idx] if metric_idx < len(row) else "").strip()
            if not name:
                continue
            week_val = normalize_week_start(
                row[date_idx] if date_idx is not None and date_idx < len(row) else None,
                fallback=default_week,
            )
            unit_raw = str(row[unit_idx]).strip() if unit_idx is not None and unit_idx < len(row) and row[unit_idx] else ""
            val_raw = row[value_idx] if value_idx < len(row) else None
            num, text, unit = parse_number_and_unit(val_raw, unit_raw)
            category = str(row[cat_idx]).strip() if cat_idx is not None and cat_idx < len(row) and row[cat_idx] else "General"
            notes = str(row[notes_idx]).strip() if notes_idx is not None and notes_idx < len(row) and row[notes_idx] else ""
            metrics.append(
                ExtractedMetric(
                    week_start=week_val,
                    metric_name=name,
                    category=category,
                    value_num=num,
                    value_text=text,
                    unit=unit,
                    notes=notes,
                )
            )
        return metrics

    # Wide format: each non-metadata column becomes a metric per row
    skip_indices = {i for i in (date_idx, cat_idx, unit_idx, notes_idx) if i is not None}
    for row in rows:
        if not any(cell is not None and str(cell).strip() for cell in row):
            continue
        week_val = normalize_week_start(
            row[date_idx] if date_idx is not None and date_idx < len(row) else None,
            fallback=default_week,
        )
        row_cat = str(row[cat_idx]).strip() if cat_idx is not None and cat_idx < len(row) and row[cat_idx] else "General"
        row_notes = str(row[notes_idx]).strip() if notes_idx is not None and notes_idx < len(row) and row[notes_idx] else ""
        row_unit = str(row[unit_idx]).strip() if unit_idx is not None and unit_idx < len(row) and row[unit_idx] else ""

        for idx, header in enumerate(clean_headers):
            if not header or idx in skip_indices or idx >= len(row):
                continue
            num, text, unit = parse_number_and_unit(row[idx], row_unit)
            if num is None and not text:
                continue
            metrics.append(
                ExtractedMetric(
                    week_start=week_val,
                    metric_name=header,
                    category=row_cat,
                    value_num=num,
                    value_text=text,
                    unit=unit,
                    notes=row_notes,
                )
            )
    return metrics


def parse_csv_bytes(data: bytes, default_week: str | None = None) -> list[ExtractedMetric]:
    """Parse UTF-8/Latin-1 CSV bytes into normalized ExtractedMetric rows."""
    fallback_week = normalize_week_start(default_week)
    decoded = data.decode("utf-8-sig", errors="replace")
    reader = list(csv.reader(io.StringIO(decoded)))
    if len(reader) < 2:
        return []
    return _rows_to_metrics(reader[0], reader[1:], fallback_week)


def parse_xlsx_bytes(data: bytes, default_week: str | None = None) -> list[ExtractedMetric]:
    """Parse the active (or populated) sheets of an Excel .xlsx file."""
    fallback_week = normalize_week_start(default_week)
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    all_metrics: list[ExtractedMetric] = []
    try:
        for sheet in wb.worksheets:
            rows = [list(r) for r in sheet.iter_rows(values_only=True)]
            if len(rows) < 2:
                continue
            headers = [str(c or "").strip() for c in rows[0]]
            all_metrics.extend(_rows_to_metrics(headers, rows[1:], fallback_week))
    finally:
        wb.close()
    return all_metrics
