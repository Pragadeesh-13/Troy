import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import settings
from app.crm_postgres import exec_pg_script, pg_connection

MEMORY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS message_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    message_index INTEGER NOT NULL,
    reporter_email TEXT NOT NULL,
    message_content TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(thread_id, message_index, reporter_email)
);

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

CREATE TABLE IF NOT EXISTS support_tickets (
    thread_id TEXT PRIMARY KEY,
    user_email TEXT NOT NULL DEFAULT '',
    customer_name TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'general_support',
    last_message TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    pending_tool TEXT,
    pending_args_json TEXT,
    pending_risk_reason TEXT,
    is_typing INTEGER NOT NULL DEFAULT 0,
    message_count INTEGER NOT NULL DEFAULT 0,
    troy_paused INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS request_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general_support',
    total_ms INTEGER NOT NULL,
    tool_calls_count INTEGER NOT NULL DEFAULT 0,
    used_fallback INTEGER NOT NULL DEFAULT 0,
    hitl_triggered INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


_PG_MEMORY_INITIALIZED_URL: str | None = None
_INITIALIZED_SQLITE: set[tuple[str, int, int]] = set()
_INIT_LOCK = threading.Lock()


def _use_postgres(db_path: Path | None) -> bool:
    return bool(settings.database_url and db_path is None)


def _sqlite_file_key(target: Path) -> tuple[str, int, int] | None:
    """Identify an initialized SQLite file by resolved path + inode and require content."""
    try:
        stat = target.stat()
    except OSError:
        return None
    if stat.st_size <= 0:
        return None
    return (str(target.resolve()), stat.st_dev, stat.st_ino)


def _init_memory_postgres(url: str) -> None:
    import psycopg
    from app.crm_postgres import row_factory

    with psycopg.connect(url, row_factory=row_factory, prepare_threshold=None) as conn:
        exec_pg_script(conn, MEMORY_SCHEMA_SQL)
        conn.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS is_typing INTEGER NOT NULL DEFAULT 0")
        conn.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS created_at TEXT")
        conn.execute("UPDATE support_tickets SET created_at = updated_at WHERE created_at IS NULL")
        conn.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS message_count INTEGER NOT NULL DEFAULT 0")
        conn.execute("ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS troy_paused INTEGER NOT NULL DEFAULT 0")
        conn.commit()


def _ensure_memory_postgres(url: str) -> None:
    global _PG_MEMORY_INITIALIZED_URL
    if _PG_MEMORY_INITIALIZED_URL == url:
        return
    with _INIT_LOCK:
        if _PG_MEMORY_INITIALIZED_URL == url:
            return
        _init_memory_postgres(url)
        _PG_MEMORY_INITIALIZED_URL = url


def _init_memory_sqlite(target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(MEMORY_SCHEMA_SQL)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(support_tickets)").fetchall()}
        if "is_typing" not in cols:
            conn.execute("ALTER TABLE support_tickets ADD COLUMN is_typing INTEGER NOT NULL DEFAULT 0")
        if "created_at" not in cols:
            conn.execute("ALTER TABLE support_tickets ADD COLUMN created_at TEXT")
            conn.execute("UPDATE support_tickets SET created_at = updated_at WHERE created_at IS NULL")
        if "message_count" not in cols:
            conn.execute("ALTER TABLE support_tickets ADD COLUMN message_count INTEGER NOT NULL DEFAULT 0")
        if "troy_paused" not in cols:
            conn.execute("ALTER TABLE support_tickets ADD COLUMN troy_paused INTEGER NOT NULL DEFAULT 0")
        conn.commit()
    finally:
        conn.close()
    key = _sqlite_file_key(target)
    if key is not None:
        _INITIALIZED_SQLITE.add(key)
    return target


def init_memory_db(db_path: Path | None = None) -> Path | None:
    if _use_postgres(db_path):
        _ensure_memory_postgres(settings.database_url)
        return None
    target = db_path or settings.memory_db_path
    with _INIT_LOCK:
        return _init_memory_sqlite(target)


def _ensure_memory_sqlite(target: Path) -> None:
    key = _sqlite_file_key(target)
    if key is not None and key in _INITIALIZED_SQLITE:
        return
    with _INIT_LOCK:
        key = _sqlite_file_key(target)
        if key is None or key not in _INITIALIZED_SQLITE:
            _init_memory_sqlite(target)


@contextmanager
def get_memory_conn(db_path: Path | None = None) -> Iterator[Any]:
    if _use_postgres(db_path):
        _ensure_memory_postgres(settings.database_url)
        with pg_connection(settings.database_url) as conn:
            yield conn
        return

    target = db_path or settings.memory_db_path
    _ensure_memory_sqlite(target)
    conn = sqlite3.connect(target, timeout=5.0)
    conn.execute("PRAGMA busy_timeout=5000")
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
            "INSERT INTO customer_memories (user_key, category, summary, thread_id) VALUES (?, ?, ?, ?) RETURNING id",
            (clean_key, category, summary.strip(), thread_id),
        )
        return int(cur.fetchone()[0])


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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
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
        return int(cur.fetchone()[0])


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


def upsert_support_ticket(
    thread_id: str,
    user_email: str,
    customer_name: str,
    category: str,
    last_message: str,
    status: str,
    pending_tool: str | None = None,
    pending_args: dict[str, Any] | None = None,
    pending_risk_reason: str | None = None,
    is_typing: bool = False,
    message_count: int | None = None,
    db_path: Path | None = None,
) -> None:
    """Insert or update an active support ticket/thread for the Support Desk queue."""
    with get_memory_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO support_tickets (
                thread_id, user_email, customer_name, category, last_message,
                status, pending_tool, pending_args_json, pending_risk_reason, is_typing, message_count, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
            ON CONFLICT(thread_id) DO UPDATE SET
                user_email = CASE WHEN excluded.user_email != '' THEN excluded.user_email ELSE support_tickets.user_email END,
                customer_name = CASE WHEN excluded.customer_name != '' THEN excluded.customer_name ELSE support_tickets.customer_name END,
                category = CASE WHEN excluded.category != 'general_support' THEN excluded.category ELSE support_tickets.category END,
                last_message = CASE WHEN excluded.last_message != '' THEN excluded.last_message ELSE support_tickets.last_message END,
                status = excluded.status,
                pending_tool = excluded.pending_tool,
                pending_args_json = excluded.pending_args_json,
                pending_risk_reason = excluded.pending_risk_reason,
                is_typing = excluded.is_typing,
                message_count = CASE WHEN ? = 1 THEN excluded.message_count ELSE support_tickets.message_count END,
                updated_at = datetime('now')
            """,
            (
                thread_id,
                user_email.strip().lower(),
                customer_name.strip(),
                category,
                last_message.strip()[:280],
                status,
                pending_tool,
                json.dumps(pending_args) if pending_args is not None else None,
                pending_risk_reason,
                1 if is_typing else 0,
                int(message_count) if message_count is not None else 0,
                1 if message_count is not None else 0,
            ),
        )


def set_ticket_typing(
    thread_id: str,
    user_email: str,
    customer_name: str,
    is_typing: bool,
    db_path: Path | None = None,
) -> None:
    """Update whether the customer is currently typing on a support thread."""
    with get_memory_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO support_tickets (
                thread_id, user_email, customer_name, category, last_message, status, is_typing, created_at, updated_at
            ) VALUES (?, ?, ?, 'general_support', '', 'active', ?, datetime('now'), datetime('now'))
            ON CONFLICT(thread_id) DO UPDATE SET
                user_email = CASE WHEN excluded.user_email != '' THEN excluded.user_email ELSE support_tickets.user_email END,
                customer_name = CASE WHEN excluded.customer_name != '' THEN excluded.customer_name ELSE support_tickets.customer_name END,
                is_typing = excluded.is_typing,
                updated_at = datetime('now')
            """,
            (thread_id, user_email.strip().lower(), customer_name.strip(), 1 if is_typing else 0),
        )


def list_support_tickets(limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    """List support tickets with awaiting_approval prioritized first, then most recently updated."""
    with get_memory_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM support_tickets
            ORDER BY CASE WHEN status = 'awaiting_approval' THEN 0 ELSE 1 END, updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    tickets: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        raw_args = item.pop("pending_args_json", None)
        item["pending_args"] = json.loads(raw_args) if raw_args else None
        item["is_typing"] = bool(item.get("is_typing", 0))
        item["troy_paused"] = bool(item.get("troy_paused", 0))
        tickets.append(item)
    return tickets


def clear_support_tickets(db_path: Path | None = None) -> int:
    """Delete all rows from support_tickets and return deleted count."""
    with get_memory_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM support_tickets")
        return int(cur.rowcount)


def close_support_ticket(thread_id: str, db_path: Path | None = None) -> bool:
    """Close an idle ticket without executing or approving pending actions."""
    with get_memory_conn(db_path) as conn:
        return conn.execute(
            "UPDATE support_tickets SET status='closed', is_typing=0, pending_tool=NULL, pending_args_json=NULL, pending_risk_reason=NULL, updated_at=datetime('now') WHERE thread_id=? AND status NOT IN ('awaiting_approval', 'troy_thinking')",
            (thread_id,),
        ).rowcount > 0


def reset_stale_thinking_tickets(active_thread_ids: set[str] | None = None, db_path: Path | None = None) -> int:
    """Recover tickets left in 'troy_thinking' after a stopped stream or server restart."""
    active = active_thread_ids or set()
    with get_memory_conn(db_path) as conn:
        if active:
            placeholders = ",".join("?" for _ in active)
            cur = conn.execute(
                f"UPDATE support_tickets SET status='active', is_typing=0, updated_at=datetime('now') WHERE status='troy_thinking' AND thread_id NOT IN ({placeholders})",
                tuple(active),
            )
        else:
            cur = conn.execute(
                "UPDATE support_tickets SET status='active', is_typing=0, updated_at=datetime('now') WHERE status='troy_thinking'"
            )
        return int(cur.rowcount)


def clear_ticket_thinking(thread_id: str, db_path: Path | None = None) -> None:
    """Best-effort fallback when a stream cannot read its checkpoint during cleanup."""
    with get_memory_conn(db_path) as conn:
        conn.execute(
            "UPDATE support_tickets SET status='active', is_typing=0, updated_at=datetime('now') WHERE thread_id=? AND status='troy_thinking'",
            (thread_id,),
        )


def set_ticket_troy_paused(thread_id: str, paused: bool, db_path: Path | None = None) -> bool:
    """Pause or resume Troy's automated replies on a support ticket (human takeover)."""
    with get_memory_conn(db_path) as conn:
        return conn.execute(
            "UPDATE support_tickets SET troy_paused = ?, updated_at = datetime('now') WHERE thread_id = ?",
            (1 if paused else 0, thread_id),
        ).rowcount > 0


def delete_support_ticket(thread_id: str, db_path: Path | None = None) -> bool:
    """Remove a queue entry without deleting its conversation or audit history."""
    with get_memory_conn(db_path) as conn:
        return conn.execute("DELETE FROM support_tickets WHERE thread_id = ?", (thread_id,)).rowcount > 0


def get_support_ticket(thread_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    """Fetch a single support ticket by thread_id."""
    with get_memory_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM support_tickets WHERE thread_id = ?", (thread_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    raw_args = item.pop("pending_args_json", None)
    item["pending_args"] = json.loads(raw_args) if raw_args else None
    item["is_typing"] = bool(item.get("is_typing", 0))
    item["troy_paused"] = bool(item.get("troy_paused", 0))
    return item


def record_request_metric(
    thread_id: str,
    category: str,
    total_ms: int,
    tool_calls_count: int,
    used_fallback: bool,
    hitl_triggered: bool,
    db_path: Path | None = None,
) -> None:
    """Record per-turn latency, tool usage, fallback, and HITL metrics."""
    with get_memory_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO request_metrics (
                thread_id, category, total_ms, tool_calls_count, used_fallback, hitl_triggered
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                thread_id,
                category,
                max(0, int(total_ms)),
                max(0, int(tool_calls_count)),
                1 if used_fallback else 0,
                1 if hitl_triggered else 0,
            ),
        )


def get_metrics_summary(db_path: Path | None = None) -> dict[str, Any]:
    """Compute aggregate LLMOps metrics across recorded Troy turns."""
    with get_memory_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM request_metrics ORDER BY id DESC LIMIT 500").fetchall()
    if not rows:
        return {
            "total_turns": 0,
            "avg_latency_ms": 0,
            "p95_latency_ms": 0,
            "avg_tool_calls": 0.0,
            "fallback_rate": 0.0,
            "hitl_rate": 0.0,
            "categories": {},
        }
    latencies = sorted(int(r["total_ms"]) for r in rows)
    n = len(rows)
    p95_idx = min(n - 1, int(0.95 * n))
    cats: dict[str, int] = {}
    for r in rows:
        c = str(r["category"])
        cats[c] = cats.get(c, 0) + 1
    return {
        "total_turns": n,
        "avg_latency_ms": round(sum(latencies) / n),
        "p95_latency_ms": latencies[p95_idx],
        "avg_tool_calls": round(sum(int(r["tool_calls_count"]) for r in rows) / n, 2),
        "fallback_rate": round(sum(int(r["used_fallback"]) for r in rows) / n, 3),
        "hitl_rate": round(sum(int(r["hitl_triggered"]) for r in rows) / n, 3),
        "categories": cats,
    }


def report_agent_message(thread_id: str, message_index: int, reporter_email: str, content: str, reason: str) -> int:
    with get_memory_conn() as conn:
        conn.execute("INSERT INTO message_reports (thread_id, message_index, reporter_email, message_content, reason) VALUES (?, ?, ?, ?, ?) ON CONFLICT(thread_id, message_index, reporter_email) DO UPDATE SET reason=excluded.reason", (thread_id, message_index, reporter_email, content, reason))
        row = conn.execute("SELECT id FROM message_reports WHERE thread_id=? AND message_index=? AND reporter_email=?", (thread_id, message_index, reporter_email)).fetchone()
        return int(row["id"])
