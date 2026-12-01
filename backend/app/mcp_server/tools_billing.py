import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows, now_iso, resolve_user_id
from simulator.db import get_crm_conn


def get_billing_transactions(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve billing transactions, duplicates, failed deductions, and disputes for a user."""
    res = fetch_user_rows("transactions", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    txns = [{**r, "is_duplicate": bool(r["is_duplicate"])} for r in res["records"]]
    return {"found": True, "user_id": res["user_id"], "transactions": txns}


def get_invoice_details(invoice_or_txn_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Look up an invoice by invoice_id or transaction_id."""
    clean = invoice_or_txn_id.strip()
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM invoices WHERE id = ? OR transaction_id = ?",
            (clean, clean),
        ).fetchone()
    if not row:
        return {"found": False, "error": f"No invoice found for '{invoice_or_txn_id}'."}
    return {"found": True, "invoice": dict(row)}


def generate_invoice(transaction_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Generate a missing invoice for a completed transaction."""
    with get_crm_conn(db_path) as conn:
        txn = conn.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id.strip(),)).fetchone()
        if not txn:
            return {"generated": False, "error": f"Transaction '{transaction_id}' not found."}
        if txn["invoice_id"]:
            return {"generated": False, "invoice_id": txn["invoice_id"], "message": "Invoice already exists."}
        inv_id = f"inv_{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO invoices (id, user_id, transaction_id, amount, tax_amount, status, issued_at) VALUES (?, ?, ?, ?, ?, 'issued', ?)",
            (inv_id, txn["user_id"], txn["id"], txn["amount"], txn["tax_amount"], now_iso()),
        )
        conn.execute("UPDATE transactions SET invoice_id = ? WHERE id = ?", (inv_id, txn["id"]))
    return {"generated": True, "invoice_id": inv_id, "transaction_id": transaction_id}


def issue_refund(transaction_id: str, amount: float, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Issue a full or partial refund for duplicate payment, failed deduction, or billing error."""
    with get_crm_conn(db_path) as conn:
        txn = conn.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id.strip(),)).fetchone()
        if not txn:
            return {"refunded": False, "error": f"Transaction '{transaction_id}' not found."}
        if amount <= 0 or amount > float(txn["amount"]):
            return {"refunded": False, "error": f"Invalid refund amount {amount} for transaction total {txn['amount']}."}
        new_status = "refunded" if amount >= float(txn["amount"]) else "partially_refunded"
        conn.execute(
            "UPDATE transactions SET status = ?, description = COALESCE(description, '') || ? WHERE id = ?",
            (new_status, f" [Refunded ${amount:.2f}: {reason}]", txn["id"]),
        )
    return {
        "refunded": True,
        "transaction_id": transaction_id,
        "refund_amount": amount,
        "status": new_status,
        "reason": reason,
    }


def apply_billing_adjustment(
    transaction_id: str,
    discount_amount: float = 0.0,
    corrected_tax: float | None = None,
    coupon_code: str | None = None,
    reason: str = "Billing adjustment",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Apply a missing coupon/discount or fix incorrect tax calculation on a transaction."""
    with get_crm_conn(db_path) as conn:
        txn = conn.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id.strip(),)).fetchone()
        if not txn:
            return {"adjusted": False, "error": f"Transaction '{transaction_id}' not found."}
        new_discount = float(txn["discount_amount"]) + max(0.0, discount_amount)
        new_tax = float(corrected_tax) if corrected_tax is not None else float(txn["tax_amount"])
        new_amount = max(0.0, float(txn["amount"]) - max(0.0, discount_amount) - (float(txn["tax_amount"]) - new_tax))
        conn.execute(
            "UPDATE transactions SET amount = ?, tax_amount = ?, discount_amount = ?, coupon_code = COALESCE(?, coupon_code) WHERE id = ?",
            (round(new_amount, 2), round(new_tax, 2), round(new_discount, 2), coupon_code, txn["id"]),
        )
    return {
        "adjusted": True,
        "transaction_id": transaction_id,
        "new_amount": round(new_amount, 2),
        "new_tax": round(new_tax, 2),
        "discount_applied": discount_amount,
        "coupon_code": coupon_code,
        "reason": reason,
    }


def open_payment_dispute(
    user_id_or_email: str,
    transaction_id: str,
    reason: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Open or escalate a payment dispute for an unrecognized or contested transaction."""
    uid = resolve_user_id(user_id_or_email, db_path)
    if not uid:
        return {"opened": False, "error": f"No user found matching '{user_id_or_email}'."}
    with get_crm_conn(db_path) as conn:
        txn = conn.execute("SELECT * FROM transactions WHERE id = ? AND user_id = ?", (transaction_id.strip(), uid)).fetchone()
        if not txn:
            return {"opened": False, "error": f"Transaction '{transaction_id}' not found for user."}
        conn.execute("UPDATE transactions SET dispute_status = 'under_investigation' WHERE id = ?", (txn["id"],))
    return {"opened": True, "transaction_id": transaction_id, "dispute_status": "under_investigation", "reason": reason}
