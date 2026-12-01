import json
from pathlib import Path
from typing import Any

from app.mcp_server._helpers import fetch_user_rows
from simulator.db import get_crm_conn


def get_subscription_details(user_id_or_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Inspect a user's subscriptions, plan tier, auto-renew, usage limits, and license status."""
    res = fetch_user_rows("subscriptions", user_id_or_email, db_path=db_path)
    if not res["found"]:
        return res
    subs = [
        {**r, "auto_renew": bool(r["auto_renew"]), "features": json.loads(r.pop("features_json", "[]"))}
        for r in res["records"]
    ]
    return {"found": True, "user_id": res["user_id"], "subscriptions": subs}


def cancel_subscription(subscription_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Cancel an active subscription and disable automatic renewal."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (subscription_id.strip(),)).fetchone()
        if not row:
            return {"cancelled": False, "error": f"Subscription '{subscription_id}' not found."}
        conn.execute(
            "UPDATE subscriptions SET status = 'cancelled', auto_renew = 0 WHERE id = ?",
            (row["id"],),
        )
    return {"cancelled": True, "subscription_id": subscription_id, "auto_renew": False, "reason": reason}


def change_subscription_plan(
    subscription_id: str,
    new_plan: str,
    new_price: float,
    new_usage_limit: int = 10000,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Upgrade, downgrade, or correct a subscription plan and its usage limits."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (subscription_id.strip(),)).fetchone()
        if not row:
            return {"updated": False, "error": f"Subscription '{subscription_id}' not found."}
        conn.execute(
            "UPDATE subscriptions SET plan_name = ?, price = ?, usage_limit = ?, status = 'active' WHERE id = ?",
            (new_plan.strip(), new_price, new_usage_limit, row["id"]),
        )
    return {
        "updated": True,
        "subscription_id": subscription_id,
        "plan_name": new_plan.strip(),
        "price": new_price,
        "usage_limit": new_usage_limit,
    }


def repair_subscription_access(
    subscription_id: str,
    action: str,
    reason: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Reactivate paid subscription, activate license key, restore premature trial, or disable auto-renew."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (subscription_id.strip(),)).fetchone()
        if not row:
            return {"repaired": False, "error": f"Subscription '{subscription_id}' not found."}
        if action == "disable_auto_renew":
            conn.execute("UPDATE subscriptions SET auto_renew = 0 WHERE id = ?", (row["id"],))
        else:
            conn.execute(
                "UPDATE subscriptions SET status = 'active', license_status = 'active' WHERE id = ?",
                (row["id"],),
            )
    return {"repaired": True, "subscription_id": subscription_id, "action": action, "reason": reason}
