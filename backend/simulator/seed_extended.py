import json

EXTENDED_SEED_USERS = [
    {
        "id": "usr_010",
        "email": "claire.billing@example.com",
        "name": "Claire Underwood",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0110",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_011",
        "email": "marcus.orders@example.com",
        "name": "Marcus Vance",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0111",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_012",
        "email": "elena.sub@example.com",
        "name": "Elena Rostova",
        "status": "active",
        "lock_reason": None,
        "role": "admin",
        "permissions_json": json.dumps(["crm:read", "crm:write", "crm:admin"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0112",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_013",
        "email": "devon.tech@example.com",
        "name": "Devon Brooks",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0113",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_014",
        "email": "nina.product@example.com",
        "name": "Nina Patel",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0114",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_015",
        "email": "omar.returns@example.com",
        "name": "Omar Farooq",
        "status": "active",
        "lock_reason": None,
        "role": "viewer",
        "permissions_json": json.dumps(["crm:read"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0115",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_016",
        "email": "rachel.complaint@example.com",
        "name": "Rachel Zane",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0116",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_017",
        "email": "victor.security@example.com",
        "name": "Victor Stone",
        "status": "active",
        "lock_reason": None,
        "role": "admin",
        "permissions_json": json.dumps(["crm:read", "crm:write", "crm:admin"]),
        "mfa_enabled": 1,
        "mfa_status": "healthy",
        "phone": "+1-555-0117",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
    {
        "id": "usr_018",
        "email": "sophia.feedback@example.com",
        "name": "Sophia Chen",
        "status": "active",
        "lock_reason": None,
        "role": "editor",
        "permissions_json": json.dumps(["crm:read", "crm:write"]),
        "mfa_enabled": 0,
        "mfa_status": "disabled",
        "phone": "+1-555-0118",
        "deletion_hold": 0,
        "deletion_hold_reason": None,
    },
]

SEED_TRANSACTIONS = [
    ("txn_201", "usr_010", 99.00, 9.90, 0.0, None, "USD", "charged", "visa_4242", "inv_201", 0, None, "Pro Plan Monthly"),
    ("txn_202", "usr_010", 99.00, 9.90, 0.0, None, "USD", "charged", "visa_4242", None, 1, None, "Pro Plan Monthly (Duplicate Charge)"),
    ("txn_203", "usr_010", 149.00, 14.90, 0.0, "SAVE20", "USD", "failed_deducted", "mc_8811", None, 0, None, "Annual Add-on (Deducted, gateway timeout)"),
    ("txn_204", "usr_010", 299.00, 59.80, 0.0, None, "USD", "charged", "visa_4242", "inv_204", 0, "open", "Unrecognized Enterprise Seat Charge"),
    ("txn_205", "usr_008", 49.00, 4.90, 0.0, None, "USD", "pending_refund", "visa_1111", "inv_205", 0, None, "Refund awaiting settlement"),
]

SEED_INVOICES = [
    ("inv_201", "usr_010", "txn_201", 99.00, 9.90, "issued"),
    ("inv_204", "usr_010", "txn_204", 299.00, 59.80, "disputed"),
    ("inv_205", "usr_008", "txn_205", 49.00, 4.90, "issued"),
]

SEED_ORDERS = [
    ("ord_301", "usr_011", "prod_01", "Troy SmartHub Pro", 1, 249.00, "shipped", "742 Evergreen Terrace, Springfield", "1Z999AA10123456784", "UPS", "delayed_in_transit", "2026-12-05", None, 0, 0),
    ("ord_302", "usr_011", "prod_02", "Troy Sensor Kit (4-Pack)", 1, 129.00, "delivered", "742 Evergreen Terrace, Springfield", "1Z999AA10123456785", "UPS", "delivered_not_received", "2026-11-28", "2x Door Sensors", 1, 0),
    ("ord_303", "usr_015", "prod_03", "Troy Edge Gateway", 1, 399.00, "delivered", "221B Baker St, London", "FDX882910044", "FedEx", "delivered", "2026-11-20", None, 1, 0),
    ("ord_304", "usr_011", "prod_04", "Troy Desk Dock", 2, 158.00, "processing", "742 Evergreen Terrace, Springfield", None, "DHL", "label_created", "2026-12-07", None, 0, 1),
]

SEED_SUBSCRIPTIONS = [
    ("sub_401", "usr_012", "Enterprise", "active", 1, 199.00, 50000, 48500, None, "2027-01-01", "LIC-ENT-8842-ACTIVE", "activation_failed", json.dumps(["sso", "audit_logs", "api_access"])),
    ("sub_402", "usr_010", "Pro", "expired_despite_payment", 1, 99.00, 10000, 1200, "2026-11-15", "2026-12-15", "LIC-PRO-3321-PAID", "suspended", json.dumps(["api_access", "webhooks"])),
    ("sub_403", "usr_013", "Starter Trial", "trial_expired_early", 0, 0.00, 1000, 150, "2026-12-10", None, "LIC-TRIAL-1102", "inactive", json.dumps(["basic_crm"])),
]

SEED_DIAGNOSTICS = [
    ("diag_501", "usr_013", "web_app", "ERR_RENDER_502", "degraded", "Safari 17 / macOS", "/api/v2/sync", "stalled", "failed_timeout", "delayed", "Dashboard crashes on large CSV upload; API /api/v2/sync returning 502; Slack webhook integration failing."),
    ("diag_502", "usr_012", "notifications", "WARN_SMTP_421", "warning", "Chrome 130 / Windows", "/api/v2/notify", "healthy", "healthy", "blocked", "Email & push notifications not delivered due to stale webhook token."),
]

SEED_PRODUCTS = [
    ("prod_01", "Troy SmartHub Pro", "Hardware", 249.00, "10+ units: 15% off, 50+ units: 25% off", 42, "in_stock", json.dumps({"cpu": "Quad-Core ARM", "connectivity": "Wi-Fi 6 / Zigbee / Matter", "power": "USB-C PD"}), json.dumps(["iOS 17+", "Android 14+", "HomeKit", "Troy Cloud"]), "https://docs.troy.example.com/smarthub-pro", 1),
    ("prod_02", "Troy Sensor Kit (4-Pack)", "Accessories", 129.00, "10+ packs: 10% off", 120, "in_stock", json.dumps({"battery": "2-year CR2032", "protocol": "Thread / Zigbee"}), json.dumps(["Troy SmartHub Pro", "Troy Edge Gateway"]), "https://docs.troy.example.com/sensor-kit", 0),
    ("prod_03", "Troy Edge Gateway", "Enterprise Hardware", 399.00, "5+ units: 12% off, 25+ units: 22% off", 0, "backordered_restock_dec_15", json.dumps({"throughput": "10Gbps", "failover": "Dual LTE/5G"}), json.dumps(["Enterprise CRM", "AWS IoT", "Azure IoT"]), "https://docs.troy.example.com/edge-gateway", 1),
    ("prod_04", "Troy Desk Dock", "Accessories", 79.00, "20+ units: 15% off", 85, "in_stock", json.dumps({"ports": "3x USB-C, HDMI 2.1, GbE"}), json.dumps(["macOS", "Windows 11", "Linux"]), "https://docs.troy.example.com/desk-dock", 0),
]

SEED_RETURNS_WARRANTY = [
    ("ret_701", "usr_015", "ord_303", "prod_03", "warranty_repair", "in_repair", "eligible", 1, "2026-11-24", 0.0, 399.00, 1, "diagnostics_completed_awaiting_part", "Device arrived with damaged power module; warranty repair requested."),
    ("ret_702", "usr_011", "ord_302", "prod_02", "return_refund", "refund_disputed", "eligible", 0, None, 99.00, 129.00, 0, None, "Partial refund issued ($99 instead of $129); pickup not yet scheduled."),
]

SEED_COMPLAINTS = [
    ("cmp_801", "usr_016", "Repeated unresolved billing & wait time", "poor_service", "high", "open", 48, 3, 0, "none", 0.0, "Customer waited 48 mins on hold across 3 separate tickets without resolution; requests manager and compensation."),
]

SEED_SECURITY_INCIDENTS = [
    ("sec_901", "usr_017", "suspicious_login", "high", "investigating", "194.26.135.99", "Unrecognized login from Frankfurt Tor node; user also received phishing email claiming password expiry.", "not_requested", "not_requested"),
    ("sec_902", "usr_010", "data_export", "low", "pending", None, "GDPR personal data export requested.", "pending_generation", "not_requested"),
]

SEED_FEEDBACK = [
    ("fb_1001", "usr_018", "integration", "Native Linear & Jira two-way sync", "Allow two-way ticket sync between Troy CRM and Linear/Jira.", "under_review", 42),
    ("fb_1002", "usr_018", "accessibility", "Keyboard navigation in Inspector Drawer", "Add full Escape/Tab focus trapping and ARIA labels to drawer tabs.", "planned", 19),
]
