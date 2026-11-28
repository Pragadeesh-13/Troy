import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import settings

MEMORY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customer_memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_key TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'account_auth',
    summary TEXT NOT NULL,
    thread_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_memories_user_key ON customer_memories(user_key);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    user_key TEXT,
    tool_name TEXT NOT NULL,
    args_json TEXT NOT NULL,
    risk_tier TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    operator_note TEXT,
    result_json TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_audit_thread ON audit_logs(thread_id);
"""


def init_memory_db(db_path: Path | None = None) -> Path:
    target = db_path or settings.memory_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.executescript(MEMORY_SCHEMA_SQL)
        conn.commit()
    return target


@contextmanager
def get_memory_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target = db_path or settings.memory_db_path
    init_memory_db(target)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def add_customer_memory(
    user_key: str,
    summary: str,
    category: str = "account_auth",
    thread_id: str | None = None,
    db_path: Path | None = None,
) -> int:
    """Persist a cross-session episodic memory for a customer."""
    clean_key = user_key.strip().lower()
    with get_memory_conn(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO customer_memories (user_key, category, summary, thread_id) VALUES (?, ?, ?, ?)",
            (clean_key, category, summary.strip(), thread_id),
        )
        return int(cur.lastrowid)


def get_customer_memories(
    user_key: str,
    limit: int = 10,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Retrieve recent cross-session memories for a customer."""
    clean_key = user_key.strip().lower()
    with get_memory_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM customer_memories WHERE user_key = ? ORDER BY id DESC LIMIT ?",
            (clean_key, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def log_tool_audit(
    thread_id: str,
    tool_name: str,
    args: dict[str, Any],
    risk_tier: str,
    approval_status: str,
    result: Any = None,
    user_key: str | None = None,
    operator_note: str | None = None,
    db_path: Path | None = None,
) -> int:
    """Append an immutable audit record for an MCP tool execution or rejection."""
    with get_memory_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO audit_logs (
                thread_id, user_key, tool_name, args_json, risk_tier,
                approval_status, operator_note, result_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                thread_id,
                user_key.strip().lower() if user_key else None,
                tool_name,
                json.dumps(args),
                risk_tier,
                approval_status,
                operator_note,
                json.dumps(result) if result is not None else None,
            ),
        )
        return int(cur.lastrowid)


def get_audit_logs(
    thread_id: str | None = None,
    user_key: str | None = None,
    limit: int = 50,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Query audit logs optionally filtered by thread_id or user_key."""
    clauses: list[str] = []
    params: list[Any] = []
    if thread_id:
        clauses.append("thread_id = ?")
        params.append(thread_id)
    if user_key:
        clauses.append("user_key = ?")
        params.append(user_key.strip().lower())

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with get_memory_conn(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM audit_logs {where} ORDER BY id DESC LIMIT ?",
            params,
        ).fetchall()
    return [dict(r) for r in rows]
