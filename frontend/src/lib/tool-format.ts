import { completedActivityLabel } from "./activity-history";

export const TOOL_STATUS_LABELS: Record<string, string> = {
  search_tools: "Reviewing your request",
  mark_issue_resolved: "Marking issue as resolved",
  get_user_account: "Retrieving account details",
  get_login_attempts: "Reviewing recent sign-in activity",
  get_otp_logs: "Checking verification code delivery",
  check_email_availability: "Checking email availability",
  get_2fa_status: "Reviewing two-factor authentication settings",
  get_active_sessions: "Reviewing active sign-in sessions",
  check_deletion_eligibility: "Checking account deletion eligibility",
  get_user_permissions: "Reviewing account permissions",
  send_password_reset: "Sending a password reset link",
  resend_otp: "Resending your verification code",
  unlock_account: "Unlocking your account",
  update_user_email: "Updating your email address",
  reset_2fa: "Resetting two-factor authentication",
  lock_and_revoke_sessions: "Securing your account",
  request_account_deletion: "Processing account deletion",
  update_user_permissions: "Updating account permissions",
  get_billing_transactions: "Checking your billing transactions",
  get_invoice_details: "Checking invoice details",
  generate_invoice: "Generating your invoice",
  issue_refund: "Preparing your refund",
  apply_billing_adjustment: "Applying billing adjustment",
  open_payment_dispute: "Opening payment dispute",
  get_user_orders: "Checking your orders",
  track_shipment: "Tracking your shipment",
  cancel_order: "Cancelling your order",
  update_delivery_address: "Updating delivery address",
  create_replacement_order: "Creating replacement order",
  get_subscription_details: "Checking your subscription",
  cancel_subscription: "Cancelling your subscription",
  change_subscription_plan: "Updating subscription plan",
  repair_subscription_access: "Repairing subscription access",
  get_system_diagnostics: "Running system diagnostics",
  trigger_data_resync: "Synchronizing your data",
  create_engineering_ticket: "Escalating to engineering",
  search_products: "Searching the product catalogue",
  compare_products: "Comparing products",
  schedule_product_demo: "Scheduling product demo",
  get_return_warranty_records: "Checking return & warranty records",
  initiate_return_or_warranty: "Processing return or warranty",
  schedule_return_pickup: "Scheduling return pickup",
  adjust_return_refund: "Adjusting return refund",
  get_customer_complaints: "Reviewing complaint history",
  log_customer_complaint: "Logging your complaint",
  escalate_to_manager: "Escalating to a manager",
  issue_goodwill_compensation: "Issuing goodwill compensation",
  get_security_incidents: "Checking security logs",
  report_security_incident: "Logging security incident",
  process_privacy_request: "Processing privacy request",
  get_feedback_requests: "Checking feedback history",
  submit_feedback_request: "Submitting your feedback",
};

const ACRONYMS: Record<string, string> = {
  id: "ID",
  ids: "IDs",
  "2fa": "2FA",
  mfa: "MFA",
  otp: "OTP",
  crm: "CRM",
  api: "API",
  url: "URL",
  ip: "IP",
  sku: "SKU",
  eta: "ETA",
};

export function formatFieldLabel(key: string): string {
  const words = key
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!words.length) return key;
  return words
    .map((word, index) => {
      const lower = word.toLowerCase();
      if (ACRONYMS[lower]) return ACRONYMS[lower];
      if (index === 0) return lower.charAt(0).toUpperCase() + lower.slice(1);
      return lower;
    })
    .join(" ");
}

export function toolActivityLabel(name?: string): string {
  if (!name) return "Tool action";
  return TOOL_STATUS_LABELS[name] || formatFieldLabel(name);
}

export function toolCompletedLabel(name?: string): string {
  return completedActivityLabel(toolActivityLabel(name));
}

export function parseToolPayload(value: unknown): unknown {
  if (typeof value !== "string") return value;
  const trimmed = value.trim();
  if (!trimmed) return "";
  if ((trimmed.startsWith("{") && trimmed.endsWith("}")) || (trimmed.startsWith("[") && trimmed.endsWith("]"))) {
    try {
      return JSON.parse(trimmed);
    } catch {
      return value;
    }
  }
  return value;
}

export function formatScalarValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "None";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return String(value);
  return String(value);
}
