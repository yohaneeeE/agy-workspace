"""AI Weekly Executive Summary, Anomaly Alerts, and Data-Grounded Q&A Chat."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from ..db import add_chat_message, list_weeks, query_records, save_weekly_analysis
from ..models import AIAnalysisPayload
from .analytics import detect_numeric_anomalies


def _format_records_context(records: list[dict[str, Any]], max_rows: int = 80) -> str:
    """Serialize SQLite metric rows compactly for LLM prompts."""
    lines = ["week_start | category | metric_name | value | unit | notes"]
    for row in records[:max_rows]:
        val = row["value_text"] or (str(row["value_num"]) if row["value_num"] is not None else "")
        lines.append(
            f"{row['week_start']} | {row['category']} | {row['metric_name']} | "
            f"{val} | {row['unit']} | {row['notes']}"
        )
    return "\n".join(lines)


def _build_fallback_analysis(
    week_start: str,
    current_records: list[dict[str, Any]],
    previous_records: list[dict[str, Any]],
) -> AIAnalysisPayload:
    """Generate a factual rule-based analysis when Gemini is unconfigured."""
    anomalies_raw = detect_numeric_anomalies(current_records, previous_records, threshold_pct=15.0)
    highlights: list[str] = []
    for row in current_records[:4]:
        val = row["value_text"] or row["value_num"]
        unit = f" {row['unit']}" if row["unit"] else ""
        highlights.append(f"{row['metric_name']} ({row['category']}): {val}{unit}")

    anomalies = [
        f"{a['metric_name']} moved {a['change_pct']:+.1f}% vs prior week ({a['previous']} -> {a['current']} {a['unit']})."
        for a in anomalies_raw[:4]
    ]
    if not anomalies:
        anomalies = ["No major >=15% week-over-week shifts detected (or no prior week baseline yet)."]

    summary = (
        f"Summary for week of {week_start}: ingested {len(current_records)} business metric record(s). "
        "Add GEMINI_API_KEY in .env to unlock narrative AI insights and tailored recommendations."
    )
    recommendations = [
        "Review metrics with the largest week-over-week changes first.",
        "Sync unsynced records to Google Sheets to keep your master ledger updated.",
    ]
    return AIAnalysisPayload(
        summary=summary,
        highlights=highlights,
        anomalies=anomalies,
        recommendations=recommendations,
    )


def generate_weekly_analysis(
    db_path: Path,
    *,
    week_start: str | None = None,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
) -> dict[str, Any] | None:
    """Generate and persist an executive summary and anomaly alerts for a week."""
    weeks = list_weeks(db_path)
    target_week = week_start if (week_start and week_start in weeks) else (weeks[0] if weeks else None)
    if not target_week:
        return None

    idx = weeks.index(target_week)
    prev_week = weeks[idx + 1] if idx + 1 < len(weeks) else None

    current_records = query_records(db_path, week_start=target_week, limit=200)
    previous_records = query_records(db_path, week_start=prev_week, limit=200) if prev_week else []

    if gemini_api_key.strip():
        try:
            client = genai.Client(api_key=gemini_api_key.strip())
            context = (
                f"Target Week: {target_week}\n"
                f"Previous Week: {prev_week or 'None'}\n\n"
                f"Current Week Records:\n{_format_records_context(current_records)}\n\n"
                f"Previous Week Records:\n{_format_records_context(previous_records) if previous_records else 'None'}"
            )
            prompt = (
                "You are an expert business analyst. Analyze the weekly business metrics below.\n"
                "Provide:\n"
                "1. summary: Concise 2-3 sentence executive summary grounded strictly in the numbers.\n"
                "2. highlights: 2-4 key wins or notable metrics.\n"
                "3. anomalies: Any sharp drops, spikes, or unusual shifts vs the previous week (or note if none).\n"
                "4. recommendations: 2-3 practical next actions for the business owner.\n\n"
                f"{context}"
            )
            response = client.models.generate_content(
                model=gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIAnalysisPayload,
                    temperature=0.2,
                ),
            )
            payload = AIAnalysisPayload.model_validate(json.loads(response.text or "{}"))
            return save_weekly_analysis(db_path, week_start=target_week, payload=payload, generated_by="gemini")
        except Exception:
            pass

    fallback = _build_fallback_analysis(target_week, current_records, previous_records)
    return save_weekly_analysis(db_path, week_start=target_week, payload=fallback, generated_by="fallback")


def answer_business_question(
    db_path: Path,
    *,
    question: str,
    week_start: str | None = None,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
) -> dict[str, Any]:
    """Answer a user question grounded in stored SQLite business records."""
    add_chat_message(db_path, "user", question)
    records = query_records(db_path, week_start=week_start, limit=150)

    if not records:
        reply = "There are no business records in the database yet. Upload a sample file or sync an email first!"
        return add_chat_message(db_path, "assistant", reply)

    if gemini_api_key.strip():
        try:
            client = genai.Client(api_key=gemini_api_key.strip())
            prompt = (
                "You are a helpful AI Business Analyst. Answer the user's question using ONLY "
                "the business records provided below. Cite exact weeks, metric names, and values. "
                "If the answer is not in the data, say so clearly.\n\n"
                f"Records:\n{_format_records_context(records, max_rows=120)}\n\n"
                f"User Question: {question}"
            )
            response = client.models.generate_content(
                model=gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.2),
            )
            answer_text = (response.text or "").strip()
            if answer_text:
                return add_chat_message(db_path, "assistant", answer_text)
        except Exception as exc:
            fallback_note = f"(Gemini unavailable: {exc})\n\n"
            return add_chat_message(
                db_path,
                "assistant",
                fallback_note + _fallback_answer(question, records),
            )

    return add_chat_message(db_path, "assistant", _fallback_answer(question, records))


def _fallback_answer(question: str, records: list[dict[str, Any]]) -> str:
    """Simple keyword-matching answer when Gemini API key is not configured."""
    tokens = [t.lower() for t in question.split() if len(t) > 2]
    matches = [
        r for r in records
        if any(tok in r["metric_name"].lower() or tok in r["category"].lower() for tok in tokens)
    ]
    sample = matches[:8] if matches else records[:8]
    lines = [
        "Here are the closest matching records from your database (configure GEMINI_API_KEY in .env for full AI Q&A):"
    ]
    for r in sample:
        val = r["value_text"] or r["value_num"]
        unit = f" {r['unit']}" if r["unit"] else ""
        lines.append(f"- [{r['week_start']}] {r['metric_name']} ({r['category']}): {val}{unit}")
    return "\n".join(lines)
