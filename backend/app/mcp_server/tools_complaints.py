import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, resolve_user_id
from simulator.db import get_crm_conn


def get_customer_complaints(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve open and historical customer complaints, wait times, and escalation status."""
    res = fetch_user_rows("complaints", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    items = [{**r, "escalated_to_manager": bool(r["escalated_to_manager"])} for r in res["records"]]
    return {"found": True, "user_id": res["user_id"], "complaints": items}


def log_customer_complaint(
    user_id_or_email: str,
    subject: str,
    category: str,
    notes: str,
    severity: str = "medium",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Log a new customer complaint (poor service, misleading info, wait time, unfulfilled commitment)."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"logged": False, "error": f"No user found matching '{user_id_or_email}'."}
    cmp_id = f"cmp_{uuid.uuid4().hex[:6]}"
    with get_crm_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO complaints (id, user_id, subject, category, severity, status, notes) VALUES (?, ?, ?, ?, ?, 'open', ?)",
            (cmp_id, uid, subject, category, severity, notes),
        )
    return {"logged": True, "complaint_id": cmp_id, "category": category, "severity": severity}


def escalate_to_manager(complaint_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Escalate a customer complaint to a support manager."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id FROM complaints WHERE id = ?", (complaint_id.strip(),)).fetchone()
        if not row:
            return {"escalated": False, "error": f"Complaint '{complaint_id}' not found."}
        conn.execute(
            "UPDATE complaints SET escalated_to_manager = 1, status = 'escalated_to_manager', notes = COALESCE(notes, '') || ? WHERE id = ?",
            (f" [Escalated: {reason}]", row["id"]),
        )
    return {"escalated": True, "complaint_id": complaint_id, "reason": reason}


def issue_goodwill_compensation(
    complaint_id: str,
    amount: float,
    reason: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Issue goodwill credit or compensation for a verified customer complaint."""
    if amount <= 0:
        return {"issued": False, "error": "Compensation amount must be positive."}
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id FROM complaints WHERE id = ?", (complaint_id.strip(),)).fetchone()
        if not row:
            return {"issued": False, "error": f"Complaint '{complaint_id}' not found."}
        conn.execute(
            "UPDATE complaints SET compensation_status = 'approved', compensation_amount = ?, status = 'resolved' WHERE id = ?",
            (amount, row["id"]),
        )
    return {"issued": True, "complaint_id": complaint_id, "compensation_amount": amount, "reason": reason}
