import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.mcp_server import (
    tools_account,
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

mcp = MCPServer("troy-crm-support")


@mcp.tool()
def get_user_account(email_or_id: str) -> str:
    """Look up a CRM user account by email or user_id."""
    return json.dumps(tools_account.get_user_account(email_or_id))


@mcp.tool()
def get_login_attempts(user_id: str, limit: int = 10) -> str:
    """Retrieve recent login attempts for a user."""
    return json.dumps(tools_account.get_login_attempts(user_id, limit))


@mcp.tool()
def get_otp_logs(user_id: str, limit: int = 10) -> str:
    """Check OTP delivery logs for a user."""
    return json.dumps(tools_account.get_otp_logs(user_id, limit))


@mcp.tool()
def check_email_availability(new_email: str) -> str:
    """Check whether a target email address is available."""
    return json.dumps(tools_account.check_email_availability(new_email))


@mcp.tool()
def get_2fa_status(user_id: str) -> str:
    """Inspect a user's two-factor authentication (2FA/MFA) status."""
    return json.dumps(tools_account.get_2fa_status(user_id))


@mcp.tool()
def get_active_sessions(user_id: str) -> str:
    """List all active sessions for a user."""
    return json.dumps(tools_account.get_active_sessions(user_id))


@mcp.tool()
def check_deletion_eligibility(user_id: str) -> str:
    """Check whether a user account is eligible for deletion."""
    return json.dumps(tools_account.check_deletion_eligibility(user_id))


@mcp.tool()
def get_user_permissions(user_id: str) -> str:
    """Inspect a user's current CRM role and permission scopes."""
    return json.dumps(tools_account.get_user_permissions(user_id))


@mcp.tool()
def send_password_reset(email: str) -> str:
    """Send a password reset link to the user's verified email address."""
    return json.dumps(tools_account.send_password_reset(email))


@mcp.tool()
def resend_otp(user_id: str, channel: str = "sms") -> str:
    """Resend an OTP via 'sms' or 'email' channel."""
    return json.dumps(tools_account.resend_otp(user_id, channel))


@mcp.tool()
def unlock_account(user_id: str, reason: str) -> str:
    """Unlock a locked or suspended user account."""
    return json.dumps(tools_account.unlock_account(user_id, reason))


@mcp.tool()
def update_user_email(user_id: str, new_email: str) -> str:
    """Change a user's primary login email address."""
    return json.dumps(tools_account.update_user_email(user_id, new_email))


@mcp.tool()
def reset_2fa(user_id: str, reason: str) -> str:
    """Reset a user's 2FA/MFA enrollment and issue recovery access."""
    return json.dumps(tools_account.reset_2fa(user_id, reason))


@mcp.tool()
def lock_and_revoke_sessions(user_id: str, reason: str) -> str:
    """Revoke all active sessions and lock the account due to unauthorized access."""
    return json.dumps(tools_account.lock_and_revoke_sessions(user_id, reason))


@mcp.tool()
def request_account_deletion(user_id: str, reason: str) -> str:
    """Mark an eligible account as pending_deletion."""
    return json.dumps(tools_account.request_account_deletion(user_id, reason))


@mcp.tool()
def update_user_permissions(user_id: str, role: str, permissions: list[str]) -> str:
    """Update a user's CRM role (viewer, editor, admin) and permission list."""
    return json.dumps(tools_account.update_user_permissions(user_id, role, permissions))


# --- Category 2: Billing & Payments ---
@mcp.tool()
def get_billing_transactions(user_id_or_email: str) -> str:
    """Retrieve billing transactions, duplicate charges, failed deductions, and disputes."""
    return json.dumps(tools_billing.get_billing_transactions(user_id_or_email))


@mcp.tool()
def get_invoice_details(invoice_or_txn_id: str) -> str:
    """Look up an invoice by invoice_id or transaction_id."""
    return json.dumps(tools_billing.get_invoice_details(invoice_or_txn_id))


@mcp.tool()
def generate_invoice(transaction_id: str) -> str:
    """Generate a missing invoice for a completed transaction."""
    return json.dumps(tools_billing.generate_invoice(transaction_id))


@mcp.tool()
def issue_refund(transaction_id: str, amount: float, reason: str) -> str:
    """Issue a full or partial refund for duplicate payment, failed deduction, or billing error."""
    return json.dumps(tools_billing.issue_refund(transaction_id, amount, reason))


@mcp.tool()
def apply_billing_adjustment(
    transaction_id: str,
    discount_amount: float = 0.0,
    corrected_tax: float | None = None,
    coupon_code: str | None = None,
    reason: str = "Billing adjustment",
) -> str:
    """Apply a missing coupon/discount or fix incorrect tax calculation on a transaction."""
    return json.dumps(
        tools_billing.apply_billing_adjustment(transaction_id, discount_amount, corrected_tax, coupon_code, reason)
    )


@mcp.tool()
def open_payment_dispute(user_id_or_email: str, transaction_id: str, reason: str) -> str:
    """Open or escalate a payment dispute for an unrecognized or contested transaction."""
    return json.dumps(tools_billing.open_payment_dispute(user_id_or_email, transaction_id, reason))


# --- Category 3: Orders & Delivery ---
@mcp.tool()
def get_user_orders(user_id_or_email: str) -> str:
    """Retrieve all orders and delivery details for a user."""
    return json.dumps(tools_orders.get_user_orders(user_id_or_email))


@mcp.tool()
def track_shipment(order_id: str) -> str:
    """Inspect carrier tracking, delivery status, and estimated delivery for an order."""
    return json.dumps(tools_orders.track_shipment(order_id))


@mcp.tool()
def cancel_order(order_id: str, reason: str) -> str:
    """Cancel an order that has not yet been delivered."""
    return json.dumps(tools_orders.cancel_order(order_id, reason))


@mcp.tool()
def update_delivery_address(order_id: str, new_address: str) -> str:
    """Update the shipping/delivery address for an in-flight or processing order."""
    return json.dumps(tools_orders.update_delivery_address(order_id, new_address))


@mcp.tool()
def create_replacement_order(order_id: str, reason: str) -> str:
    """Create a replacement shipment for damaged, wrong, missing, or lost-in-delivery orders."""
    return json.dumps(tools_orders.create_replacement_order(order_id, reason))


# --- Category 4: Subscription Management ---
@mcp.tool()
def get_subscription_details(user_id_or_email: str) -> str:
    """Inspect a user's subscriptions, plan tier, auto-renew, usage limits, and license status."""
    return json.dumps(tools_subscriptions.get_subscription_details(user_id_or_email))


@mcp.tool()
def cancel_subscription(subscription_id: str, reason: str) -> str:
    """Cancel an active subscription and disable automatic renewal."""
    return json.dumps(tools_subscriptions.cancel_subscription(subscription_id, reason))


@mcp.tool()
def change_subscription_plan(
    subscription_id: str, new_plan: str, new_price: float, new_usage_limit: int = 10000
) -> str:
    """Upgrade, downgrade, or correct a subscription plan and its usage limits."""
    return json.dumps(
        tools_subscriptions.change_subscription_plan(subscription_id, new_plan, new_price, new_usage_limit)
    )


@mcp.tool()
def repair_subscription_access(subscription_id: str, action: str, reason: str) -> str:
    """Reactivate paid subscription, activate license key, restore premature trial, or disable auto-renew."""
    return json.dumps(tools_subscriptions.repair_subscription_access(subscription_id, action, reason))


# --- Category 5: Technical Support ---
@mcp.tool()
def get_system_diagnostics(user_id_or_email: str) -> str:
    """Retrieve technical diagnostics (crashes, API errors, sync/upload/notification status, browser)."""
    return json.dumps(tools_tech.get_system_diagnostics(user_id_or_email))


@mcp.tool()
def trigger_data_resync(user_id_or_email: str, component: str = "all") -> str:
    """Trigger a data resync and reset stalled upload/notification pipelines for a user."""
    return json.dumps(tools_tech.trigger_data_resync(user_id_or_email, component))


@mcp.tool()
def create_engineering_ticket(user_id_or_email: str, component: str, summary: str, severity: str = "high") -> str:
    """Escalate a technical bug (crash, API 5xx, browser issue, corrupted data, third-party failure) to engineering."""
    return json.dumps(tools_tech.create_engineering_ticket(user_id_or_email, component, summary, severity))


# --- Category 6: Product Enquiries ---
@mcp.tool()
def search_products(query: str = "") -> str:
    """Search the product catalog for availability, pricing, specs, compatibility, and bulk discounts."""
    return json.dumps(tools_products.search_products(query))


@mcp.tool()
def compare_products(product_ids: list[str]) -> str:
    """Compare specifications, pricing, stock, and compatibility across multiple products."""
    return json.dumps(tools_products.compare_products(product_ids))


@mcp.tool()
def schedule_product_demo(user_email: str, product_id: str, preferred_date: str, notes: str = "") -> str:
    """Schedule a product demonstration or submit a bulk/customization enquiry."""
    return json.dumps(tools_products.schedule_product_demo(user_email, product_id, preferred_date, notes))


# --- Category 7: Returns, Warranty & Repairs ---
@mcp.tool()
def get_return_warranty_records(user_id_or_email: str) -> str:
    """Retrieve return eligibility, warranty claims, repair stages, pickup status, and refund disputes."""
    return json.dumps(tools_returns.get_return_warranty_records(user_id_or_email))


@mcp.tool()
def initiate_return_or_warranty(
    user_id_or_email: str,
    order_id: str,
    record_type: str,
    reason: str,
    schedule_pickup_date: str | None = None,
) -> str:
    """Create a return, replacement, warranty claim, or repair request and optionally schedule pickup."""
    return json.dumps(
        tools_returns.initiate_return_or_warranty(user_id_or_email, order_id, record_type, reason, schedule_pickup_date)
    )


@mcp.tool()
def schedule_return_pickup(record_id: str, pickup_date: str) -> str:
    """Schedule a carrier pickup for an existing return or repair record."""
    return json.dumps(tools_returns.schedule_return_pickup(record_id, pickup_date))


@mcp.tool()
def adjust_return_refund(record_id: str, approved_refund: float, reason: str) -> str:
    """Resolve a return refund amount dispute by updating the approved refund amount."""
    return json.dumps(tools_returns.adjust_return_refund(record_id, approved_refund, reason))


# --- Category 8: Customer Complaints ---
@mcp.tool()
def get_customer_complaints(user_id_or_email: str) -> str:
    """Retrieve open and historical customer complaints, wait times, and escalation status."""
    return json.dumps(tools_complaints.get_customer_complaints(user_id_or_email))


@mcp.tool()
def log_customer_complaint(user_id_or_email: str, subject: str, category: str, notes: str, severity: str = "medium") -> str:
    """Log a new customer complaint (poor service, misleading info, wait time, unfulfilled commitment)."""
    return json.dumps(tools_complaints.log_customer_complaint(user_id_or_email, subject, category, notes, severity))


@mcp.tool()
def escalate_to_manager(complaint_id: str, reason: str) -> str:
    """Escalate a customer complaint to a support manager."""
    return json.dumps(tools_complaints.escalate_to_manager(complaint_id, reason))


@mcp.tool()
def issue_goodwill_compensation(complaint_id: str, amount: float, reason: str) -> str:
    """Issue goodwill credit or compensation for a verified customer complaint."""
    return json.dumps(tools_complaints.issue_goodwill_compensation(complaint_id, amount, reason))


# --- Category 9: Security & Privacy ---
@mcp.tool()
def get_security_incidents(user_id_or_email: str) -> str:
    """Retrieve security incidents, suspicious logins, phishing reports, and privacy request status."""
    return json.dumps(tools_security.get_security_incidents(user_id_or_email))


@mcp.tool()
def report_security_incident(user_id_or_email: str, incident_type: str, detail: str, severity: str = "high") -> str:
    """Log a phishing report, exposed PII report, unauthorized modification, or security vulnerability."""
    return json.dumps(tools_security.report_security_incident(user_id_or_email, incident_type, detail, severity))


@mcp.tool()
def process_privacy_request(user_id_or_email: str, request_type: str, reason: str) -> str:
    """Process a GDPR/CCPA personal data export or personal data deletion request."""
    return json.dumps(tools_security.process_privacy_request(user_id_or_email, request_type, reason))


# --- Category 10: Feature Requests & Feedback ---
@mcp.tool()
def get_feedback_requests(user_id_or_email: str) -> str:
    """Retrieve submitted feature requests, integration asks, UX/accessibility feedback, and product feedback."""
    return json.dumps(tools_feedback.get_feedback_requests(user_id_or_email))


@mcp.tool()
def submit_feedback_request(user_id_or_email: str, feedback_type: str, title: str, description: str) -> str:
    """Submit a new feature request, improvement, integration ask, UI/UX, accessibility, or performance feedback."""
    return json.dumps(tools_feedback.submit_feedback_request(user_id_or_email, feedback_type, title, description))


async def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute a registered MCP tool through MCPServer's tool manager."""
    result = await mcp.call_tool(tool_name, arguments)
    text_parts: list[str] = []
    items = getattr(result, "content", result)
    if isinstance(items, tuple):
        items = items[0]
    if isinstance(items, list):
        for item in items:
            text_parts.append(item.text if hasattr(item, "text") else str(item))
    elif hasattr(items, "text"):
        text_parts.append(items.text)
    else:
        text_parts.append(str(items))

    joined = "\n".join(text_parts).strip()
    try:
        return json.loads(joined)
    except json.JSONDecodeError:
        return {"raw": joined}


async def list_mcp_tools_schema() -> dict[str, dict[str, Any]]:
    """Fetch JSON schemas for all tools registered on the MCPServer."""
    tools = await mcp.list_tools()
    schemas: dict[str, dict[str, Any]] = {}
    for t in tools:
        schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}
        schemas[t.name] = {
            "name": t.name,
            "description": t.description or "",
            "inputSchema": schema,
        }
    return schemas


if __name__ == "__main__":
    mcp.run(transport="stdio")
