"""SQLite database initialization and data access helpers."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .models import AIAnalysisPayload, ExtractedMetric


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row dicts and foreign keys enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path) -> None:
    """Create database tables if they do not exist."""
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS ingestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type TEXT NOT NULL,
                message_id TEXT NOT NULL UNIQUE,
                sender TEXT NOT NULL DEFAULT '',
                subject TEXT NOT NULL DEFAULT '',
                received_at TEXT NOT NULL,
                week_start TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'completed',
                records_count INTEGER NOT NULL DEFAULT 0,
                synced_to_sheets INTEGER NOT NULL DEFAULT 0,
                error_message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS metric_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ingestion_id INTEGER NOT NULL REFERENCES ingestions(id) ON DELETE CASCADE,
                week_start TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'General',
                value_num REAL,
                value_text TEXT NOT NULL DEFAULT '',
                unit TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                synced_to_sheets INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_metric_records_week
                ON metric_records(week_start);
            CREATE INDEX IF NOT EXISTS idx_metric_records_category
                ON metric_records(category);

            CREATE TABLE IF NOT EXISTS weekly_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                week_start TEXT NOT NULL UNIQUE,
                summary_md TEXT NOT NULL,
                highlights_json TEXT NOT NULL DEFAULT '[]',
                anomalies_json TEXT NOT NULL DEFAULT '[]',
                recommendations_json TEXT NOT NULL DEFAULT '[]',
                generated_by TEXT NOT NULL DEFAULT 'fallback',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def ingestion_exists(db_path: Path, message_id: str) -> bool:
    """Return True if an ingestion with this unique message_id already exists."""
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM ingestions WHERE message_id = ?",
            (message_id,),
        ).fetchone()
        return row is not None


def save_ingestion_and_records(
    db_path: Path,
    *,
    source_type: str,
    message_id: str,
    sender: str,
    subject: str,
    received_at: str,
    week_start: str,
    metrics: list[ExtractedMetric],
) -> int:
    """Persist an ingestion event and its extracted metrics atomically."""
    now = _utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO ingestions (
                source_type, message_id, sender, subject, received_at,
                week_start, status, records_count, synced_to_sheets, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'completed', ?, 0, ?)
            """,
            (source_type, message_id, sender, subject, received_at, week_start, len(metrics), now),
        )
        ingestion_id = int(cur.lastrowid)

        for item in metrics:
            conn.execute(
                """
                INSERT INTO metric_records (
                    ingestion_id, week_start, metric_name, category,
                    value_num, value_text, unit, notes, synced_to_sheets, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    ingestion_id,
                    item.week_start or week_start,
                    item.metric_name.strip(),
                    item.category.strip() or "General",
                    item.value_num,
                    item.value_text,
                    item.unit.strip(),
                    item.notes.strip(),
                    now,
                ),
            )
    return ingestion_id


def list_weeks(db_path: Path) -> list[str]:
    """Return distinct week_start values ordered newest-first."""
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT DISTINCT week_start FROM metric_records ORDER BY week_start DESC"
        ).fetchall()
        return [r["week_start"] for r in rows]


def query_records(
    db_path: Path,
    *,
    week_start: str | None = None,
    category: str | None = None,
    search: str | None = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Query metric records joined with ingestion metadata."""
    clauses = ["1=1"]
    params: list[Any] = []
    if week_start:
        clauses.append("r.week_start = ?")
        params.append(week_start)
    if category:
        clauses.append("LOWER(r.category) = LOWER(?)")
        params.append(category)
    if search:
        like = f"%{search.strip()}%"
        clauses.append("(r.metric_name LIKE ? OR r.category LIKE ? OR r.notes LIKE ? OR i.subject LIKE ?)")
        params.extend([like, like, like, like])

    sql = f"""
        SELECT r.id, r.ingestion_id, r.week_start, r.metric_name, r.category,
               r.value_num, r.value_text, r.unit, r.notes, r.synced_to_sheets,
               r.created_at, i.source_type, i.sender, i.subject
        FROM metric_records r
        JOIN ingestions i ON i.id = r.ingestion_id
        WHERE {' AND '.join(clauses)}
        ORDER BY r.week_start DESC, r.id DESC
        LIMIT ?
    """
    params.append(limit)
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]


