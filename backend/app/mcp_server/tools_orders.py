import uuid
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows
from simulator.db import get_crm_conn


def get_user_orders(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve all orders and delivery details for a user."""
    res = fetch_user_rows("orders", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    orders = [
        {**r, "is_damaged": bool(r["is_damaged"]), "wrong_item": bool(r["wrong_item"])}
        for r in res["records"]
    ]
    return {"found": True, "user_id": res["user_id"], "orders": orders}


def track_shipment(order_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Inspect carrier tracking, delivery status, and estimated delivery for an order."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id.strip(),)).fetchone()
    if not row:
        return {"found": False, "error": f"Order '{order_id}' not found."}
    return {
        "found": True,
        "order_id": row["id"],
        "status": row["status"],
        "carrier": row["carrier"],
        "tracking_number": row["tracking_number"],
        "delivery_status": row["delivery_status"],
        "estimated_delivery": row["estimated_delivery"],
        "shipping_address": row["shipping_address"],
        "automatic_monitoring": False,
        "next_update": "Request a fresh tracking lookup; no automatic shipment notifications are registered.",
    }


def cancel_order(order_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Cancel an order that has not yet been delivered."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id.strip(),)).fetchone()
        if not row:
            return {"cancelled": False, "error": f"Order '{order_id}' not found."}
        if row["status"] == "delivered":
            return {"cancelled": False, "error": "Order already delivered; initiate a return instead."}
        conn.execute("UPDATE orders SET status = 'cancelled', delivery_status = 'cancelled' WHERE id = ?", (row["id"],))
    return {"cancelled": True, "order_id": order_id, "reason": reason}


def update_delivery_address(order_id: str, new_address: str, db_path: Path | None = None) -> dict[str, Any]:
    """Update the shipping/delivery address for an in-flight or processing order."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id.strip(),)).fetchone()
        if not row:
            return {"updated": False, "error": f"Order '{order_id}' not found."}
        if row["status"] == "delivered":
            return {"updated": False, "error": "Cannot change address after delivery."}
        conn.execute("UPDATE orders SET shipping_address = ? WHERE id = ?", (new_address.strip(), row["id"]))
    return {"updated": True, "order_id": order_id, "new_address": new_address.strip()}


def create_replacement_order(order_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Create a replacement shipment for damaged, wrong, missing, or lost-in-delivery orders."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id.strip(),)).fetchone()
        if not row:
            return {"created": False, "error": f"Order '{order_id}' not found."}
        rep_id = f"ord_rep_{uuid.uuid4().hex[:5]}"
        conn.execute(
            """
            INSERT INTO orders (
                id, user_id, product_id, product_name, quantity, total_amount, status,
                shipping_address, tracking_number, carrier, delivery_status, estimated_delivery
            ) VALUES (?, ?, ?, ?, ?, 0.0, 'processing', ?, NULL, ?, 'replacement_queued', NULL)
            """,
            (rep_id, row["user_id"], row["product_id"], row["product_name"], row["quantity"], row["shipping_address"], row["carrier"] or "UPS"),
        )
    return {"created": True, "replacement_order_id": rep_id, "original_order_id": order_id, "status": "processing", "delivery_status": "replacement_queued", "estimated_delivery": None, "reason": reason, "customer_verification_required": True, "next_step": "The replacement is queued, not delivered. Keep the delivery issue open until the customer confirms receipt."}
