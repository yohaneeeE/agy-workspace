"""Gmail / IMAP weekly email ingestion pipeline."""

from __future__ import annotations

import email
import hashlib
import imaplib
from datetime import datetime, timezone
from email.header import decode_header
from email.message import Message
from email.utils import parsedate_to_datetime
from typing import Any

from ..config import Settings
from ..db import ingestion_exists, save_ingestion_and_records
from ..models import ExtractedMetric
from ..parsers.structured import normalize_week_start, parse_csv_bytes, parse_xlsx_bytes
from ..parsers.unstructured import extract_pdf_text, parse_unstructured_text
from .ai_analyst import generate_weekly_analysis
from .sheets_sync import sync_unsynced_to_sheets


def _decode_header_str(value: str | None) -> str:
    if not value:
        return ""
    parts: list[str] = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def _extract_email_body_and_attachments(msg: Message) -> tuple[str, list[tuple[str, bytes]]]:
    """Extract plain-text body and supported attachments from an email Message."""
    text_parts: list[str] = []
    attachments: list[tuple[str, bytes]] = []

    if msg.is_multipart():
        for part in msg.walk():
            disposition = str(part.get("Content-Disposition") or "").lower()
            filename = _decode_header_str(part.get_filename())
            content_type = (part.get_content_type() or "").lower()

            if filename or "attachment" in disposition:
                payload = part.get_payload(decode=True)
                if payload and filename:
                    attachments.append((filename, payload))
            elif content_type == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    text_parts.append(payload.decode(charset, errors="replace"))
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            text_parts.append(payload.decode(charset, errors="replace"))

    return "\n".join(text_parts).strip(), attachments


def _parse_email_date(msg: Message) -> tuple[str, str]:
    raw_date = msg.get("Date")
    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)
            return dt.isoformat(timespec="seconds"), normalize_week_start(dt)
        except Exception:
            pass
    now = datetime.now(timezone.utc)
    return now.isoformat(timespec="seconds"), normalize_week_start(now)


def ingest_email_message(msg: Message, settings: Settings) -> dict[str, Any]:
    """Parse and persist one email message (body + CSV/XLSX/PDF attachments)."""
    subject = _decode_header_str(msg.get("Subject")) or "Weekly Business Update"
    sender = _decode_header_str(msg.get("From")) or "unknown@sender"
    received_at, default_week = _parse_email_date(msg)

    raw_msg_id = (msg.get("Message-ID") or "").strip()
    if not raw_msg_id:
        digest = hashlib.sha256(f"{sender}|{subject}|{received_at}".encode("utf-8")).hexdigest()[:16]
        raw_msg_id = f"<generated-{digest}@local>"

    if ingestion_exists(settings.database_path, raw_msg_id):
        return {"status": "skipped_duplicate", "message_id": raw_msg_id, "records_count": 0}

    if settings.imap_allowed_sender.strip():
        if settings.imap_allowed_sender.strip().lower() not in sender.lower():
            return {"status": "skipped_sender", "message_id": raw_msg_id, "records_count": 0}

    body_text, attachments = _extract_email_body_and_attachments(msg)
    all_metrics: list[ExtractedMetric] = []

    for filename, data in attachments:
        lower = filename.lower()
        if lower.endswith(".csv"):
            all_metrics.extend(parse_csv_bytes(data, default_week=default_week))
        elif lower.endswith(".xlsx"):
            all_metrics.extend(parse_xlsx_bytes(data, default_week=default_week))
        elif lower.endswith(".pdf"):
            pdf_text = extract_pdf_text(data)
            pdf_metrics, _ = parse_unstructured_text(
                pdf_text,
                subject=f"{subject} ({filename})",
                default_week=default_week,
                gemini_api_key=settings.gemini_api_key,
                gemini_model=settings.gemini_model,
            )
            all_metrics.extend(pdf_metrics)

    if body_text:
        body_metrics, _ = parse_unstructured_text(
            body_text,
            subject=subject,
            default_week=default_week,
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.gemini_model,
        )
        all_metrics.extend(body_metrics)

    if not all_metrics:
        return {"status": "skipped_no_metrics", "message_id": raw_msg_id, "records_count": 0}

    week_start = all_metrics[0].week_start or default_week
    ingestion_id = save_ingestion_and_records(
        settings.database_path,
        source_type="imap",
        message_id=raw_msg_id,
        sender=sender,
        subject=subject,
        received_at=received_at,
        week_start=week_start,
        metrics=all_metrics,
    )
    return {
        "status": "ingested",
        "ingestion_id": ingestion_id,
        "message_id": raw_msg_id,
        "week_start": week_start,
        "records_count": len(all_metrics),
    }


def poll_imap_inbox(settings: Settings, limit: int = 15) -> dict[str, Any]:
    """Connect to the configured IMAP inbox, ingest new weekly emails, and sync Sheets."""
    if not settings.imap_configured:
        return {
            "status": "not_configured",
            "message": "IMAP credentials are not set in .env (IMAP_USER / IMAP_PASSWORD). Use local upload/test mode meanwhile.",
            "ingested_emails": 0,
            "ingested_records": 0,
        }

    ingested_emails = 0
    ingested_records = 0
    touched_weeks: set[str] = set()
    details: list[dict[str, Any]] = []

    with imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port) as mail:
        mail.login(settings.imap_user, settings.imap_password)
        mail.select(settings.imap_folder)

        subject_filter = settings.imap_subject_filter.strip()
        criteria = f'(SUBJECT "{subject_filter}")' if subject_filter else "ALL"
        status, data = mail.search(None, criteria)
        if status != "OK" or not data or not data[0]:
            return {
                "status": "ok",
                "message": "No matching emails found.",
                "ingested_emails": 0,
                "ingested_records": 0,
            }

        msg_nums = data[0].split()[-limit:]
        for num in reversed(msg_nums):
            fetch_status, msg_data = mail.fetch(num, "(RFC822)")
            if fetch_status != "OK" or not msg_data:
                continue
            raw_bytes = next((part[1] for part in msg_data if isinstance(part, tuple)), None)
            if not raw_bytes:
                continue
            parsed_msg = email.message_from_bytes(raw_bytes)
            result = ingest_email_message(parsed_msg, settings)
            details.append(result)
            if result["status"] == "ingested":
                ingested_emails += 1
                ingested_records += result["records_count"]
                touched_weeks.add(result["week_start"])

    for wk in sorted(touched_weeks):
        generate_weekly_analysis(
            settings.database_path,
            week_start=wk,
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.gemini_model,
        )

    sheets_result = sync_unsynced_to_sheets(settings) if ingested_records > 0 else {"status": "up_to_date", "synced_count": 0}

    return {
        "status": "ok",
        "message": f"Processed {len(details)} email(s); ingested {ingested_records} new record(s) from {ingested_emails} email(s).",
        "ingested_emails": ingested_emails,
        "ingested_records": ingested_records,
        "sheets_sync": sheets_result,
        "details": details,
    }
