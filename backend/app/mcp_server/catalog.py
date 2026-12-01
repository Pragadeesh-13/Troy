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
    # Category 2: Billing & Payments
    "get_billing_transactions": ToolMetadata(
        name="get_billing_transactions",
        description="Retrieve billing transactions, duplicate charges, failed deductions, taxes, coupons, and disputes.",
        category="billing_payments",
        tags=("billing", "payment", "duplicate", "refund", "tax", "coupon", "discount", "unrecognized", "rejected", "dispute"),
        risk_tier="low",
    ),
    "get_invoice_details": ToolMetadata(
        name="get_invoice_details",
        description="Look up an invoice by invoice_id or transaction_id.",
        category="billing_payments",
        tags=("invoice", "receipt", "billing", "tax", "amount"),
        risk_tier="low",
    ),
    "generate_invoice": ToolMetadata(
        name="generate_invoice",
        description="Generate a missing invoice for a completed transaction.",
        category="billing_payments",
        tags=("invoice", "generate", "missing", "billing", "receipt"),
        risk_tier="low",
    ),
    "issue_refund": ToolMetadata(
        name="issue_refund",
        description="Issue a full or partial refund for duplicate payment, failed deduction, or billing error.",
        category="billing_payments",
        tags=("refund", "duplicate", "payment", "deducted", "failed", "billing", "unrecognized"),
        risk_tier="high",
        risk_reason="Issuing a financial refund moves funds and requires human approval.",
    ),
    "apply_billing_adjustment": ToolMetadata(
        name="apply_billing_adjustment",
        description="Apply a missing coupon/discount or fix incorrect tax calculation on a transaction.",
        category="billing_payments",
        tags=("discount", "coupon", "tax", "billing", "amount", "adjustment", "credit"),
        risk_tier="high",
        risk_reason="Modifying billed amounts, taxes, or discounts alters financial records and requires human approval.",
    ),
    "open_payment_dispute": ToolMetadata(
        name="open_payment_dispute",
        description="Open or escalate a payment dispute for an unrecognized or contested transaction.",
        category="billing_payments",
        tags=("dispute", "unrecognized", "chargeback", "fraud", "payment", "outstanding"),
        risk_tier="high",
        risk_reason="Opening a formal payment dispute triggers chargeback/compliance workflows and requires human approval.",
    ),
    # Category 3: Orders & Delivery
    "get_user_orders": ToolMetadata(
        name="get_user_orders",
        description="Retrieve all orders, shipping addresses, damaged/wrong/missing item flags, and delivery statuses.",
        category="orders_delivery",
        tags=("order", "delivery", "damaged", "wrong", "missing", "received", "shipping"),
        risk_tier="low",
    ),
    "track_shipment": ToolMetadata(
        name="track_shipment",
        description="Inspect carrier tracking, delivery status, and estimated delivery for an order.",
        category="orders_delivery",
        tags=("tracking", "shipment", "delayed", "carrier", "delivery", "ups", "fedex"),
        risk_tier="low",
    ),
    "cancel_order": ToolMetadata(
        name="cancel_order",
        description="Cancel an order that has not yet been delivered.",
        category="orders_delivery",
        tags=("cancel", "cancellation", "order", "stop", "shipment"),
        risk_tier="high",
        risk_reason="Cancelling a customer order halts fulfillment and requires human approval.",
    ),
    "update_delivery_address": ToolMetadata(
        name="update_delivery_address",
        description="Update the shipping/delivery address for an in-flight or processing order.",
        category="orders_delivery",
        tags=("address", "delivery", "shipping", "change", "reroute", "order"),
        risk_tier="high",
        risk_reason="Rerouting a shipment's delivery address carries fulfillment/fraud risk and requires human approval.",
    ),
    "create_replacement_order": ToolMetadata(
        name="create_replacement_order",
        description="Create a replacement shipment for damaged, wrong, missing, or lost-in-delivery orders.",
        category="orders_delivery",
        tags=("replacement", "damaged", "wrong", "missing", "lost", "delivered", "order"),
        risk_tier="high",
        risk_reason="Dispatching a zero-cost replacement order incurs inventory cost and requires human approval.",
    ),
    # Category 4: Subscription Management
    "get_subscription_details": ToolMetadata(
        name="get_subscription_details",
        description="Inspect a user's subscriptions, plan tier, auto-renew, usage limits, trial, and license status.",
        category="subscription_management",
        tags=("subscription", "plan", "renewal", "trial", "usage", "limits", "license", "features"),
        risk_tier="low",
    ),
    "cancel_subscription": ToolMetadata(
        name="cancel_subscription",
        description="Cancel an active subscription and disable automatic renewal.",
        category="subscription_management",
        tags=("cancel", "subscription", "renewal", "auto-renew", "stop"),
        risk_tier="high",
        risk_reason="Cancelling a recurring subscription terminates service and requires human approval.",
    ),
    "change_subscription_plan": ToolMetadata(
        name="change_subscription_plan",
        description="Upgrade, downgrade, or correct a subscription plan and its usage limits.",
        category="subscription_management",
        tags=("upgrade", "downgrade", "plan", "subscription", "usage", "limits"),
        risk_tier="high",
        risk_reason="Changing subscription plans alters recurring billing and entitlements; requires human approval.",
    ),
    "repair_subscription_access": ToolMetadata(
        name="repair_subscription_access",
        description="Reactivate paid subscription, activate license key, restore premature trial, or disable auto-renew.",
        category="subscription_management",
        tags=("reactivate", "license", "activation", "trial", "features", "expired", "auto-renew"),
        risk_tier="high",
        risk_reason="Overriding subscription or license activation state affects billing/entitlements and requires human approval.",
    ),
    # Category 5: Technical Support
    "get_system_diagnostics": ToolMetadata(
        name="get_system_diagnostics",
        description="Retrieve technical diagnostics (crashes, website, API errors, sync/upload/notification status, browser).",
        category="technical_support",
        tags=("crash", "website", "slow", "api", "integration", "sync", "upload", "corrupted", "notifications", "browser", "diagnostics"),
        risk_tier="low",
    ),
    "trigger_data_resync": ToolMetadata(
        name="trigger_data_resync",
        description="Trigger a data resync and reset stalled upload/notification pipelines for a user.",
        category="technical_support",
        tags=("sync", "resync", "upload", "notifications", "integration", "pipeline"),
        risk_tier="low",
    ),
    "create_engineering_ticket": ToolMetadata(
        name="create_engineering_ticket",
        description="Escalate a technical bug (crash, API 5xx, browser issue, corrupted data, third-party failure) to engineering.",
        category="technical_support",
        tags=("bug", "crash", "api", "slow", "website", "browser", "corrupted", "third-party", "escalate", "ticket"),
        risk_tier="low",
    ),
    # Category 6: Product Enquiries
    "search_products": ToolMetadata(
        name="search_products",
        description="Search the product catalog for availability, pricing, specs, compatibility, docs, and bulk discounts.",
        category="product_enquiries",
        tags=("product", "availability", "specifications", "compatibility", "pricing", "recommendations", "bulk", "documentation", "custom"),
        risk_tier="low",
    ),
    "compare_products": ToolMetadata(
        name="compare_products",
        description="Compare specifications, pricing, stock, and compatibility across multiple products.",
        category="product_enquiries",
        tags=("compare", "comparison", "product", "specs", "pricing", "compatibility"),
        risk_tier="low",
    ),
    "schedule_product_demo": ToolMetadata(
        name="schedule_product_demo",
        description="Schedule a product demonstration or submit a bulk/customization enquiry.",
        category="product_enquiries",
        tags=("demo", "demonstration", "bulk", "custom", "customization", "quote", "product"),
        risk_tier="low",
    ),
    # Category 7: Returns, Warranty & Repairs
    "get_return_warranty_records": ToolMetadata(
        name="get_return_warranty_records",
        description="Retrieve return eligibility, warranty claims, repair stages, pickup status, and refund disputes.",
        category="returns_warranty",
        tags=("return", "eligibility", "warranty", "repair", "pickup", "refund", "defective", "extended"),
        risk_tier="low",
    ),
    "initiate_return_or_warranty": ToolMetadata(
        name="initiate_return_or_warranty",
        description="Create a return, replacement, warranty claim, or repair request and optionally schedule pickup.",
        category="returns_warranty",
        tags=("return", "warranty", "replacement", "repair", "defective", "pickup", "claim"),
        risk_tier="high",
        risk_reason="Approving a return, warranty claim, or repair authorization incurs fulfillment cost and requires human approval.",
    ),
    "schedule_return_pickup": ToolMetadata(
        name="schedule_return_pickup",
        description="Schedule a carrier pickup for an existing return or repair record.",
        category="returns_warranty",
        tags=("pickup", "schedule", "return", "carrier", "repair"),
        risk_tier="low",
    ),
    "adjust_return_refund": ToolMetadata(
        name="adjust_return_refund",
        description="Resolve a return refund amount dispute by updating the approved refund amount.",
        category="returns_warranty",
        tags=("refund", "dispute", "return", "amount", "adjust"),
        risk_tier="high",
        risk_reason="Adjusting a disputed return refund amount alters financial payout and requires human approval.",
    ),
    # Category 8: Customer Complaints
    "get_customer_complaints": ToolMetadata(
        name="get_customer_complaints",
        description="Retrieve open and historical customer complaints, wait times, and escalation status.",
        category="customer_complaints",
        tags=("complaint", "service", "unresolved", "misleading", "wait", "manager", "compensation"),
        risk_tier="low",
    ),
    "log_customer_complaint": ToolMetadata(
        name="log_customer_complaint",
        description="Log a new customer complaint (poor service, misleading info, wait time, unfulfilled commitment).",
        category="customer_complaints",
        tags=("complaint", "log", "service", "misleading", "commitment", "wait", "incorrect"),
        risk_tier="low",
    ),
    "escalate_to_manager": ToolMetadata(
        name="escalate_to_manager",
        description="Escalate a customer complaint to a support manager.",
        category="customer_complaints",
        tags=("escalate", "manager", "supervisor", "complaint", "repeated", "unresolved"),
        risk_tier="high",
        risk_reason="Escalating a complaint to a manager assigns leadership SLA and requires human approval.",
    ),
    "issue_goodwill_compensation": ToolMetadata(
        name="issue_goodwill_compensation",
        description="Issue goodwill credit or compensation for a verified customer complaint.",
        category="customer_complaints",
        tags=("compensation", "credit", "goodwill", "complaint", "refund"),
        risk_tier="high",
        risk_reason="Issuing goodwill monetary compensation requires human approval.",
    ),
    # Category 9: Security & Privacy
    "get_security_incidents": ToolMetadata(
        name="get_security_incidents",
        description="Retrieve security incidents, suspicious logins, phishing reports, and privacy request status.",
        category="security_privacy",
        tags=("security", "suspicious", "compromised", "exposed", "phishing", "vulnerability", "privacy", "export", "deletion"),
        risk_tier="low",
    ),
    "report_security_incident": ToolMetadata(
        name="report_security_incident",
        description="Log a phishing report, exposed PII report, unauthorized modification, or security vulnerability.",
        category="security_privacy",
        tags=("phishing", "vulnerability", "exposed", "unauthorized", "security", "incident", "report"),
        risk_tier="low",
    ),
    "process_privacy_request": ToolMetadata(
        name="process_privacy_request",
        description="Process a GDPR/CCPA personal data export or personal data deletion request.",
        category="security_privacy",
        tags=("gdpr", "privacy", "export", "deletion", "personal", "data"),
        risk_tier="high",
        risk_reason="Processing personal data export or deletion requests is compliance-critical and requires human approval.",
    ),
    # Category 10: Feature Requests & Feedback
    "get_feedback_requests": ToolMetadata(
        name="get_feedback_requests",
        description="Retrieve submitted feature requests, integration asks, UX/accessibility feedback, and product feedback.",
        category="feature_feedback",
        tags=("feature", "feedback", "improvement", "integration", "ux", "ui", "accessibility", "performance", "dissatisfaction"),
        risk_tier="low",
    ),
    "submit_feedback_request": ToolMetadata(
        name="submit_feedback_request",
        description="Submit a new feature request, improvement, integration ask, UI/UX, accessibility, or performance feedback.",
        category="feature_feedback",
        tags=("feature", "request", "feedback", "improvement", "integration", "ux", "ui", "accessibility", "performance", "dissatisfaction"),
        risk_tier="low",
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
