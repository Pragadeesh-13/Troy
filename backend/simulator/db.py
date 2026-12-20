import sqlite3
import threading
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

CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    amount REAL NOT NULL,
    tax_amount REAL NOT NULL DEFAULT 0.0,
    discount_amount REAL NOT NULL DEFAULT 0.0,
    coupon_code TEXT,
    currency TEXT NOT NULL DEFAULT 'USD',
    status TEXT NOT NULL,
    payment_method TEXT NOT NULL,
    invoice_id TEXT,
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    dispute_status TEXT,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    transaction_id TEXT NOT NULL,
    amount REAL NOT NULL,
    tax_amount REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'issued',
    issued_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (transaction_id) REFERENCES transactions(id)
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    total_amount REAL NOT NULL,
    status TEXT NOT NULL,
    shipping_address TEXT NOT NULL,
    tracking_number TEXT,
    carrier TEXT,
    delivery_status TEXT NOT NULL,
    estimated_delivery TEXT,
    items_missing TEXT,
    is_damaged INTEGER NOT NULL DEFAULT 0,
    wrong_item INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    plan_name TEXT NOT NULL,
    status TEXT NOT NULL,
    auto_renew INTEGER NOT NULL DEFAULT 1,
    price REAL NOT NULL,
    usage_limit INTEGER NOT NULL DEFAULT 1000,
    current_usage INTEGER NOT NULL DEFAULT 0,
    trial_ends_at TEXT,
    renews_at TEXT,
    license_key TEXT,
    license_status TEXT NOT NULL DEFAULT 'active',
    features_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS system_diagnostics (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    component TEXT NOT NULL,
    error_code TEXT,
    status TEXT NOT NULL,
    browser TEXT,
    api_endpoint TEXT,
    sync_status TEXT,
    upload_status TEXT,
    notification_status TEXT,
    detail TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    bulk_discount_tier TEXT,
    stock_count INTEGER NOT NULL DEFAULT 0,
    availability_status TEXT NOT NULL,
    specs_json TEXT NOT NULL DEFAULT '{}',
    compatibility_json TEXT NOT NULL DEFAULT '[]',
    doc_url TEXT,
    demo_available INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS returns_warranty (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    record_type TEXT NOT NULL,
    status TEXT NOT NULL,
    eligibility TEXT NOT NULL DEFAULT 'eligible',
    pickup_scheduled INTEGER NOT NULL DEFAULT 0,
    pickup_date TEXT,
    refund_amount REAL NOT NULL DEFAULT 0.0,
    expected_refund_amount REAL NOT NULL DEFAULT 0.0,
    extended_warranty_eligible INTEGER NOT NULL DEFAULT 1,
    repair_stage TEXT,
    reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS complaints (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'open',
    wait_time_minutes INTEGER NOT NULL DEFAULT 0,
    repeat_count INTEGER NOT NULL DEFAULT 1,
    escalated_to_manager INTEGER NOT NULL DEFAULT 0,
    compensation_status TEXT DEFAULT 'none',
    compensation_amount REAL NOT NULL DEFAULT 0.0,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS security_incidents (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    incident_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    ip_address TEXT,
    detail TEXT,
    data_export_status TEXT,
    data_deletion_status TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS feedback_requests (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    feedback_type TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted',
    votes INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""

_INITIALIZED_SQLITE: set[tuple[str, int, int]] = set()
_INIT_LOCK = threading.Lock()


def _sqlite_file_key(target: Path) -> tuple[str, int, int] | None:
    """Identify an initialized SQLite file by resolved path + inode and require content."""
    try:
        stat = target.stat()
    except OSError:
        return None
    if stat.st_size <= 0:
        return None
    return (str(target.resolve()), stat.st_dev, stat.st_ino)


def _init_crm_sqlite(target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()
    key = _sqlite_file_key(target)
    if key is not None:
        _INITIALIZED_SQLITE.add(key)
    return target


def init_crm_db(db_path: Path | None = None) -> Path | None:
    """Initialize the CRM simulator SQLite schema."""
    if settings.database_url and db_path is None:
        from app.crm_postgres import init_pg_schema
        init_pg_schema(settings.database_url, SCHEMA_SQL)
        return None
    target = db_path or settings.crm_db_path
    with _INIT_LOCK:
        return _init_crm_sqlite(target)


def _ensure_crm_sqlite(target: Path) -> None:
    key = _sqlite_file_key(target)
    if key is not None and key in _INITIALIZED_SQLITE:
        return
    with _INIT_LOCK:
        key = _sqlite_file_key(target)
        if key is None or key not in _INITIALIZED_SQLITE:
            _init_crm_sqlite(target)


@contextmanager
def get_crm_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with Row factory enabled."""
    if settings.database_url and db_path is None:
        from app.crm_postgres import customer_scope, pg_connection
        with pg_connection(settings.database_url, scope_uid=customer_scope.get()) as conn:
            yield conn
        return
    target = db_path or settings.crm_db_path
    _ensure_crm_sqlite(target)
    conn = sqlite3.connect(target, timeout=5.0)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
