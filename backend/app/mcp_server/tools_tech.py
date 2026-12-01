import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, resolve_user_id
from simulator.db import get_crm_conn


def get_system_diagnostics(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve technical diagnostics (crashes, API errors, sync/upload/notification status, browser)."""
    res = fetch_user_rows("system_diagnostics", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    return {"found": True, "user_id": res["user_id"], "diagnostics": res["records"]}


def trigger_data_resync(user_id_or_email: str, component: str = "all", db_path: Path | None = None) -> dict[str, Any]:
    """Trigger a data resync and reset stalled upload/notification pipelines for a user."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"resynced": False, "error": f"No user found matching '{user_id_or_email}'."}
    with get_crm_conn(db_path) as conn:
        conn.execute(
            """
            UPDATE system_diagnostics
            SET sync_status = 'healthy', upload_status = 'healthy', notification_status = 'healthy', status = 'resolved'
            WHERE user_id = ?
            """,
            (uid,),
        )
    return {"resynced": True, "user_id": uid, "component": component, "status": "healthy"}


def create_engineering_ticket(
    user_id_or_email: str,
    component: str,
    summary: str,
    severity: str = "high",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Escalate a technical bug (crash, API 5xx, browser issue, corrupted data, third-party failure) to engineering."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"created": False, "error": f"No user found matching '{user_id_or_email}'."}
    diag_id = f"diag_{uuid.uuid4().hex[:6]}"
    with get_crm_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO system_diagnostics (id, user_id, component, error_code, status, detail)
            VALUES (?, ?, ?, ?, 'escalated', ?)
            """,
            (diag_id, uid, component, f"ENG_{severity.upper()}", summary),
        )
    return {"created": True, "ticket_id": diag_id, "component": component, "severity": severity, "summary": summary}
