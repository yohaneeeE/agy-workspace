"""Deterministic business KPIs, week-over-week comparisons, and chart series."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from ..db import get_weekly_analysis, list_ingestions, list_weeks, query_records


def _pct_change(current: float, previous: float | None) -> float | None:
    if previous is None or previous == 0:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 2)


def detect_numeric_anomalies(
    current_records: list[dict[str, Any]],
    previous_records: list[dict[str, Any]],
    threshold_pct: float = 20.0,
) -> list[dict[str, Any]]:
    """Detect metrics with >= threshold_pct week-over-week shift."""
    prev_by_metric: dict[str, float] = {}
    for row in previous_records:
        if row["value_num"] is not None:
            name = row["metric_name"]
            prev_by_metric[name] = prev_by_metric.get(name, 0.0) + float(row["value_num"])

    curr_by_metric: dict[str, tuple[float, str]] = {}
    for row in current_records:
        if row["value_num"] is not None:
            name = row["metric_name"]
            total = curr_by_metric.get(name, (0.0, row["unit"]))[0] + float(row["value_num"])
            curr_by_metric[name] = (total, row["unit"])

    anomalies: list[dict[str, Any]] = []
    for name, (curr_val, unit) in curr_by_metric.items():
        prev_val = prev_by_metric.get(name)
        pct = _pct_change(curr_val, prev_val)
        if pct is not None and abs(pct) >= threshold_pct:
            anomalies.append(
                {
                    "metric_name": name,
                    "current": round(curr_val, 2),
                    "previous": round(prev_val, 2) if prev_val is not None else None,
                    "change_pct": pct,
                    "unit": unit,
                    "direction": "up" if pct > 0 else "down",
                }
            )
    anomalies.sort(key=lambda x: abs(x["change_pct"]), reverse=True)
    return anomalies


def build_dashboard_summary(db_path: Path, selected_week: str | None = None) -> dict[str, Any]:
    """Assemble KPI cards, chart series, category breakdown, and recent ingestions."""
    weeks = list_weeks(db_path)
    active_week = selected_week if (selected_week and selected_week in weeks) else (weeks[0] if weeks else None)

    previous_week: str | None = None
    if active_week and active_week in weeks:
        idx = weeks.index(active_week)
        if idx + 1 < len(weeks):
            previous_week = weeks[idx + 1]

    all_records = query_records(db_path, limit=2000)
    current_records = [r for r in all_records if r["week_start"] == active_week] if active_week else []
    previous_records = [r for r in all_records if r["week_start"] == previous_week] if previous_week else []

    # Aggregate metrics for active & previous week
    def aggregate_by_metric(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        grouped: dict[str, dict[str, Any]] = {}
        for row in rows:
            if row["value_num"] is None:
                continue
            key = row["metric_name"]
            entry = grouped.setdefault(
                key,
                {
                    "metric_name": key,
                    "category": row["category"],
                    "unit": row["unit"],
                    "value": 0.0,
                },
            )
            entry["value"] += float(row["value_num"])
        return grouped

    curr_agg = aggregate_by_metric(current_records)
    prev_agg = aggregate_by_metric(previous_records)

    kpi_cards: list[dict[str, Any]] = []
    for name, info in list(curr_agg.items())[:6]:
        prev_val = prev_agg[name]["value"] if name in prev_agg else None
        kpi_cards.append(
            {
                "metric_name": name,
                "category": info["category"],
                "value": round(info["value"], 2),
                "unit": info["unit"],
                "previous_value": round(prev_val, 2) if prev_val is not None else None,
                "change_pct": _pct_change(info["value"], prev_val),
            }
        )

    # Weekly trend series for top numeric metrics across chronological weeks
    top_metric_names = [k["metric_name"] for k in kpi_cards[:4]]
    week_metric_totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in all_records:
        if row["value_num"] is None:
            continue
        if not top_metric_names or row["metric_name"] in top_metric_names:
            week_metric_totals[row["week_start"]][row["metric_name"]] += float(row["value_num"])

    trend_series: list[dict[str, Any]] = []
    for wk in sorted(weeks):
        point: dict[str, Any] = {"week_start": wk}
        for name in top_metric_names:
            point[name] = round(week_metric_totals[wk].get(name, 0.0), 2)
        trend_series.append(point)

    # Category summary for active week
    cat_totals: dict[str, int] = defaultdict(int)
    for row in current_records:
        cat_totals[row["category"]] += 1
    category_breakdown = [{"category": cat, "count": cnt} for cat, cnt in cat_totals.items()]

    unsynced_count = sum(1 for r in all_records if r["synced_to_sheets"] == 0)

    return {
        "active_week": active_week,
        "previous_week": previous_week,
        "weeks": weeks,
        "total_records": len(all_records),
        "unsynced_records": unsynced_count,
        "kpi_cards": kpi_cards,
        "trend_metrics": top_metric_names,
        "trend_series": trend_series,
        "category_breakdown": category_breakdown,
        "anomalies": detect_numeric_anomalies(current_records, previous_records),
        "analysis": get_weekly_analysis(db_path, active_week),
        "recent_ingestions": list_ingestions(db_path, limit=15),
    }
