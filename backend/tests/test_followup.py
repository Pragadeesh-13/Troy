import asyncio
import json
import pytest
from langchain_core.messages import ToolMessage

from app.agent.followup import (
    FollowupManager,
    has_resolved_marker,
    is_customer_confirmation,
    pending_customer_action_from_messages,
    strip_resolved_marker,
)
from app.config import settings
from app.memory.store import upsert_support_ticket


def test_resolved_marker_helpers():
    raw = "Glad to hear you are back in. Your ticket is closed. [[RESOLVED]]"
    assert has_resolved_marker(raw)
    assert strip_resolved_marker(raw) == "Glad to hear you are back in. Your ticket is closed."
    assert not has_resolved_marker("Please try logging in and let me know if it works.")


def test_is_customer_confirmation():
    assert is_customer_confirmation("Yes, I reset my password and I'm back in!")
    assert is_customer_confirmation("Worked, thanks!")
    assert is_customer_confirmation("I logged in, all good now")
    assert is_customer_confirmation("Got my account back")
    assert is_customer_confirmation("im good")
    assert is_customer_confirmation("I'm good")
    assert is_customer_confirmation("that's all")
    assert is_customer_confirmation("nothing else")
    assert not is_customer_confirmation("im not good")
    assert not is_customer_confirmation("Okay")
    assert not is_customer_confirmation("I haven't received the email yet")
    assert not is_customer_confirmation("No, still not working")
    assert not is_customer_confirmation("It didn't work")


def test_pending_customer_action_detection():
    msg = ToolMessage(
        content=json.dumps({"sent": True, "email": "alex.login@example.com"}),
        tool_call_id="tc_1",
        name="send_password_reset",
    )
    action = pending_customer_action_from_messages([msg])
    assert action is not None
    assert action["type"] == "password_reset"
    assert pending_customer_action_from_messages([msg], completed_actions={"password_reset"}) is None


@pytest.mark.asyncio
async def test_followup_crm_event_and_inactivity_handoff(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "memory.db")
    monkeypatch.setattr(settings, "crm_db_path", tmp_path / "crm.db")
    monkeypatch.setattr(settings, "database_url", "")
    monkeypatch.setattr(settings, "enable_followup_watcher", True)
    monkeypatch.setattr(settings, "followup_checkin_seconds", 0.05)
    monkeypatch.setattr(settings, "followup_escalate_seconds", 0.05)

    upsert_support_ticket(
        thread_id="t-followup-1",
        user_email="alex.login@example.com",
        customer_name="Alex Mercer",
        category="account_auth",
        last_message="I need help with login",
        status="active",
    )

    recorded_messages: list[str] = []
    updates: list[tuple[str, str, bool]] = []

    class FakeGraph:
        async def aupdate_state(self, config, payload):
            for m in payload.get("messages", []):
                recorded_messages.append(str(m.content))

    async def on_update(thread_id: str, msg: str, resolved: bool = False):
        updates.append((thread_id, msg, resolved))

    manager = FollowupManager()
    res = await manager.handle_crm_event(
        thread_id="t-followup-1",
        user_email="alex.login@example.com",
        event_type="password_reset_completed",
        graph=FakeGraph(),
        on_update=on_update,
    )
    assert res["ok"] is True
    assert "password_reset" in manager.completed_actions_for("t-followup-1")
    assert len(recorded_messages) == 1
    assert "password reset has been completed" in recorded_messages[0].lower()

    await asyncio.sleep(0.22)
    await manager.shutdown()

    assert len(recorded_messages) == 3
    assert "are you still there" in recorded_messages[1].lower()
    assert "marking this ticket as resolved" in recorded_messages[2].lower()
    assert [u[2] for u in updates] == [False, False, True]


@pytest.mark.asyncio
async def test_inactivity_handoff_when_customer_action_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "memory.db")
    monkeypatch.setattr(settings, "crm_db_path", tmp_path / "crm.db")
    monkeypatch.setattr(settings, "database_url", "")
    monkeypatch.setattr(settings, "enable_followup_watcher", True)
    monkeypatch.setattr(settings, "followup_checkin_seconds", 0.05)
    monkeypatch.setattr(settings, "followup_escalate_seconds", 0.05)

    upsert_support_ticket(
        thread_id="t-followup-2",
        user_email="alex.login@example.com",
        customer_name="Alex Mercer",
        category="account_auth",
        last_message="Sent reset link",
        status="active",
    )

    recorded_messages: list[str] = []

    class FakeGraph:
        async def aupdate_state(self, config, payload):
            for m in payload.get("messages", []):
                recorded_messages.append(str(m.content))

    async def on_update(thread_id: str, msg: str, resolved: bool = False):
        return None

    manager = FollowupManager()
    manager.track_thread(
        "t-followup-2",
        "alex.login@example.com",
        "password_reset",
        FakeGraph(),
        on_update,
        auto_resolve_on_silence=False,
    )
    await asyncio.sleep(0.22)
    await manager.shutdown()

    assert len(recorded_messages) == 2
    assert "are you still there" in recorded_messages[0].lower()
    assert "marked active" in recorded_messages[1].lower()
    assert "human support specialist" in recorded_messages[1].lower()
