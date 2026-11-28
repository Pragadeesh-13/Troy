from dataclasses import dataclass
from typing import Literal


RiskTier = Literal["low", "high"]


@dataclass(frozen=True)
class ToolMetadata:
    name: str
    description: str
    category: str
    tags: tuple[str, ...]
    risk_tier: RiskTier
    risk_reason: str = ""


TOOL_CATALOG: dict[str, ToolMetadata] = {
    "get_user_account": ToolMetadata(
        name="get_user_account",
        description="Look up a CRM user account by email or user_id, returning status, lock_reason, role, MFA state, and deletion hold.",
        category="account_auth",
        tags=("user", "account", "login", "status", "locked", "suspended", "profile", "email"),
        risk_tier="low",
    ),
    "get_login_attempts": ToolMetadata(
        name="get_login_attempts",
        description="Retrieve recent login attempts for a user, including IP address, location, device, success flag, and failure reasons.",
        category="account_auth",
        tags=("login", "failed", "attempts", "bruteforce", "ip", "unauthorized", "access", "locked"),
        risk_tier="low",
    ),
    "get_otp_logs": ToolMetadata(
        name="get_otp_logs",
        description="Check OTP delivery logs for a user across SMS/email/TOTP channels, including carrier blocks or rate limits.",
        category="account_auth",
        tags=("otp", "sms", "code", "verification", "delivery", "carrier", "blocked"),
        risk_tier="low",
    ),
    "check_email_availability": ToolMetadata(
        name="check_email_availability",
        description="Check whether a target email address is available or already claimed by another CRM account.",
        category="account_auth",
        tags=("email", "change", "update", "availability", "conflict"),
        risk_tier="low",
    ),
    "get_2fa_status": ToolMetadata(
        name="get_2fa_status",
        description="Inspect a user's two-factor authentication (2FA/MFA) configuration and health status (e.g. clock_drift, locked).",
        category="account_auth",
        tags=("2fa", "mfa", "totp", "authenticator", "clock_drift", "failure"),
        risk_tier="low",
    ),
    "get_active_sessions": ToolMetadata(
        name="get_active_sessions",
        description="List all active login sessions for a user, including IP addresses, locations, and devices.",
        category="account_auth",
        tags=("sessions", "unauthorized", "hacked", "compromised", "ip", "device", "security"),
        risk_tier="low",
    ),
    "check_deletion_eligibility": ToolMetadata(
        name="check_deletion_eligibility",
        description="Check if a user account is eligible for deletion or blocked by billing/compliance holds.",
        category="account_auth",
        tags=("delete", "deletion", "gdpr", "eligibility", "hold", "close"),
        risk_tier="low",
    ),
    "get_user_permissions": ToolMetadata(
        name="get_user_permissions",
        description="Inspect a user's current CRM role and granted permission scopes.",
        category="account_auth",
        tags=("permissions", "role", "rbac", "access", "viewer", "editor", "admin"),
        risk_tier="low",
    ),
    "send_password_reset": ToolMetadata(
        name="send_password_reset",
        description="Send a password reset link to the user's verified email address.",
        category="account_auth",
        tags=("password", "forgot", "reset", "login", "recovery"),
        risk_tier="low",
    ),
    "resend_otp": ToolMetadata(
        name="resend_otp",
        description="Resend a one-time passcode (OTP) to the user via sms or email channel.",
        category="account_auth",
        tags=("otp", "resend", "sms", "email", "verification", "code"),
        risk_tier="low",
    ),
    "unlock_account": ToolMetadata(
        name="unlock_account",
        description="Unlock a brute-force locked or fraud-suspended user account and restore active status.",
        category="account_auth",
        tags=("unlock", "locked", "suspended", "bruteforce", "fraud", "restore"),
        risk_tier="high",
        risk_reason="Restoring a locked or fraud-suspended account bypasses security controls and requires human approval.",
    ),
    "update_user_email": ToolMetadata(
        name="update_user_email",
        description="Change a user's primary login email address to a verified available email.",
        category="account_auth",
        tags=("email", "change", "update", "account"),
        risk_tier="high",
        risk_reason="Changing a primary login email is an identity-critical mutation that requires human approval.",
    ),
    "reset_2fa": ToolMetadata(
        name="reset_2fa",
        description="Reset a user's two-factor authentication (2FA/MFA) enrollment and issue recovery access.",
        category="account_auth",
        tags=("2fa", "mfa", "reset", "totp", "authenticator", "recovery"),
        risk_tier="high",
        risk_reason="Resetting 2FA weakens account authentication protection and requires human approval.",
    ),
    "lock_and_revoke_sessions": ToolMetadata(
        name="lock_and_revoke_sessions",
        description="Immediately revoke all active sessions and lock the account due to suspected unauthorized access.",
        category="account_auth",
        tags=("unauthorized", "hacked", "revoke", "sessions", "lock", "security", "lockdown"),
        risk_tier="high",
        risk_reason="Locking an account and revoking all active sessions disrupts user access and requires human approval.",
    ),
    "request_account_deletion": ToolMetadata(
        name="request_account_deletion",
        description="Mark an eligible account as pending_deletion and initiate the account deletion workflow.",
        category="account_auth",
        tags=("delete", "deletion", "close", "gdpr", "remove"),
        risk_tier="high",
        risk_reason="Account deletion is destructive and irreversible after retention; requires human approval.",
    ),
    "update_user_permissions": ToolMetadata(
        name="update_user_permissions",
        description="Update a user's CRM role (viewer, editor, admin) and explicit permission list.",
        category="account_auth",
        tags=("permissions", "role", "rbac", "grant", "elevate", "admin", "editor"),
        risk_tier="high",
        risk_reason="Modifying RBAC roles or permissions alters data access privileges and requires human approval.",
    ),
}


def search_catalog(query: str, category: str | None = None, limit: int = 6) -> list[ToolMetadata]:
    """Score and return matching tools from the catalog for dynamic tool selection."""
    tokens = {t.strip().lower() for t in query.replace(",", " ").split() if t.strip()}
    scored: list[tuple[int, ToolMetadata]] = []

    for meta in TOOL_CATALOG.values():
        if category and meta.category != category:
            continue
        if not tokens:
            scored.append((1, meta))
            continue

        score = 0
        name_lower = meta.name.lower()
        desc_lower = meta.description.lower()
        tags_lower = {t.lower() for t in meta.tags}

        for tok in tokens:
            if tok in tags_lower:
                score += 4
            if tok in name_lower:
                score += 3
            if tok in desc_lower:
                score += 1

        if score > 0:
            scored.append((score, meta))

    scored.sort(key=lambda item: (-item[0], item[1].name))
    return [meta for _, meta in scored[:limit]]
