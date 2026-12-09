"""FastAPI application entrypoint and weekly scheduled sync."""

from __future__ import annotations

import email
import hashlib
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import PROJECT_ROOT, Settings, get_settings
from .db import (
    get_weekly_analysis,
    ingestion_exists,
    init_db,
    list_chat_messages,
    query_records,
    save_ingestion_and_records,
)
from .models import AnalysisGenerateRequest, ChatRequest, ExtractedMetric, TextIngestRequest
from .parsers.structured import normalize_week_start, parse_csv_bytes, parse_xlsx_bytes
from .parsers.unstructured import extract_pdf_text, parse_unstructured_text
from .services.ai_analyst import answer_business_question, generate_weekly_analysis
from .services.analytics import build_dashboard_summary
from .services.email_imap import ingest_email_message, poll_imap_inbox
from .services.sheets_sync import sync_unsynced_to_sheets


def _finalize_ingestion(
    settings: Settings,
    *,
    source_type: str,
    message_id: str,
    sender: str,
    subject: str,
    week_start: str,
    metrics: list[ExtractedMetric],
    auto_sync_sheets: bool = True,
    auto_analyze: bool = True,
) -> dict[str, Any]:
    """Persist metrics, trigger analysis, and optionally sync to Google Sheets."""
    if not metrics:
        raise HTTPException(status_code=400, detail="No recognizable business metrics were found in the input.")
    if ingestion_exists(settings.database_path, message_id):
        return {
            "status": "duplicate",
            "message": "This exact report has already been ingested.",
            "records_count": 0,
        }

    resolved_week = metrics[0].week_start or week_start
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ingestion_id = save_ingestion_and_records(
        settings.database_path,
        source_type=source_type,
        message_id=message_id,
        sender=sender,
        subject=subject,
        received_at=now_iso,
        week_start=resolved_week,
        metrics=metrics,
    )

    touched_weeks = sorted({m.week_start or resolved_week for m in metrics})
    if auto_analyze:
        for wk in touched_weeks:
            generate_weekly_analysis(
                settings.database_path,
                week_start=wk,
                gemini_api_key=settings.gemini_api_key,
                gemini_model=settings.gemini_model,
            )

    sheets_result = (
        sync_unsynced_to_sheets(settings)
        if auto_sync_sheets
        else {"status": "skipped", "synced_count": 0}
    )

    return {
        "status": "ingested",
        "ingestion_id": ingestion_id,
        "week_start": resolved_week,
        "records_count": len(metrics),
        "sheets_sync": sheets_result,
    }


