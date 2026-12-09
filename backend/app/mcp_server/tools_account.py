import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from simulator.db import get_crm_conn
from app.config import settings


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_user_account(email_or_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Look up a CRM user by email or user_id."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(email) = lower(?) OR id = ?",
            (email_or_id.strip(), email_or_id.strip()),
        ).fetchone()
    if not row:
        return {"found": False, "error": f"No user found matching '{email_or_id}'."}
    data = dict(row)
    data["permissions"] = json.loads(data.pop("permissions_json", "[]"))
    data["mfa_enabled"] = bool(data["mfa_enabled"])
    data["deletion_hold"] = bool(data["deletion_hold"])
    return {"found": True, "user": data}


def get_login_attempts(user_id: str, limit: int = 10, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve recent login attempts for a user."""
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM login_attempts WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return {
        "user_id": user_id,
        "attempts": [
            {**dict(r), "success": bool(r["success"])}
            for r in rows
        ],
    }


def get_otp_logs(user_id: str, limit: int = 10, db_path: Path | None = None) -> dict[str, Any]:
    """Retrieve recent OTP delivery logs for a user."""
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM otp_logs WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return {"user_id": user_id, "otp_logs": [dict(r) for r in rows]}


def check_email_availability(new_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Check if an email address is available for use."""
    clean = new_email.strip().lower()
    with get_crm_conn(db_path) as conn:
        # Availability is global even when CRM reads use a customer-scoped view.
        # Only disclose availability; never another customer's identifier.
        table = "public.users" if settings.database_url and db_path is None else "users"
        row = conn.execute(
            f"SELECT id FROM {table} WHERE lower(email) = ?",
            (clean,),
        ).fetchone()
    return {
        "email": clean,
        "available": row is None,
        "conflict_user_id": None,
    }


def get_2fa_status(user_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Inspect a user's 2FA/MFA status."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, mfa_enabled, mfa_status, phone FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return {"found": False, "error": f"User '{user_id}' not found."}
    return {
        "found": True,
        "user_id": row["id"],
        "email": row["email"],
        "mfa_enabled": bool(row["mfa_enabled"]),
        "mfa_status": row["mfa_status"],
        "phone": row["phone"],
    }


def get_active_sessions(user_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """List active sessions for a user."""
    with get_crm_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE user_id = ? AND is_active = 1 ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return {"user_id": user_id, "active_sessions": [dict(r) for r in rows]}


def check_deletion_eligibility(user_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Check if a user account is eligible for deletion."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, status, deletion_hold, deletion_hold_reason FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        pending_refund = conn.execute("SELECT id FROM transactions WHERE user_id = ? AND status = 'pending_refund'", (user_id,)).fetchone()
    if not row:
        return {"found": False, "error": f"User '{user_id}' not found."}
    eligible = not bool(row["deletion_hold"]) and not pending_refund and row["status"] != "pending_deletion"
    return {
        "found": True,
        "user_id": row["id"],
        "eligible": eligible,
        "deletion_hold": bool(row["deletion_hold"]),
        "hold_reason": row["deletion_hold_reason"] or ("A refund is still awaiting settlement." if pending_refund else None),
        "pending_refund": bool(pending_refund),
        "current_status": row["status"],
    }


def get_user_permissions(user_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Inspect a user's role and permissions."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, role, permissions_json FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return {"found": False, "error": f"User '{user_id}' not found."}
    return {
        "found": True,
        "user_id": row["id"],
        "email": row["email"],
        "role": row["role"],
        "permissions": json.loads(row["permissions_json"]),
    }


def send_password_reset(email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Trigger a password reset email for an active user."""
    clean = email.strip().lower()
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, status FROM users WHERE lower(email) = ?",
            (clean,),
        ).fetchone()
        if not row:
            return {"sent": False, "error": f"No user found with email '{clean}'."}
        if row["status"] == "suspended_fraud":
            return {
                "sent": False,
                "error": "Account is suspended for fraud; password reset blocked until account is unlocked.",
            }
        now = _now_iso()
        conn.execute(
            "UPDATE users SET password_reset_sent_at = ? WHERE id = ?",
            (now, row["id"]),
        )
    return {
        "sent": True,
        "user_id": row["id"],
        "email": row["email"],
        "sent_at": now,
        "message": f"Password reset link dispatched to {row['email']}.",
    }


def resend_otp(user_id: str, channel: str = "sms", db_path: Path | None = None) -> dict[str, Any]:
    """Resend OTP via sms or email, checking for carrier blocks on SMS."""
    channel_clean = channel.strip().lower()
    if channel_clean not in {"sms", "email"}:
        return {"sent": False, "error": "Channel must be 'sms' or 'email'."}

    with get_crm_conn(db_path) as conn:
        user = conn.execute(
            "SELECT id, email, phone FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not user:
            return {"sent": False, "error": f"User '{user_id}' not found."}

        if channel_clean == "sms":
            blocked = conn.execute(
                "SELECT id FROM otp_logs WHERE user_id = ? AND channel = 'sms' AND status = 'carrier_blocked'",
                (user_id,),
            ).fetchone()
            if blocked:
                return {
                    "sent": False,
                    "status": "carrier_blocked",
                    "error": "SMS delivery is blocked by carrier (Error 30007). Recommend resending via 'email' channel.",
                    "fallback_channel": "email",
                }
            dest = user["phone"] or "unknown"
        else:
            dest = user["email"]

        conn.execute(
            "INSERT INTO otp_logs (user_id, channel, destination, status, detail) VALUES (?, ?, ?, ?, ?)",
            (user_id, channel_clean, dest, "delivered", "OTP resent by Troy support agent"),
        )

    return {
        "sent": True,
        "user_id": user_id,
        "channel": channel_clean,
        "destination": dest,
        "status": "delivered",
    }


def unlock_account(user_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Unlock a locked or suspended user account."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id, status FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return {"unlocked": False, "error": f"User '{user_id}' not found."}
        prev_status = row["status"]
        conn.execute(
            "UPDATE users SET status = 'active', lock_reason = NULL WHERE id = ?",
            (user_id,),
        )
    return {
        "unlocked": True,
        "user_id": user_id,
        "previous_status": prev_status,
        "new_status": "active",
        "reason": reason,
    }


def update_user_email(user_id: str, new_email: str, db_path: Path | None = None) -> dict[str, Any]:
    """Update a user's primary email address after verifying availability."""
    clean = new_email.strip().lower()
    with get_crm_conn(db_path) as conn:
        user = conn.execute("SELECT id, email FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            return {"updated": False, "error": f"User '{user_id}' not found."}
        conflict = conn.execute(
            "SELECT id FROM users WHERE lower(email) = ? AND id != ?",
            (clean, user_id),
        ).fetchone()
        if conflict:
            return {"updated": False, "error": f"Email '{clean}' is already in use by another account."}
        old_email = user["email"]
        conn.execute("UPDATE users SET email = ? WHERE id = ?", (clean, user_id))
    return {
        "updated": True,
        "user_id": user_id,
        "old_email": old_email,
        "new_email": clean,
    }


def reset_2fa(user_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Reset a user's 2FA/MFA enrollment so they can re-enroll."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id, mfa_status FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return {"reset": False, "error": f"User '{user_id}' not found."}
        prev_mfa = row["mfa_status"]
        conn.execute(
            "UPDATE users SET mfa_enabled = 0, mfa_status = 'reset_pending_reenroll' WHERE id = ?",
            (user_id,),
        )
    return {
        "reset": True,
        "user_id": user_id,
        "previous_mfa_status": prev_mfa,
        "new_mfa_status": "reset_pending_reenroll",
        "recovery_code": "RCV-8842-TROY",
        "reason": reason,
    }


def lock_and_revoke_sessions(user_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Revoke all active sessions and lock the account due to unauthorized access."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return {"locked": False, "error": f"User '{user_id}' not found."}
        cur = conn.execute(
            "UPDATE sessions SET is_active = 0 WHERE user_id = ? AND is_active = 1",
            (user_id,),
        )
        revoked_count = cur.rowcount
        conn.execute(
            "UPDATE users SET status = 'locked_security', lock_reason = ? WHERE id = ?",
            (reason, user_id),
        )
    return {
        "locked": True,
        "user_id": user_id,
        "revoked_sessions": revoked_count,
        "new_status": "locked_security",
        "reason": reason,
    }


def request_account_deletion(user_id: str, reason: str, db_path: Path | None = None) -> dict[str, Any]:
    """Mark an eligible account as pending_deletion."""
    with get_crm_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, deletion_hold, deletion_hold_reason FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return {"scheduled": False, "error": f"User '{user_id}' not found."}
        if row["deletion_hold"]:
            return {
                "scheduled": False,
                "error": f"Account has an active deletion hold: {row['deletion_hold_reason']}",
            }
        pending = conn.execute("SELECT id FROM transactions WHERE user_id = ? AND status = 'pending_refund'", (user_id,)).fetchone()
        if pending:
            return {"scheduled": False, "error": "A refund is still awaiting settlement. Resolve the pending refund before scheduling account deletion."}
        conn.execute(
            "UPDATE users SET status = 'pending_deletion', lock_reason = ? WHERE id = ?",
            (f"Deletion requested: {reason}", user_id),
        )
    return {
        "scheduled": True,
        "user_id": user_id,
        "new_status": "pending_deletion",
        "retention_days": 30,
        "reason": reason,
    }


def update_user_permissions(
    user_id: str,
    role: str,
    permissions: list[str],
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Update a user's CRM role and permission list."""
    valid_roles = {"viewer", "editor", "admin"}
    if role not in valid_roles:
        return {"updated": False, "error": f"Invalid role '{role}'. Must be one of {sorted(valid_roles)}."}
    with get_crm_conn(db_path) as conn:
        row = conn.execute("SELECT id, role, permissions_json FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return {"updated": False, "error": f"User '{user_id}' not found."}
        old_role = row["role"]
        old_perms = json.loads(row["permissions_json"])
        conn.execute(
            "UPDATE users SET role = ?, permissions_json = ? WHERE id = ?",
            (role, json.dumps(permissions), user_id),
        )
    return {
        "updated": True,
        "user_id": user_id,
        "old_role": old_role,
        "new_role": role,
        "old_permissions": old_perms,
        "new_permissions": permissions,
    }


TOOL_FUNCTIONS = {
    "get_user_account": get_user_account,
    "get_login_attempts": get_login_attempts,
    "get_otp_logs": get_otp_logs,
    "check_email_availability": check_email_availability,
    "get_2fa_status": get_2fa_status,
    "get_active_sessions": get_active_sessions,
    "check_deletion_eligibility": check_deletion_eligibility,
    "get_user_permissions": get_user_permissions,
    "send_password_reset": send_password_reset,
    "resend_otp": resend_otp,
    "unlock_account": unlock_account,
    "update_user_email": update_user_email,
    "reset_2fa": reset_2fa,
    "lock_and_revoke_sessions": lock_and_revoke_sessions,
    "request_account_deletion": request_account_deletion,
    "update_user_permissions": update_user_permissions,
}
