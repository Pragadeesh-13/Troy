from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from simulator.db import get_crm_conn


def now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def resolve_user_id(user_id_or_email: str, db_path: Path | None = None) -> str | None:
    """Resolve an email or user_id to a canonical user_id, or None if not found."""
    clean = user_id_or_email.strip()
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE id = ? OR lower(email) = lower(?)",
            (clean, clean),
        ).fetchone()
    return str(row["id"]) if row else None


def fetch_user_rows(
    table: str,
    user_id_or_email: str,
    order_col: str = "created_at",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Fetch all rows for a user from a given CRM table."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"found": False, "error": f"No user found matching '{user_id_or_email}'."}
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM {table} WHERE user_id = ? ORDER BY {order_col} DESC",
            (uid,),
        ).fetchall()
    return {"found": True, "user_id": uid, "records": [dict(r) for r in rows]}