def _scheduled_imap_job() -> None:
    """Background job invoked weekly by APScheduler."""
    settings = get_settings()
    if settings.imap_configured:
        poll_imap_inbox(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and optional weekly IMAP cron job."""
    settings = get_settings()
    init_db(settings.database_path)

    scheduler: BackgroundScheduler | None = None
    if settings.enable_weekly_scheduler:
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            _scheduled_imap_job,
            trigger="cron",
            day_of_week=settings.weekly_sync_day,
            hour=settings.weekly_sync_hour,
            minute=settings.weekly_sync_minute,
            id="weekly_imap_sync",
            replace_existing=True,
        )
        scheduler.start()
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="Weekly Business Records & AI Analysis API",
        version="1.0.0",
        lifespan=lifespan,
    )

    cors_origins = [
        origin.strip().rstrip("/")
        for origin in settings.frontend_origin.split(",")
        if origin.strip()
    ]
    for local_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        if local_origin not in cors_origins:
            cors_origins.append(local_origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return {
            "status": "ok",
            "integrations": {
                "gemini_configured": cfg.gemini_configured,
                "imap_configured": cfg.imap_configured,
                "sheets_configured": cfg.sheets_configured,
                "weekly_scheduler": cfg.enable_weekly_scheduler,
                "schedule": f"{cfg.weekly_sync_day} {cfg.weekly_sync_hour:02d}:{cfg.weekly_sync_minute:02d}",
            },
        }

    @app.get("/api/dashboard")
    def dashboard(week: str | None = Query(default=None)) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return build_dashboard_summary(cfg.database_path, selected_week=week)

    @app.get("/api/records")
    def records(
        week: str | None = Query(default=None),
        category: str | None = Query(default=None),
        q: str | None = Query(default=None),
    ) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        rows = query_records(cfg.database_path, week_start=week, category=category, search=q)
        return {"records": rows, "count": len(rows)}

    @app.post("/api/sync/text")
    def ingest_text(payload: TextIngestRequest) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        default_week = normalize_week_start(payload.week_start)
        metrics, parser_used = parse_unstructured_text(
            payload.body,
            subject=payload.subject,
            default_week=default_week,
            gemini_api_key=cfg.gemini_api_key,
            gemini_model=cfg.gemini_model,
        )
        digest = hashlib.sha256(f"{payload.subject}|{payload.body}".encode("utf-8")).hexdigest()[:16]
        result = _finalize_ingestion(
            cfg,
            source_type="upload",
            message_id=f"<text-{digest}@local>",
            sender=payload.sender,
            subject=payload.subject,
            week_start=default_week,
            metrics=metrics,
            auto_sync_sheets=payload.auto_sync_sheets,
            auto_analyze=payload.auto_analyze,
        )
        result["parser"] = parser_used
        return result

    @app.post("/api/sync/upload")
    async def ingest_file(
        file: UploadFile = File(...),
        week_start: str | None = Form(default=None),
        subject: str = Form(default=""),
        sender: str = Form(default="upload@local"),
        auto_sync_sheets: bool = Form(default=True),
    ) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        data = await file.read()
        filename = (file.filename or "upload.csv").strip()
        lower = filename.lower()
        default_week = normalize_week_start(week_start)
        report_subject = subject.strip() or f"Uploaded Report: {filename}"

        if lower.endswith(".eml"):
            parsed_msg = email.message_from_bytes(data)
            res = ingest_email_message(parsed_msg, cfg)
            if res["status"] == "ingested":
                generate_weekly_analysis(
                    cfg.database_path,
                    week_start=res["week_start"],
                    gemini_api_key=cfg.gemini_api_key,
                    gemini_model=cfg.gemini_model,
                )
                if auto_sync_sheets:
                    res["sheets_sync"] = sync_unsynced_to_sheets(cfg)
            return res

        parser_used = "deterministic"
        if lower.endswith(".csv"):
            metrics = parse_csv_bytes(data, default_week=default_week)
        elif lower.endswith(".xlsx"):
            metrics = parse_xlsx_bytes(data, default_week=default_week)
        elif lower.endswith(".pdf"):
            pdf_text = extract_pdf_text(data)
            metrics, parser_used = parse_unstructured_text(
                pdf_text,
                subject=report_subject,
                default_week=default_week,
                gemini_api_key=cfg.gemini_api_key,
                gemini_model=cfg.gemini_model,
            )
        elif lower.endswith(".txt"):
            metrics, parser_used = parse_unstructured_text(
                data.decode("utf-8", errors="replace"),
                subject=report_subject,
                default_week=default_week,
                gemini_api_key=cfg.gemini_api_key,
                gemini_model=cfg.gemini_model,
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Upload .csv, .xlsx, .pdf, .txt, or .eml.",
            )

        digest = hashlib.sha256(data).hexdigest()[:16]
        result = _finalize_ingestion(
            cfg,
            source_type="upload",
            message_id=f"<file-{filename}-{digest}@local>",
            sender=sender,
            subject=report_subject,
            week_start=default_week,
            metrics=metrics,
            auto_sync_sheets=auto_sync_sheets,
        )
        result["parser"] = parser_used
        return result

    @app.post("/api/sync/sample")
    def load_sample_data() -> dict[str, Any]:
        """Load 3 weeks of realistic sample reports for local learning and testing."""
        cfg = get_settings()
        init_db(cfg.database_path)
        sample_dir = Path(PROJECT_ROOT) / "sample_data"
        sources = [
            ("week1_report.csv", "2026-11-16", "Weekly Report - Nov 16"),
            ("week2_report.csv", "2026-11-23", "Weekly Report - Nov 23"),
            ("week3_email.txt", "2026-11-30", "Weekly Report - Nov 30 (Email Update)"),
        ]

        total_records = 0
        loaded_files = 0
        for fname, wk, subj in sources:
            fpath = sample_dir / fname
            if not fpath.exists():
                continue
            raw = fpath.read_bytes()
            msg_id = f"<sample-{fname}@local>"
            if ingestion_exists(cfg.database_path, msg_id):
                continue

            if fname.endswith(".csv"):
                metrics = parse_csv_bytes(raw, default_week=wk)
            else:
                metrics, _ = parse_unstructured_text(
                    raw.decode("utf-8"),
                    subject=subj,
                    default_week=wk,
                    gemini_api_key=cfg.gemini_api_key,
                    gemini_model=cfg.gemini_model,
                )
            res = _finalize_ingestion(
                cfg,
                source_type="sample",
                message_id=msg_id,
                sender="reports@demo-business.local",
                subject=subj,
                week_start=wk,
                metrics=metrics,
                auto_sync_sheets=False,
                auto_analyze=True,
            )
            if res["status"] == "ingested":
                loaded_files += 1
                total_records += res["records_count"]

        sheets_result = sync_unsynced_to_sheets(cfg) if total_records > 0 else {"status": "up_to_date", "synced_count": 0}
        return {
            "status": "ok",
            "loaded_files": loaded_files,
            "records_count": total_records,
            "sheets_sync": sheets_result,
        }

    @app.post("/api/sync/imap")
    def sync_imap() -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return poll_imap_inbox(cfg)

    @app.post("/api/sheets/sync")
    def sync_sheets() -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return sync_unsynced_to_sheets(cfg)

    @app.get("/api/analysis")
    def get_analysis(week: str | None = Query(default=None)) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return {"analysis": get_weekly_analysis(cfg.database_path, week)}

    @app.post("/api/analysis/generate")
    def trigger_analysis(payload: AnalysisGenerateRequest | None = None) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        wk = payload.week_start if payload else None
        analysis = generate_weekly_analysis(
            cfg.database_path,
            week_start=wk,
            gemini_api_key=cfg.gemini_api_key,
            gemini_model=cfg.gemini_model,
        )
        return {"analysis": analysis}

    @app.get("/api/chat")
    def get_chat() -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        return {"messages": list_chat_messages(cfg.database_path)}

    @app.post("/api/chat")
    def post_chat(payload: ChatRequest) -> dict[str, Any]:
        cfg = get_settings()
        init_db(cfg.database_path)
        reply = answer_business_question(
            cfg.database_path,
            question=payload.question,
            week_start=payload.week_start,
            gemini_api_key=cfg.gemini_api_key,
            gemini_model=cfg.gemini_model,
        )
        return {"reply": reply, "messages": list_chat_messages(cfg.database_path)}

    return app


app = create_app()
