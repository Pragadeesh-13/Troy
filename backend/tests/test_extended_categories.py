import asyncio

from app.mcp_server import (
    tools_billing,
    tools_complaints,
    tools_feedback,
    tools_orders,
    tools_products,
    tools_returns,
    tools_security,
    tools_subscriptions,
    tools_tech,
)
from app.mcp_server.catalog import search_catalog
from app.mcp_server.server import list_mcp_tools_schema
from simulator.seed import seed_crm_db


def test_all_extended_categories_tools(tmp_path):
    db_file = tmp_path / "crm_ext.db"
    seed_crm_db(db_path=db_file, reset=True)

    # 2. Billing & Payments
    txns = tools_billing.get_billing_transactions("claire.billing@example.com", db_path=db_file)
    assert txns["found"] and len(txns["transactions"]) >= 4
    inv = tools_billing.generate_invoice("txn_202", db_path=db_file)
    assert inv["generated"] is True
    refund = tools_billing.issue_refund("txn_202", 99.0, "Duplicate charge", db_path=db_file)
    assert refund["refunded"] is True
    adj = tools_billing.apply_billing_adjustment("txn_201", discount_amount=10.0, coupon_code="SAVE10", db_path=db_file)
    assert adj["adjusted"] is True
    dispute = tools_billing.open_payment_dispute("claire.billing@example.com", "txn_204", "Unrecognized", db_path=db_file)
    assert dispute["opened"] is True

    # 3. Orders & Delivery
    orders = tools_orders.get_user_orders("marcus.orders@example.com", db_path=db_file)
    assert orders["found"] and len(orders["orders"]) >= 2
    track = tools_orders.track_shipment("ord_301", db_path=db_file)
    assert track["found"] and track["delivery_status"] == "delayed_in_transit"
    addr = tools_orders.update_delivery_address("ord_304", "100 New Ave", db_path=db_file)
    assert addr["updated"] is True
    rep = tools_orders.create_replacement_order("ord_302", "Delivered not received", db_path=db_file)
    assert rep["created"] is True
    cancel = tools_orders.cancel_order("ord_304", "Customer requested", db_path=db_file)
    assert cancel["cancelled"] is True

    # 4. Subscription Management
    subs = tools_subscriptions.get_subscription_details("elena.sub@example.com", db_path=db_file)
    assert subs["found"] and subs["subscriptions"][0]["license_status"] == "activation_failed"
    rep_sub = tools_subscriptions.repair_subscription_access("sub_401", "activate_license", "Fix license", db_path=db_file)
    assert rep_sub["repaired"] is True
    chg_sub = tools_subscriptions.change_subscription_plan("sub_401", "Enterprise Plus", 299.0, 100000, db_path=db_file)
    assert chg_sub["updated"] is True
    can_sub = tools_subscriptions.cancel_subscription("sub_402", "User requested", db_path=db_file)
    assert can_sub["cancelled"] is True

    # 5. Technical Support
    diag = tools_tech.get_system_diagnostics("devon.tech@example.com", db_path=db_file)
    assert diag["found"] and diag["diagnostics"][0]["error_code"] == "ERR_RENDER_502"
    resync = tools_tech.trigger_data_resync("devon.tech@example.com", "sync", db_path=db_file)
    assert resync["resynced"] is True
    tkt = tools_tech.create_engineering_ticket("devon.tech@example.com", "web_app", "CSV crash", db_path=db_file)
    assert tkt["created"] is True

    # 6. Product Enquiries
    prods = tools_products.search_products("SmartHub", db_path=db_file)
    assert prods["count"] >= 1
    cmp_res = tools_products.compare_products(["prod_01", "prod_03"], db_path=db_file)
    assert cmp_res["compared"] and len(cmp_res["products"]) == 2
    demo = tools_products.schedule_product_demo("nina.product@example.com", "prod_01", "2026-12-10", db_path=db_file)
    assert demo["scheduled"] is True

    # 7. Returns, Warranty & Repairs
    rw = tools_returns.get_return_warranty_records("omar.returns@example.com", db_path=db_file)
    assert rw["found"] and rw["records"][0]["id"] == "ret_701"
    pickup = tools_returns.schedule_return_pickup("ret_702", "2026-12-06", db_path=db_file)
    assert pickup["scheduled"] is True
    adj_ref = tools_returns.adjust_return_refund("ret_702", 129.0, "Full refund approved", db_path=db_file)
    assert adj_ref["adjusted"] is True
    new_rw = tools_returns.initiate_return_or_warranty("omar.returns@example.com", "ord_303", "replacement", "Defective", "2026-12-07", db_path=db_file)
    assert new_rw["created"] is True

    # 8. Customer Complaints
    cmps = tools_complaints.get_customer_complaints("rachel.complaint@example.com", db_path=db_file)
    assert cmps["found"] and cmps["complaints"][0]["wait_time_minutes"] == 48
    esc = tools_complaints.escalate_to_manager("cmp_801", "Repeated unresolved issues", db_path=db_file)
    assert esc["escalated"] is True
    comp = tools_complaints.issue_goodwill_compensation("cmp_801", 50.0, "Wait time goodwill", db_path=db_file)
    assert comp["issued"] is True
    new_cmp = tools_complaints.log_customer_complaint("rachel.complaint@example.com", "Wait time", "excessive_wait", "Long wait", db_path=db_file)
    assert new_cmp["logged"] is True

    # 9. Security & Privacy
    sec = tools_security.get_security_incidents("victor.security@example.com", db_path=db_file)
    assert sec["found"] and sec["incidents"][0]["incident_type"] == "suspicious_login"
    rep_sec = tools_security.report_security_incident("victor.security@example.com", "phishing", "Phishing email", db_path=db_file)
    assert rep_sec["reported"] is True
    priv = tools_security.process_privacy_request("victor.security@example.com", "data_export", "GDPR export", db_path=db_file)
    assert priv["processed"] and priv["data_export_status"] == "ready_for_download"

    # 10. Feature Requests & Feedback
    fbs = tools_feedback.get_feedback_requests("sophia.feedback@example.com", db_path=db_file)
    assert fbs["found"] and len(fbs["feedback"]) >= 2
    sub_fb = tools_feedback.submit_feedback_request("sophia.feedback@example.com", "feature", "Dark mode", "Add dark mode", db_path=db_file)
    assert sub_fb["submitted"] is True


