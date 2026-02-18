"""SQLite database for job applications."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from config import DB_PATH

DB_PATH = Path(DB_PATH)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                position TEXT,
                status TEXT DEFAULT 'Applied',
                notes TEXT,
                job_url TEXT,
                source_email_id TEXT,
                applied_date TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                last_updated TEXT DEFAULT (datetime('now')),
                UNIQUE(source_email_id)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_applications_source_email_id
            ON applications(source_email_id)
        """)


def get_all_applications():
    with get_db() as conn:
        rows = conn.execute("""
            SELECT id, company, position, status, notes, job_url, source_email_id,
                   applied_date, created_at, last_updated
            FROM applications
            ORDER BY COALESCE(applied_date, date(last_updated)) DESC
        """).fetchall()
    return [dict(r) for r in rows]


def add_application(company, position="", status="Applied", notes="", job_url="", source_email_id=None, applied_date=None):
    with get_db() as conn:
        cur = conn.execute("""
            INSERT OR REPLACE INTO applications
            (company, position, status, notes, job_url, source_email_id, applied_date, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """, (company, position, status, notes or "", job_url or "", source_email_id, applied_date))
        return cur.lastrowid


def update_application(app_id, **kwargs):
    allowed = {"company", "position", "status", "notes", "job_url", "applied_date", "source_email_id"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return
    sets = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [app_id]
    with get_db() as conn:
        conn.execute(f"UPDATE applications SET {sets}, last_updated = datetime('now') WHERE id = ?", values)


def delete_application(app_id):
    with get_db() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))


def get_application_by_id(app_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
    return dict(row) if row else None


def get_application_by_source_email_id(source_email_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM applications WHERE source_email_id = ?", (source_email_id,)).fetchone()
    return dict(row) if row else None


def get_most_recent_application_by_company(company):
    """Return the most recent application for this company (for status updates)."""
    if not company:
        return None
    with get_db() as conn:
        row = conn.execute("""
            SELECT * FROM applications
            WHERE company = ?
            ORDER BY COALESCE(applied_date, date(last_updated)) DESC
            LIMIT 1
        """, (company.strip(),)).fetchone()
    return dict(row) if row else None


# Cleanup: remove entries that are verification/setup or garbage (by source_email_id list)
def delete_applications_by_source_ids(source_email_ids):
    if not source_email_ids:
        return
    with get_db() as conn:
        placeholders = ",".join("?" * len(source_email_ids))
        conn.execute(f"DELETE FROM applications WHERE source_email_id IN ({placeholders})", source_email_ids)


def get_all_notes_for_fix():
    with get_db() as conn:
        rows = conn.execute("SELECT id, company, notes FROM applications WHERE notes IS NOT NULL AND notes != ''").fetchall()
    return [dict(r) for r in rows]
