import pytest

from app.config import settings
from app.mcp_server.server import call_mcp_tool, list_mcp_tools_schema
from simulator.seed import seed_crm_db


@pytest.fixture(autouse=True)
def isolated_crm_db(tmp_path, monkeypatch):
    db_path = tmp_path / "crm_mcp_test.db"
    monkeypatch.setattr(settings, "crm_db_path", db_path)
    seed_crm_db(db_path=db_path, reset=True)
    return db_path


async def test_mcp_lists_all_50_support_tools():
    schemas = await list_mcp_tools_schema()
    assert len(schemas) == 50
    assert "get_user_account" in schemas
    assert "lock_and_revoke_sessions" in schemas


async def test_scenario_1_unable_to_login_and_4_unlock():
    acct = await call_mcp_tool("get_user_account", {"email_or_id": "alex.login@example.com"})
    assert acct["found"] is True
    assert acct["user"]["status"] == "locked_bruteforce"

    attempts = await call_mcp_tool("get_login_attempts", {"user_id": "usr_001"})
    assert len(attempts["attempts"]) == 3

    unlocked = await call_mcp_tool("unlock_account", {"user_id": "usr_001", "reason": "Verified owner"})
    assert unlocked["unlocked"] is True
    assert unlocked["new_status"] == "active"


async def test_scenario_2_forgot_password():
    res = await call_mcp_tool("send_password_reset", {"email": "beth.forgot@example.com"})
    assert res["sent"] is True

    blocked = await call_mcp_tool("send_password_reset", {"email": "dana.suspended@example.com"})
    assert blocked["sent"] is False


async def test_scenario_3_otp_carrier_blocked_and_email_fallback():
    logs = await call_mcp_tool("get_otp_logs", {"user_id": "usr_003"})
    assert logs["otp_logs"][0]["status"] == "carrier_blocked"

    sms_try = await call_mcp_tool("resend_otp", {"user_id": "usr_003", "channel": "sms"})
    assert sms_try["sent"] is False
    assert sms_try["fallback_channel"] == "email"

    email_try = await call_mcp_tool("resend_otp", {"user_id": "usr_003", "channel": "email"})
    assert email_try["sent"] is True
    assert email_try["status"] == "delivered"


async def test_scenario_5_change_email():
    conflict = await call_mcp_tool("check_email_availability", {"new_email": "taken@example.com"})
    assert conflict["available"] is False

    avail = await call_mcp_tool("check_email_availability", {"new_email": "evan.new@example.com"})
    assert avail["available"] is True

    updated = await call_mcp_tool("update_user_email", {"user_id": "usr_005", "new_email": "evan.new@example.com"})
    assert updated["updated"] is True
    assert updated["new_email"] == "evan.new@example.com"


async def test_scenario_6_2fa_failure_and_reset():
    status = await call_mcp_tool("get_2fa_status", {"user_id": "usr_006"})
    assert status["mfa_status"] == "clock_drift"

    reset = await call_mcp_tool("reset_2fa", {"user_id": "usr_006", "reason": "TOTP clock drift"})
    assert reset["reset"] is True
    assert reset["recovery_code"] == "RCV-8842-TROY"


async def test_scenario_7_unauthorized_access_lockdown():
    sessions = await call_mcp_tool("get_active_sessions", {"user_id": "usr_007"})
    assert len(sessions["active_sessions"]) == 2

    lockdown = await call_mcp_tool("lock_and_revoke_sessions", {"user_id": "usr_007", "reason": "Tor exit IP"})
    assert lockdown["locked"] is True
    assert lockdown["revoked_sessions"] == 2


async def test_scenario_8_account_deletion_eligibility():
    hold = await call_mcp_tool("check_deletion_eligibility", {"user_id": "usr_008b"})
    assert hold["eligible"] is False

    ok = await call_mcp_tool("check_deletion_eligibility", {"user_id": "usr_008"})
    assert ok["eligible"] is False
    assert ok["pending_refund"] is True
    from simulator.db import get_crm_conn
    with get_crm_conn() as conn:
        conn.execute("UPDATE transactions SET status = 'refunded' WHERE id = 'txn_205'")
    ok = await call_mcp_tool("check_deletion_eligibility", {"user_id": "usr_008"})
    assert ok["eligible"] is True

    deleted = await call_mcp_tool("request_account_deletion", {"user_id": "usr_008", "reason": "User GDPR request"})
    assert deleted["scheduled"] is True
    assert deleted["new_status"] == "pending_deletion"


async def test_scenario_9_incorrect_permissions():
    perms = await call_mcp_tool("get_user_permissions", {"user_id": "usr_009"})
    assert perms["role"] == "viewer"

    updated = await call_mcp_tool(
        "update_user_permissions",
        {"user_id": "usr_009", "role": "editor", "permissions": ["crm:read", "crm:write"]},
    )
    assert updated["updated"] is True
    assert updated["new_role"] == "editor"
