"""Unstructured parsers for PDF attachments and email bodies (Gemini + deterministic fallback)."""

from __future__ import annotations

import io
import json
import re

from google import genai
from google.genai import types
from pypdf import PdfReader

from ..models import ExtractedMetric, ExtractedReport
from .structured import normalize_week_start, parse_number_and_unit

_LINE_METRIC_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?([A-Za-z][A-Za-z0-9 &/()%_-]{1,60}?)\s*[:=-]\s*(.+?)\s*$"
)


def extract_pdf_text(data: bytes) -> str:
    """Extract plain text from PDF bytes."""
    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def _fallback_parse_text(text: str, default_week: str) -> list[ExtractedMetric]:
    """Parse key-value style metric lines when Gemini is unavailable or unconfigured."""
    metrics: list[ExtractedMetric] = []
    current_week = default_week

    week_match = re.search(r"(?:week(?:\s+of|\s+start)?|date)\s*[:=-]\s*([A-Za-z0-9,\-/ ]+)", text, re.IGNORECASE)
    if week_match:
        current_week = normalize_week_start(week_match.group(1), fallback=default_week)

    for line in text.splitlines():
        match = _LINE_METRIC_RE.match(line)
        if not match:
            continue
        label = match.group(1).strip()
        raw_val = match.group(2).strip()
        if label.lower() in {"from", "to", "subject", "date", "week", "week of", "week start", "hi", "hello"}:
            continue

        num, val_text, unit = parse_number_and_unit(raw_val)
        if num is None:
            continue

        category = _infer_category(label)
        metrics.append(
            ExtractedMetric(
                week_start=current_week,
                metric_name=label,
                category=category,
                value_num=num,
                value_text=val_text,
                unit=unit,
                notes="Parsed via rule-based text extractor",
            )
        )
    return metrics


def _infer_category(name: str) -> str:
    """Assign a sensible business category from a metric name."""
    lower = name.lower()
    if any(k in lower for k in ("revenue", "sales", "mrr", "arr", "income", "order", "ticket")):
        return "Sales & Revenue"
    if any(k in lower for k in ("expense", "cost", "spend", "payroll", "burn", "cogs")):
        return "Expenses"
    if any(k in lower for k in ("customer", "lead", "user", "signup", "churn", "conversion", "retention")):
        return "Customers & Growth"
    if any(k in lower for k in ("support", "ticket", "uptime", "delivery", "inventory", "refund")):
        return "Operations"
    return "General"


def parse_unstructured_text(
    text: str,
    *,
    subject: str = "",
    default_week: str | None = None,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
) -> tuple[list[ExtractedMetric], str]:
    """Extract structured metrics from email text or PDF content.

    Returns (metrics, parser_source) where parser_source is 'gemini' or 'fallback'.
    """
    fallback_week = normalize_week_start(default_week)
    cleaned = text.strip()
    if not cleaned:
        return [], "fallback"

    if gemini_api_key.strip():
        try:
            client = genai.Client(api_key=gemini_api_key.strip())
            prompt = (
                "Extract all measurable weekly business metrics from the report below.\n"
                f"Default week_start (Monday ISO YYYY-MM-DD) if not stated: {fallback_week}\n"
                f"Email/Report Subject: {subject}\n\n"
                "Rules:\n"
                "- Normalize each metric into week_start (YYYY-MM-DD), metric_name, category "
                "(e.g. Sales & Revenue, Expenses, Customers & Growth, Operations, General), "
                "value_num (number only), value_text (formatted display string), unit (e.g. USD, %, count), and notes.\n"
                "- Do not invent numbers that do not appear in the text.\n\n"
                f"Report Text:\n{cleaned[:12000]}"
            )
            response = client.models.generate_content(
                model=gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ExtractedReport,
                    temperature=0.1,
                ),
            )
            parsed = ExtractedReport.model_validate(json.loads(response.text or "{}"))
            for m in parsed.metrics:
                m.week_start = normalize_week_start(m.week_start, fallback=fallback_week)
            if parsed.metrics:
                return parsed.metrics, "gemini"
        except Exception:
            # Fall back to deterministic extraction if API rate limit or network error occurs.
            pass

    return _fallback_parse_text(cleaned, fallback_week), "fallback"
