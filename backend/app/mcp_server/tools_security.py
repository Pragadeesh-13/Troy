import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, resolve_user_id
from simulator.db import get_crm_conn


def get_security_incidents(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve security incidents, suspicious logins, phishing reports, and privacy request status."""
    res = fetch_user_rows("security_incidents", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    return {"found": True, "user_id": res["user_id"], "incidents": res["records"]}


def report_security_incident(
    user_id_or_email: str,
    incident_type: str,
    detail: str,
    severity: str = "high",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Log a phishing report, exposed PII report, unauthorized modification, or security vulnerability."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"reported": False, "error": f"No user found matching '{user_id_or_email}'."}
    sec_id = f"sec_{uuid.uuid4().hex[:6]}"
    with get_crm_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO security_incidents (id, user_id, incident_type, severity, status, detail) VALUES (?, ?, ?, ?, 'triaged', ?)",
            (sec_id, uid, incident_type, severity, detail),
        )
    return {"reported": True, "incident_id": sec_id, "incident_type": incident_type, "severity": severity}


def process_privacy_request(
    user_id_or_email: str,
    request_type: str,
    reason: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Process a GDPR/CCPA request (request_type: data_export or data_deletion). Deletion is blocked by active holds or unsettled refunds."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"processed": False, "error": f"No user found matching '{user_id_or_email}'."}
    req_clean = request_type.strip().lower()
    if req_clean not in ("data_export", "export", "data_deletion", "deletion", "delete"):
        return {"processed": False, "error": "Choose data_export or data_deletion."}
    sec_id = f"sec_{uuid.uuid4().hex[:6]}"
    export_status = "ready_for_download" if "export" in req_clean else "not_requested"
    deletion_status = "scheduled_for_erasure" if "delet" in req_clean else "not_requested"
    with get_crm_conn(db_path) as conn:
        if deletion_status != "not_requested":
            user = conn.execute("SELECT deletion_hold, deletion_hold_reason FROM users WHERE id = ?", (uid,)).fetchone()
            if user["deletion_hold"]:
                return {"processed": False, "error": f"Account has an active deletion hold: {user['deletion_hold_reason']}"}
            pending = conn.execute("SELECT id FROM transactions WHERE user_id = ? AND status = 'pending_refund'", (uid,)).fetchone()
            if pending:
                return {"processed": False, "error": "A refund is still awaiting settlement. Resolve the pending refund before scheduling data deletion."}
        conn.execute(
            """
            INSERT INTO security_incidents (
                id, user_id, incident_type, severity, status, detail, data_export_status, data_deletion_status
            ) VALUES (?, ?, ?, 'medium', 'completed', ?, ?, ?)
            """,
            (sec_id, uid, req_clean, reason, export_status, deletion_status),
        )
    return {
        "processed": True,
        "request_id": sec_id,
        "request_type": req_clean,
        "data_export_status": export_status,
        "data_deletion_status": deletion_status,
    }
