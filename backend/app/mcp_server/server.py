import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.mcp_server import tools_account

mcp = MCPServer("troy-crm-account-auth")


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
