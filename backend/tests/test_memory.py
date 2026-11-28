from app.config import settings
from app.memory.store import (
    add_customer_memory,
    get_audit_logs,
    get_customer_memories,
    log_tool_audit,
)


def test_customer_memory_and_audit_log(tmp_path, monkeypatch):
    mem_db = tmp_path / "memory_test.db"
    monkeypatch.setattr(settings, "memory_db_path", mem_db)

    mem_id = add_customer_memory(
        user_key="carlos.otp@example.com",
        summary="SMS carrier blocked; resolved via email OTP fallback.",
        thread_id="thread-1",
    )
    assert mem_id > 0

    memories = get_customer_memories("carlos.otp@example.com")
    assert len(memories) == 1
    assert "email OTP fallback" in memories[0]["summary"]

    audit_id = log_tool_audit(
        thread_id="thread-1",
        tool_name="unlock_account",
        args={"user_id": "usr_001", "reason": "verified"},
        risk_tier="high",
        approval_status="approved",
        result={"unlocked": True},
        user_key="alex.login@example.com",
        operator_note="Verified via ticket #101",
    )
    assert audit_id > 0

    logs = get_audit_logs(thread_id="thread-1")
    assert len(logs) == 1
    assert logs[0]["approval_status"] == "approved"
    assert logs[0]["operator_note"] == "Verified via ticket #101"
