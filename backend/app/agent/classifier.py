import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings
from app.agent.providers import effective_llm_settings, get_vertex_llm, message_text
from app.mcp_server.catalog import TOOL_CATALOG

VALID_CATEGORIES: tuple[str, ...] = (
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
)

CLASSIFIER_SYSTEM_PROMPT = (
    "Classify the customer support message into 1 or 2 matching CRM categories.\n"
    "Categories:\n"
    "- account_auth: login, password reset, OTP, locked/suspended account, email change, 2FA, permissions, account deletion\n"
    "- billing_payments: duplicate charge, failed payment, billing amount, refund, coupon/discount, tax, invoice, unrecognized charge, dispute\n"
    "- orders_delivery: order not received, wrong/damaged/missing item, cancel order, delivery address, delayed shipment, tracking, replacement\n"
    "- subscription_management: subscription features unavailable, cancel subscription, auto-renewal, plan change, trial expired, usage limits, license key\n"
    "- technical_support: app crash, website down, slow performance, API 5xx error, integration/sync/upload failure, notifications, browser issue\n"
    "- product_enquiries: product availability, specs, compatibility, pricing, recommendations, bulk/custom quote, demo, comparison, docs\n"
    "- returns_warranty: return eligibility, warranty claim, repair status, return pickup, refund amount dispute, defective product, extended warranty\n"
    "- customer_complaints: poor service, repeated unresolved issues, misleading info, wait time, manager escalation, compensation request\n"
    "- security_privacy: suspicious login, compromised account, exposed PII, unauthorized changes, data export/deletion, phishing, vulnerability\n"
    "- feature_feedback: new feature request, improvement, third-party integration ask, UI/UX, accessibility, performance feedback\n"
    "Disambiguation: Return/warranty refund amount disputes or `ret_*` IDs belong to `returns_warranty` (not `billing_payments`).\n"
    'Return ONLY JSON: {"categories": ["<category_key>"]}'
)

CLASSIFIER_RESPONSE_FORMAT: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "category_classification",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "categories": {
                    "type": "array",
                    "items": {"type": "string", "enum": list(VALID_CATEGORIES)},
                }
            },
            "required": ["categories"],
            "additionalProperties": False,
        },
    },
}


def parse_categories_json(raw_text: str) -> list[str]:
    """Extract valid category keys from the Jev decision model's JSON output."""
    if not raw_text:
        return []
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return []
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    cats = parsed.get("categories") if isinstance(parsed, dict) else None
    if not isinstance(cats, list):
        return []
    seen: list[str] = []
    for c in cats:
        key = str(c).strip()
        if key in VALID_CATEGORIES and key not in seen:
            seen.append(key)
    return seen


def tools_for_categories(categories: list[str]) -> list[str]:
    """Return tool names for the classified categories (plus get_user_account for lookup)."""
    if not categories:
        return []
    cat_set = set(categories)
    names = [meta.name for meta in TOOL_CATALOG.values() if meta.category in cat_set]
    if "get_user_account" not in names:
        names.insert(0, "get_user_account")
    return names


async def classify_categories(message: str) -> list[str]:
    """Call the Jev-style decision model to classify a customer message into CRM categories."""
    cfg = effective_llm_settings()
    if not message.strip() or not cfg.enable_classifier:
        return []
    base_url = cfg.classifier_base_url.strip() or cfg.llm_base_url
    try:
        if cfg.llm_provider == "vertex":
            clf = get_vertex_llm(model=cfg.classifier_model, temperature=0.0, max_tokens=1024,
                                  schema=CLASSIFIER_RESPONSE_FORMAT["json_schema"]["schema"])
        else:
            clf = ChatOpenAI(
                base_url=base_url,
                model=cfg.classifier_model,
                api_key=cfg.llm_api_key,
                temperature=0.0,
                max_tokens=80,
                timeout=15.0,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": CLASSIFIER_RESPONSE_FORMAT,
                },
            )
        res: Any = await clf.ainvoke(
            [
                SystemMessage(content=CLASSIFIER_SYSTEM_PROMPT),
                HumanMessage(content=message.strip()),
            ]
        )
        cats = parse_categories_json(message_text(getattr(res, "content", "")))
        lowered = message.lower()
        if (re.search(r"\bret_\w+", lowered) or ("return" in lowered and "refund" in lowered)) and "returns_warranty" not in cats:
            cats.append("returns_warranty")
        return cats
    except Exception:
        return []
