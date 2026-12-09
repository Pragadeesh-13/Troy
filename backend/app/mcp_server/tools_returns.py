import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, resolve_user_id
from simulator.db import get_crm_conn


def get_return_warranty_records(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve return eligibility, warranty claims, repair stages, pickup status, and refund disputes."""
    res = fetch_user_rows("returns_warranty", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    records = [
        {
            **r,
            "pickup_scheduled": bool(r["pickup_scheduled"]),
            "extended_warranty_eligible": bool(r["extended_warranty_eligible"]),
        }
        for r in res["records"]
    ]
    return {"found": True, "user_id": res["user_id"], "records": records, "automatic_monitoring": False}


def initiate_return_or_warranty(
    user_id_or_email: str,
    order_id: str,
    record_type: str,
    reason: str,
    schedule_pickup_date: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Create or update a return, replacement, warranty claim, or repair request and optionally schedule pickup."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"created": False, "error": f"No user found matching '{user_id_or_email}'."}
    with get_crm_conn(db_path) as conn:
        ord_row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id.strip(),)).fetchone()
        if not ord_row:
            return {"created": False, "error": f"Order '{order_id}' not found."}
        rec_id = f"ret_{uuid.uuid4().hex[:6]}"
        pickup_flag = 1 if schedule_pickup_date else 0
        conn.execute(
            """
            INSERT INTO returns_warranty (
                id, user_id, order_id, product_id, record_type, status, eligibility,
                pickup_scheduled, pickup_date, expected_refund_amount, reason
            ) VALUES (?, ?, ?, ?, ?, 'approved', 'eligible', ?, ?, ?, ?)
            """,
            (rec_id, uid, ord_row["id"], ord_row["product_id"], record_type, pickup_flag, schedule_pickup_date, ord_row["total_amount"], reason),
        )
    return {
        "created": True,
        "record_id": rec_id,
        "order_id": order_id,
        "record_type": record_type,
        "pickup_scheduled": bool(schedule_pickup_date),
        "pickup_date": schedule_pickup_date,
    }


def schedule_return_pickup(record_id: str, pickup_date: str, db_path: Path | None = None) -> dict[str, Any]:
    """Schedule a carrier pickup for an existing return or repair record."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id FROM returns_warranty WHERE id = ?", (record_id.strip(),)).fetchone()
        if not row:
            return {"scheduled": False, "error": f"Record '{record_id}' not found."}
        conn.execute(
            "UPDATE returns_warranty SET pickup_scheduled = 1, pickup_date = ? WHERE id = ?",
            (pickup_date.strip(), row["id"]),
        )
    return {"scheduled": True, "record_id": record_id, "pickup_date": pickup_date.strip()}


def adjust_return_refund(record_id: str, approved_refund: float, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Resolve a return refund amount dispute by updating the approved refund amount."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM returns_warranty WHERE id = ?", (record_id.strip(),)).fetchone()
        if not row:
            return {"adjusted": False, "error": f"Record '{record_id}' not found."}
        conn.execute(
            "UPDATE returns_warranty SET refund_amount = ?, status = 'refund_adjusted' WHERE id = ?",
            (approved_refund, row["id"]),
        )
    return {"adjusted": True, "record_id": record_id, "approved_refund": approved_refund, "reason": reason, "payout_confirmed": False, "next_step": "The approved amount was corrected only. Payment settlement must be verified separately; this action supplies no payout date."}
