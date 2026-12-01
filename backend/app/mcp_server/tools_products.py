import json
import uuid
from pathlib import Path
from typing import Any

from simulator.db import get_crm_conn


def search_products(query: str = "", db_path: Path | None = None) -> dict[str, Any]:
    """Search the product catalog for availability, pricing, specs, compatibility, and bulk discounts."""
    q = f"%{query.strip().lower()}%"
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM products WHERE lower(name) LIKE ? OR lower(category) LIKE ? OR lower(specs_json) LIKE ?",
            (q, q, q),
        ).fetchall()
        if not rows and query.strip():
            rows = conn.execute("SELECT * FROM products").fetchall()
    products = [
        {
            **dict(r),
            "specs": json.loads(r["specs_json"]),
            "compatibility": json.loads(r["compatibility_json"]),
            "demo_available": bool(r["demo_available"]),
        }
        for r in rows
    ]
    for p in products:
        p.pop("specs_json", None)
        p.pop("compatibility_json", None)
    return {"count": len(products), "products": products}


def compare_products(product_ids: list[str], db_path: Path | None = None) -> dict[str, Any]:
    """Compare specifications, pricing, stock, and compatibility across multiple products."""
    clean_ids = [pid.strip() for pid in product_ids if pid.strip()]
    if not clean_ids:
        return {"compared": False, "error": "Provide at least one product_id."}
    placeholders = ",".join("?" for _ in clean_ids)
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(f"SELECT * FROM products WHERE id IN ({placeholders})", clean_ids).fetchall()
    items = [
        {
            "id": r["id"],
            "name": r["name"],
            "price": r["price"],
            "availability_status": r["availability_status"],
            "specs": json.loads(r["specs_json"]),
            "compatibility": json.loads(r["compatibility_json"]),
            "bulk_discount_tier": r["bulk_discount_tier"],
        }
        for r in rows
    ]
    return {"compared": True, "products": items}


def schedule_product_demo(
    user_email: str,
    product_id: str,
    preferred_date: str,
    notes: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Schedule a product demonstration or submit a bulk/customization enquiry."""
    with get_crm_conn(db_path) as conn:
        prod = conn.execute("SELECT id, name, demo_available FROM products WHERE id = ?", (product_id.strip(),)).fetchone()
    if not prod:
        return {"scheduled": False, "error": f"Product '{product_id}' not found."}
    return {
        "scheduled": True,
        "demo_id": f"demo_{uuid.uuid4().hex[:6]}",
        "product_id": prod["id"],
        "product_name": prod["name"],
        "user_email": user_email,
        "preferred_date": preferred_date,
        "notes": notes,
    }