def test_catalog_and_mcp_registration_for_all_categories():
    categories = [
        "account_auth",
        "billing_payments",
        "orders_delivery",
        "subscription_management",
        "technical_support",
        "product_enquiries",
        "returns_warranty",
        "customer_complaints",
        "security_privacy",
        "feature_feedback",
    ]
    for cat in categories:
        matches = search_catalog(query="", category=cat, limit=10)
        assert len(matches) >= 2, f"Expected tools for category {cat}"

    schemas = asyncio.run(list_mcp_tools_schema())
    assert "issue_refund" in schemas
    assert "track_shipment" in schemas
    assert "cancel_subscription" in schemas
    assert "get_system_diagnostics" in schemas
    assert "search_products" in schemas
    assert "adjust_return_refund" in schemas
    assert "escalate_to_manager" in schemas
    assert "process_privacy_request" in schemas
    assert "submit_feedback_request" in schemas


def test_jev_classifier_parsing_and_tool_mapping():
    from app.agent.classifier import parse_categories_json, tools_for_categories

    cats = parse_categories_json('\n\n{"categories": ["billing_payments", "orders_delivery", "invalid_cat"]}')
    assert cats == ["billing_payments", "orders_delivery"]

    tools = tools_for_categories(cats)
    assert "get_user_account" in tools
    assert "get_billing_transactions" in tools
    assert "issue_refund" in tools
    assert "get_user_orders" in tools
    assert "track_shipment" in tools
    assert parse_categories_json("not json") == []


def test_suggestions_json_parsing():
    from app.agent.suggestions import parse_suggestions_json

    out = parse_suggestions_json('{"suggestions": ["Check my duplicate charge", "Request a refund", "View my invoices"]}')
    assert out == ["Check my duplicate charge", "Request a refund", "View my invoices"]
    assert parse_suggestions_json("invalid") == []


