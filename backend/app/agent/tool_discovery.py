from typing import Any
from langchain_core.tools import tool

from app.mcp_server.catalog import TOOL_CATALOG, search_catalog


@tool
def search_tools(query: str, category: str | None = None) -> dict[str, Any]:
    """Search and dynamically load CRM MCP tools matching a query.

    Args:
        query: Keywords describing what you need to do (e.g. 'billing refund', 'track order', 'subscription cancel').
        category: Optional CRM category filter (e.g. 'account_auth', 'billing_payments', 'orders_delivery',
            'subscription_management', 'technical_support', 'product_enquiries', 'returns_warranty',
            'customer_complaints', 'security_privacy', 'feature_feedback'). Leave empty to search all categories.
    """
    matches = search_catalog(query=query, category=category, limit=8)
    return {
        "loaded_tools": [
            {
                "name": m.name,
                "description": m.description,
                "risk_tier": m.risk_tier,
                "category": m.category,
            }
            for m in matches
        ]
    }


def build_openai_tool_definitions(
    active_tool_names: list[str],
    mcp_schemas: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build OpenAI-format tool definitions for `search_tools` plus all dynamically loaded MCP tools."""
    tools: list[dict[str, Any]] = [
        {
            "type": "function",
            "function": {
                "name": "search_tools",
                "description": search_tools.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Keywords describing the capability needed.",
                        },
                        "category": {
                            "type": "string",
                            "description": (
                                "Optional CRM category filter: 'account_auth', 'billing_payments', 'orders_delivery', "
                                "'subscription_management', 'technical_support', 'product_enquiries', 'returns_warranty', "
                                "'customer_complaints', 'security_privacy', or 'feature_feedback'."
                            ),
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "mark_issue_resolved",
                "description": (
                    "Mark the customer's support issue as resolved and end the conversation. "
                    "Call this ONLY when the customer confirms their issue is fixed/resolved, "
                    "or when a completed action requires no further customer verification."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string",
                            "description": "Short 1-sentence summary of how the issue was resolved.",
                        },
                    },
                    "required": ["summary"],
                },
            },
        },
    ]

    for name in active_tool_names:
        schema = mcp_schemas.get(name)
        meta = TOOL_CATALOG.get(name)
        if not schema:
            continue
        desc = schema.get("description") or (meta.description if meta else "")
        if meta and meta.risk_tier == "high":
            desc = f"[HIGH RISK - REQUIRES HUMAN APPROVAL] {desc}"
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "parameters": schema.get("inputSchema", {"type": "object", "properties": {}}),
                },
            }
        )

    return tools
