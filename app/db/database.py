from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import settings


def _parse_db_path(url: str) -> Path:
    """Parse sqlite:///./data/db/app.sqlite3 to a Path."""
    path_str = url.replace("sqlite:///", "")
    return Path(path_str).resolve()


def get_connection() -> sqlite3.Connection:
    db_path = _parse_db_path(settings.database_url)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS collections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            source_url TEXT NOT NULL,
            subject TEXT,
            course TEXT,
            output_folder TEXT,
            video_count INTEGER DEFAULT 0,
            status TEXT,
            manifest_json TEXT,
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS collection_videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_id INTEGER,
            order_index INTEGER,
            chapter TEXT,
            title TEXT,
            bvid TEXT,
            aid INTEGER,
            cid INTEGER,
            page INTEGER,
            url TEXT,
            duration INTEGER,
            status TEXT,
            note_path TEXT,
            transcript_path TEXT,
            error TEXT,
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS transcripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_key TEXT UNIQUE,
            source TEXT,
            text TEXT,
            segments_json TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_key TEXT UNIQUE,
            markdown TEXT,
            path TEXT,
            structured_json TEXT,
            created_at TEXT,
            updated_at TEXT
        );
    """)
    conn.commit()
    conn.close()


def migrate_batch_schema() -> None:
    """Idempotent migration for M5 batch processing columns.

    Safe to call multiple times — checks column existence before ALTER TABLE.
    Ensures base tables exist before migration via init_db().
    """
    init_db()  # Ensure base tables exist before migration
    conn = get_connection()

    # Check existing columns on collection_videos
    cols = conn.execute("PRAGMA table_info(collection_videos)").fetchall()
    col_names = {row["name"] for row in cols}
    new_cols = {
        "retry_count": "INTEGER DEFAULT 0",
        "token_usage": "INTEGER DEFAULT 0",
        "processing_time_ms": "INTEGER",
        "started_at": "TEXT",
        "completed_at": "TEXT",
    }
    for col_name, col_def in new_cols.items():
        if col_name not in col_names:
            conn.execute(
                f"ALTER TABLE collection_videos ADD COLUMN {col_name} {col_def}"
            )

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS job_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            manifest_path TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'running',
            total_videos INTEGER NOT NULL DEFAULT 0,
            completed_videos INTEGER NOT NULL DEFAULT 0,
            failed_videos INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS collection_aggregations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_id INTEGER NOT NULL,
            aggregation_type TEXT NOT NULL,
            markdown TEXT,
            generated_at TEXT,
            UNIQUE(collection_id, aggregation_type)
        );
    """)
    conn.commit()
    conn.close()
