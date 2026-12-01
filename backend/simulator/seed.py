import json
from pathlib import Path

from simulator.db import get_crm_conn, init_crm_db
from simulator.seed_extended import (
    EXTENDED_SEED_USERS,
    SEED_COMPLAINTS,
    SEED_DIAGNOSTICS,
    SEED_FEEDBACK,
    SEED_INVOICES,
    SEED_ORDERS,
    SEED_PRODUCTS,
    SEED_RETURNS_WARRANTY,
    SEED_SECURITY_INCIDENTS,
    SEED_SUBSCRIPTIONS,
    SEED_TRANSACTIONS,
)


SEED_USERS = [
    {
        "id": "usr_001",
        "email": "alex.login@example.com",
        "name": "Alex Mercer",
        "status": "locked_bruteforce",
        "lock_reason": "5 consecutive failed password attempts",
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0101",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_002",
        "email": "beth.forgot@example.com",
        "name": "Beth Harmon",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0102",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_003",
        "email": "carlos.otp@example.com",
        "name": "Carlos Mendez",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0103",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_004",
        "email": "dana.suspended@example.com",
        "name": "Dana Scully",
        "status": "suspended_fraud",
        "lock_reason": "Anomalous API scraping & risk score threshold exceeded",
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0104",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_005",
        "email": "evan.email@example.com",
        "name": "Evan Wright",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0105",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_005b",
        "email": "taken@example.com",
        "name": "Existing Account",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0199",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_006",
        "email": "fiona.2fa@example.com",
        "name": "Fiona Gallagher",
        "status": "active",
        "lock_reason": None,
        "role": "admin",
        "permissions_json": json.dumps(["crm:read", "crm:write", "crm:admin"]),
        "mfa_enabled": 1,
        "mfa_status": "clock_drift",
        "phone": "+1-555-0106",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_007",
        "email": "george.hacked@example.com",
        "name": "George Orwell",
        "status": "active",
        "lock_reason": None,
        "role": "admin",
        "permissions_json": json.dumps(["crm:read", "crm:write", "crm:admin"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0107",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_008",
        "email": "hannah.delete@example.com",
        "name": "Hannah Abbott",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0108",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_008b",
        "email": "ivan.hold@example.com",
        "name": "Ivan Drago",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0188",
        "deletion_hold": 1,
        "deletion_hold_reason": "Open billing chargeback dispute #CB-9042",
    },
    {
        "id": "usr_009",
        "email": "ian.perms@example.com",
        "name": "Ian Malcolm",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0109",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
]

SEED_LOGIN_ATTEMPTS = [
    ("usr_001", "192.168.1.40", "San Francisco, US", "Chrome / macOS", 0, "invalid_password"),
    ("usr_001", "192.168.1.40", "San Francisco, US", "Chrome / macOS", 0, "invalid_password"),
    ("usr_001", "192.168.1.40", "San Francisco, US", "Chrome / macOS", 0, "account_locked_bruteforce"),
    ("usr_004", "45.33.32.156", "Frankfurt, DE", "Python-urllib/3.11", 1, None),
    ("usr_004", "45.33.32.156", "Frankfurt, DE", "Python-urllib/3.11", 0, "suspended_fraud"),
    ("usr_006", "73.15.22.10", "Chicago, US", "Safari / iOS", 0, "totp_invalid_clock_drift"),
    ("usr_006", "73.15.22.10", "Chicago, US", "Safari / iOS", 0, "totp_invalid_clock_drift"),
    ("usr_007", "24.5.100.12", "New York, US", "Chrome / macOS", 1, None),
    ("usr_007", "185.220.101.4", "Tor Exit / Unknown", "Firefox / Linux", 1, None),
]

SEED_OTP_LOGS = [
    ("usr_003", "sms", "+1-555-0103", "carrier_blocked", "Carrier filtered short-code SMS (Error 30007)"),
    ("usr_003", "sms", "+1-555-0103", "carrier_blocked", "Carrier filtered short-code SMS (Error 30007)"),
    ("usr_006", "totp", "Authenticator App", "failed", "Code outside 30s drift window"),
]

SEED_SESSIONS = [
    ("sess_007_legit", "usr_007", "24.5.100.12", "New York, US", "Chrome / macOS", 1),
    ("sess_007_suspicious", "usr_007", "185.220.101.4", "Tor Exit / Unknown", "Firefox / Linux", 1),
    ("sess_009_active", "usr_009", "10.0.0.55", "Austin, US", "Edge / Windows", 1),
]


def seed_crm_db(db_path: Path | None = None, reset: bool = True) -> dict:
    """Seed the CRM simulator with deterministic personas for all 10 support categories."""
    target = init_crm_db(db_path)
    all_users = SEED_USERS + EXTENDED_SEED_USERS
    with get_crm_conn(target) as conn:
        if reset:
            for tbl in (
                "feedback_requests",
                "security_incidents",
                "complaints",
                "returns_warranty",
                "products",
                "system_diagnostics",
                "subscriptions",
                "orders",
                "invoices",
                "transactions",
                "sessions",
                "otp_logs",
                "login_attempts",
                "users",
            ):
                conn.execute(f"DELETE FROM {tbl}")

        for u in all_users:
            conn.execute(
                """
                INSERT OR REPLACE INTO users (
                    id, email, name, status, lock_reason, role,
                    permissions_json, mfa_enabled, mfa_status, phone,
                    deletion_hold, deletion_hold_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    u["id"],
                    u["email"],
                    u["name"],
                    u["status"],
                    u["lock_reason"],
                    u["role"],
                    u["permissions_json"],
                    u["mfa_enabled"],
                    u["mfa_status"],
                    u["phone"],
                    u["deletion_hold"],
                    u["deletion_hold_reason"],
                ),
            )

        for la in SEED_LOGIN_ATTEMPTS:
            conn.execute(
                """
                INSERT INTO login_attempts (user_id, ip_address, location, device, success, failure_reason)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                la,
            )

        for otp in SEED_OTP_LOGS:
            conn.execute(
                """
                INSERT INTO otp_logs (user_id, channel, destination, status, detail)
                VALUES (?, ?, ?, ?, ?)
                """,
                otp,
            )

        for sess in SEED_SESSIONS:
            conn.execute(
                """
                INSERT OR REPLACE INTO sessions (id, user_id, ip_address, location, device, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                sess,
            )

        for txn in SEED_TRANSACTIONS:
            conn.execute(
                """
                INSERT OR REPLACE INTO transactions (
                    id, user_id, amount, tax_amount, discount_amount, coupon_code,
                    currency, status, payment_method, invoice_id, is_duplicate, dispute_status, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                txn,
            )

        for inv in SEED_INVOICES:
            conn.execute(
                "INSERT OR REPLACE INTO invoices (id, user_id, transaction_id, amount, tax_amount, status) VALUES (?, ?, ?, ?, ?, ?)",
                inv,
            )

        for ord_row in SEED_ORDERS:
            conn.execute(
                """
                INSERT OR REPLACE INTO orders (
                    id, user_id, product_id, product_name, quantity, total_amount, status,
                    shipping_address, tracking_number, carrier, delivery_status,
                    estimated_delivery, items_missing, is_damaged, wrong_item
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ord_row,
            )

        for sub in SEED_SUBSCRIPTIONS:
            conn.execute(
                """
                INSERT OR REPLACE INTO subscriptions (
                    id, user_id, plan_name, status, auto_renew, price, usage_limit,
                    current_usage, trial_ends_at, renews_at, license_key, license_status, features_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                sub,
            )

        for diag in SEED_DIAGNOSTICS:
            conn.execute(
                """
                INSERT OR REPLACE INTO system_diagnostics (
                    id, user_id, component, error_code, status, browser, api_endpoint,
                    sync_status, upload_status, notification_status, detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                diag,
            )

        for prod in SEED_PRODUCTS:
            conn.execute(
                """
                INSERT OR REPLACE INTO products (
                    id, name, category, price, bulk_discount_tier, stock_count,
                    availability_status, specs_json, compatibility_json, doc_url, demo_available
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prod,
            )

        for rw in SEED_RETURNS_WARRANTY:
            conn.execute(
                """
                INSERT OR REPLACE INTO returns_warranty (
                    id, user_id, order_id, product_id, record_type, status, eligibility,
                    pickup_scheduled, pickup_date, refund_amount, expected_refund_amount,
                    extended_warranty_eligible, repair_stage, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rw,
            )

        for cmp_row in SEED_COMPLAINTS:
            conn.execute(
                """
                INSERT OR REPLACE INTO complaints (
                    id, user_id, subject, category, severity, status, wait_time_minutes,
                    repeat_count, escalated_to_manager, compensation_status, compensation_amount, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                cmp_row,
            )

        for sec in SEED_SECURITY_INCIDENTS:
            conn.execute(
                """
                INSERT OR REPLACE INTO security_incidents (
                    id, user_id, incident_type, severity, status, ip_address,
                    detail, data_export_status, data_deletion_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                sec,
            )

        for fb in SEED_FEEDBACK:
            conn.execute(
                """
                INSERT OR REPLACE INTO feedback_requests (
                    id, user_id, feedback_type, title, description, status, votes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                fb,
            )

    return {"users_seeded": len(all_users), "db_path": str(target)}
