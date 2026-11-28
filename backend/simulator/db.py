import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import settings


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    lock_reason TEXT,
    role TEXT NOT NULL DEFAULT 'viewer',
    permissions_json TEXT NOT NULL DEFAULT '["crm:read"]',
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    mfa_status TEXT NOT NULL DEFAULT 'disabled',
    phone TEXT,
    deletion_hold INTEGER NOT NULL DEFAULT 0,
    deletion_hold_reason TEXT,
    password_reset_sent_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    location TEXT NOT NULL,
    device TEXT NOT NULL,
    success INTEGER NOT NULL,
    failure_reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS otp_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    destination TEXT NOT NULL,
    status TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    ip_address TEXT NOT NULL,
    location TEXT NOT NULL,
    device TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""


def init_crm_db(db_path: Path | None = None) -> Path:
    """Initialize the CRM simulator SQLite schema."""
    target = db_path or settings.crm_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return target


@contextmanager
def get_crm_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with Row factory enabled."""
    target = db_path or settings.crm_db_path
    init_crm_db(target)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
