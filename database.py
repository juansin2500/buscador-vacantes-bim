"""SQLite database management for Buscador de Vacantes BIM."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "vacantes.db"

VALID_STATUSES = {"nuevo", "guardado", "postulado", "descartado"}


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dedup_hash TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT NOT NULL,
                region TEXT NOT NULL DEFAULT 'Otro',
                modality TEXT NOT NULL DEFAULT 'Presencial',
                language TEXT NOT NULL DEFAULT 'Inglés',
                source TEXT NOT NULL,
                url TEXT NOT NULL,
                published_date TEXT NOT NULL,
                scraped_at TEXT NOT NULL,
                salary TEXT DEFAULT '',
                description TEXT DEFAULT '',
                tools TEXT DEFAULT '',
                affinity INTEGER NOT NULL DEFAULT 0,
                affinity_notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'nuevo',
                notes TEXT DEFAULT ''
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_affinity ON jobs(affinity DESC);
            CREATE INDEX IF NOT EXISTS idx_jobs_published ON jobs(published_date DESC);
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
            CREATE INDEX IF NOT EXISTS idx_jobs_modality ON jobs(modality);

            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL DEFAULT 'running',
                total_scanned INTEGER DEFAULT 0,
                total_saved INTEGER DEFAULT 0,
                total_new INTEGER DEFAULT 0,
                total_discarded INTEGER DEFAULT 0,
                summary TEXT DEFAULT ''
            );
            """
        )


def make_dedup_hash(title: str, company: str, url: str) -> str:
    """Create a stable deduplication key based on normalized URL or title+company."""
    clean_url = (url or "").split("?")[0].strip().lower().rstrip("/")
    norm_title = " ".join((title or "").lower().split())
    norm_company = " ".join((company or "").lower().split())
    # Prefer normalized title+company if both exist, plus domain/path fallback
    if norm_title and norm_company and norm_company not in {"desconocida", "confidential", "unknown"}:
        raw = f"{norm_title}::{norm_company}"
    else:
        raw = clean_url or f"{norm_title}::{norm_company}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def upsert_job(job: dict[str, Any]) -> bool:
    """Insert a new job if not already present. Returns True if newly inserted."""
    dedup_hash = make_dedup_hash(job["title"], job["company"], job["url"])
    now_iso = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, affinity, description FROM jobs WHERE dedup_hash = ?",
            (dedup_hash,),
        ).fetchone()

        if existing:
            # Update description/affinity if new scrape has richer description
            if len(job.get("description", "")) > len(existing["description"] or ""):
                conn.execute(
                    """
                    UPDATE jobs
                    SET description = ?, tools = ?, affinity = ?, affinity_notes = ?,
                        salary = CASE WHEN salary = '' THEN ? ELSE salary END
                    WHERE id = ?
                    """,
                    (
                        job.get("description", ""),
                        job.get("tools", ""),
                        int(job.get("affinity", 0)),
                        job.get("affinity_notes", ""),
                        job.get("salary", ""),
                        existing["id"],
                    ),
                )
            return False

        conn.execute(
            """
            INSERT INTO jobs (
                dedup_hash, title, company, location, region, modality, language,
                source, url, published_date, scraped_at, salary, description,
                tools, affinity, affinity_notes, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'nuevo')
            """,
            (
                dedup_hash,
                job["title"],
                job["company"],
                job["location"],
                job.get("region", "Otro"),
                job.get("modality", "Presencial"),
                job.get("language", "Inglés"),
                job["source"],
                job["url"],
                job.get("published_date", now_iso[:10]),
                now_iso,
                job.get("salary", ""),
                job.get("description", ""),
                job.get("tools", ""),
                int(job.get("affinity", 0)),
                job.get("affinity_notes", ""),
            ),
        )
        return True


def list_jobs(
    modality: str = "",
    language: str = "",
    tool: str = "",
    status: str = "",
    region: str = "",
    search: str = "",
    min_affinity: int = 0,
    sort_by: str = "affinity_date",
    include_discarded: bool = False,
) -> list[dict[str, Any]]:
    clauses: list[str] = ["affinity >= ?"]
    params: list[Any] = [int(min_affinity)]

    if modality:
        clauses.append("modality = ?")
        params.append(modality)
    if language:
        clauses.append("language = ?")
        params.append(language)
    if region:
        clauses.append("region = ?")
        params.append(region)
    if status:
        clauses.append("status = ?")
        params.append(status)
    elif not include_discarded:
        clauses.append("status != 'descartado'")

    if tool:
        clauses.append("LOWER(tools) LIKE ?")
        params.append(f"%{tool.lower()}%")

    if search:
        like = f"%{search.lower()}%"
        clauses.append(
            "(LOWER(title) LIKE ? OR LOWER(company) LIKE ? OR LOWER(location) LIKE ? OR LOWER(description) LIKE ? OR LOWER(tools) LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    order_map = {
        "affinity_date": "affinity DESC, published_date DESC, id DESC",
        "date_affinity": "published_date DESC, affinity DESC, id DESC",
        "affinity": "affinity DESC, id DESC",
        "date": "published_date DESC, id DESC",
    }
    order_sql = order_map.get(sort_by, order_map["affinity_date"])
    where_sql = " AND ".join(clauses)

    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM jobs WHERE {where_sql} ORDER BY {order_sql}",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def update_job_status(job_id: int, status: str) -> bool:
    if status not in VALID_STATUSES:
        return False
    with get_connection() as conn:
        cur = conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
        return cur.rowcount > 0


def get_stats() -> dict[str, Any]:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM jobs WHERE status != 'descartado'").fetchone()[0]
        nuevas = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'nuevo'").fetchone()[0]
        guardadas = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'guardado'").fetchone()[0]
        postuladas = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'postulado'").fetchone()[0]
        descartadas = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'descartado'").fetchone()[0]
        remotas = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE modality = 'Remoto' AND status != 'descartado'"
        ).fetchone()[0]
        avg_aff = conn.execute(
            "SELECT ROUND(AVG(affinity), 1) FROM jobs WHERE status != 'descartado'"
        ).fetchone()[0] or 0

        # Gather distinct tools
        tool_rows = conn.execute("SELECT tools FROM jobs WHERE tools != ''").fetchall()
        tool_counts: dict[str, int] = {}
        for row in tool_rows:
            for t in row["tools"].split(","):
                t = t.strip()
                if t:
                    tool_counts[t] = tool_counts.get(t, 0) + 1
        top_tools = sorted(tool_counts.items(), key=lambda x: (-x[1], x[0]))

        last_run = conn.execute(
            "SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()

    return {
        "total": total,
        "nuevas": nuevas,
        "guardadas": guardadas,
        "postuladas": postuladas,
        "descartadas": descartadas,
        "remotas": remotas,
        "avg_affinity": avg_aff,
        "tools": [t for t, _ in top_tools],
        "last_run": dict(last_run) if last_run else None,
    }


def start_scrape_run() -> int:
    now_iso = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO scrape_runs (started_at, status) VALUES (?, 'running')",
            (now_iso,),
        )
        return int(cur.lastrowid)


def finish_scrape_run(
    run_id: int,
    status: str,
    total_scanned: int,
    total_saved: int,
    total_new: int,
    total_discarded: int,
    summary: str,
) -> None:
    now_iso = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE scrape_runs
            SET finished_at = ?, status = ?, total_scanned = ?, total_saved = ?,
                total_new = ?, total_discarded = ?, summary = ?
            WHERE id = ?
            """,
            (now_iso, status, total_scanned, total_saved, total_new, total_discarded, summary, run_id),
        )