def list_ingestions(db_path: Path, limit: int = 30) -> list[dict[str, Any]]:
    """Return recent email/upload ingestion logs."""
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, source_type, message_id, sender, subject, received_at,
                   week_start, status, records_count, synced_to_sheets, created_at
            FROM ingestions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_unsynced_records(db_path: Path) -> list[dict[str, Any]]:
    """Return records not yet pushed to Google Sheets."""
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT r.id, r.ingestion_id, r.week_start, r.metric_name, r.category,
                   r.value_num, r.value_text, r.unit, r.notes,
                   i.source_type, i.sender, i.subject
            FROM metric_records r
            JOIN ingestions i ON i.id = r.ingestion_id
            WHERE r.synced_to_sheets = 0
            ORDER BY r.week_start ASC, r.id ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def mark_records_synced(db_path: Path, record_ids: list[int]) -> None:
    """Mark exported records and fully synced ingestions as synced_to_sheets=1."""
    if not record_ids:
        return
    placeholders = ",".join("?" for _ in record_ids)
    with get_conn(db_path) as conn:
        conn.execute(
            f"UPDATE metric_records SET synced_to_sheets = 1 WHERE id IN ({placeholders})",
            record_ids,
        )
        conn.execute(
            """
            UPDATE ingestions
            SET synced_to_sheets = 1
            WHERE id IN (
                SELECT DISTINCT ingestion_id FROM metric_records
                GROUP BY ingestion_id
                HAVING SUM(CASE WHEN synced_to_sheets = 0 THEN 1 ELSE 0 END) = 0
            )
            """
        )


def save_weekly_analysis(
    db_path: Path,
    *,
    week_start: str,
    payload: AIAnalysisPayload,
    generated_by: str,
) -> dict[str, Any]:
    """Insert or replace the weekly analysis entry for a week."""
    now = _utc_now()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO weekly_analyses (
                week_start, summary_md, highlights_json, anomalies_json,
                recommendations_json, generated_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(week_start) DO UPDATE SET
                summary_md = excluded.summary_md,
                highlights_json = excluded.highlights_json,
                anomalies_json = excluded.anomalies_json,
                recommendations_json = excluded.recommendations_json,
                generated_by = excluded.generated_by,
                created_at = excluded.created_at
            """,
            (
                week_start,
                payload.summary,
                json.dumps(payload.highlights),
                json.dumps(payload.anomalies),
                json.dumps(payload.recommendations),
                generated_by,
                now,
            ),
        )
    return get_weekly_analysis(db_path, week_start) or {}


def get_weekly_analysis(db_path: Path, week_start: str | None = None) -> dict[str, Any] | None:
    """Fetch weekly analysis for a specific week, or the latest week if omitted."""
    with get_conn(db_path) as conn:
        if week_start:
            row = conn.execute(
                "SELECT * FROM weekly_analyses WHERE week_start = ?",
                (week_start,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM weekly_analyses ORDER BY week_start DESC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "week_start": row["week_start"],
            "summary": row["summary_md"],
            "highlights": json.loads(row["highlights_json"]),
            "anomalies": json.loads(row["anomalies_json"]),
            "recommendations": json.loads(row["recommendations_json"]),
            "generated_by": row["generated_by"],
            "created_at": row["created_at"],
        }


def add_chat_message(db_path: Path, role: str, content: str) -> dict[str, Any]:
    """Append a chat message and return the stored row."""
    now = _utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO chat_messages (role, content, created_at) VALUES (?, ?, ?)",
            (role, content, now),
        )
        msg_id = int(cur.lastrowid)
    return {"id": msg_id, "role": role, "content": content, "created_at": now}


def list_chat_messages(db_path: Path, limit: int = 50) -> list[dict[str, Any]]:
    """Return recent chat messages in chronological order."""
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, created_at
            FROM chat_messages
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
