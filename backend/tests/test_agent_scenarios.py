from typing import Any
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from app.agent.graph import build_troy_graph
from app.config import settings
from app.memory.checkpointer import create_async_checkpointer
from app.memory.store import get_audit_logs, get_customer_memories, init_memory_db
from simulator.seed import seed_crm_db


class ScriptedLLM:
    """Deterministic fake LLM that supports .bind_tools() and scripted AIMessage turns."""

    def __init__(self, script_fn):
        self.script_fn = script_fn
        self.bound_tool_names: list[str] = []

    def bind_tools(self, tools: list[dict[str, Any]]):
        self.bound_tool_names = [t["function"]["name"] for t in tools]
        return self

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.script_fn(messages, self.bound_tool_names)


async def test_progress_reports_each_tool_in_a_batch(troy_env):
    turns = {"count": 0}

    def script(messages, tools):
        turns["count"] += 1
        if turns["count"] == 1:
            return AIMessage(content="", tool_calls=[
                {"id": "account", "name": "get_user_account", "args": {"email_or_id": "usr_001"}},
                {"id": "logins", "name": "get_login_attempts", "args": {"user_id": "usr_001"}},
            ])
        return AIMessage(content="Your account details have been reviewed.")

    graph = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script))
    tools_started = []
    async for event in graph.astream_events(
        {"messages": [HumanMessage(content="Check my sign-in activity")], "user_email": "alex.login@example.com"},
        config={"configurable": {"thread_id": "progress-batch"}}, version="v2",
    ):
        if event["event"] == "on_custom_event" and event["name"] == "tool_progress":
            tools_started.append(event["data"]["tool"])
    assert tools_started == ["get_user_account", "get_login_attempts"]


@pytest.fixture
async def troy_env(tmp_path, monkeypatch):
    crm_db = tmp_path / "crm.db"
    mem_db = tmp_path / "mem.db"
    ckpt_db = tmp_path / "ckpt.db"
    monkeypatch.setattr(settings, "crm_db_path", crm_db)
    monkeypatch.setattr(settings, "memory_db_path", mem_db)
    monkeypatch.setattr(settings, "checkpoint_db_path", ckpt_db)

    seed_crm_db(db_path=crm_db, reset=True)
    init_memory_db(db_path=mem_db)
    saver, conn = await create_async_checkpointer(db_path=ckpt_db)
    yield saver
    await conn.close()


async def test_customer_text_is_published_before_tools_and_approval(troy_env):
    turns = {"count": 0}

    def script(messages, tools):
        turns["count"] += 1
        name = "get_user_account" if turns["count"] == 1 else "unlock_account"
        args = {"email_or_id": "usr_001"} if turns["count"] == 1 else {"user_id": "usr_001", "reason": "Customer cannot sign in"}
        return AIMessage(content="", tool_calls=[{"id": str(turns["count"]), "name": name, "args": args}])

    graph = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script))
    config = {"configurable": {"thread_id": "explain-before-review"}}
    events = []
    async for event in graph.astream_events(
        {"messages": [HumanMessage(content="Please unlock my account")], "user_email": "alex.login@example.com"},
        config=config, version="v2",
    ):
        if event["event"] == "on_custom_event":
            events.append((event["name"], event["data"]))

    visible = [data for name, data in events if name == "agent_message"]
    assert visible[0]["content"].startswith("Hi! I'm Troy")
    assert "approval" in visible[-1]["content"]
    assert events[0][0] == "agent_message"
    assert next(data["tool"] for name, data in events if name == "tool_progress") == "get_user_account"
    assert not any(name == "tool_progress" and data["tool"] == "unlock_account" for name, data in events)
    snapshot = await graph.aget_state(config)
    assert snapshot.tasks[0].interrupts[0].value["tool_name"] == "unlock_account"
    saved = {message.id: message.content for message in snapshot.values["messages"] if message.type == "ai"}
    assert all(saved[message["id"]] == message["content"] for message in visible)


async def test_dynamic_tool_discovery_and_low_risk_auto_execution(troy_env):
    """Scenario 2 (Forgot password): search_tools -> get_user_account -> send_password_reset (no interrupt)."""
    step = {"n": 0}

    def script(messages, bound_tools):
        step["n"] += 1
        if step["n"] == 1:
            assert bound_tools == ["search_tools"]
            return AIMessage(
                content="",
                tool_calls=[{"id": "tc_1", "name": "search_tools", "args": {"query": "password reset user account"}}],
            )
        if step["n"] == 2:
            assert "send_password_reset" in bound_tools
            assert "get_user_account" in bound_tools
            return AIMessage(
                content="",
                tool_calls=[{"id": "tc_2", "name": "send_password_reset", "args": {"email": "beth.forgot@example.com"}}],
            )
        return AIMessage(content="I have sent a password reset link to beth.forgot@example.com.")

    graph = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script))
    config = {"configurable": {"thread_id": "t-forgot-1"}}

    await graph.ainvoke(
        {"messages": [HumanMessage(content="I forgot my password")], "user_email": "beth.forgot@example.com"},
        config=config,
    )
    snap = await graph.aget_state(config)
    assert not any(getattr(t, "interrupts", None) for t in snap.tasks)
    assert "send_password_reset" in snap.values["active_tools"]
    assert "password reset link" in snap.values["messages"][-1].content.lower()

    # Cross-session memory should be persisted
    memories = get_customer_memories("beth.forgot@example.com")
    assert len(memories) == 1


async def test_high_risk_hitl_interrupt_approve_and_reject(troy_env):
    """Scenario 7 (Unauthorized access): high-risk lock_and_revoke_sessions pauses for HITL and resumes."""
    step = {"n": 0}

    def script(messages, bound_tools):
        step["n"] += 1
        if step["n"] == 1:
            return AIMessage(
                content="",
                tool_calls=[{"id": "tc_1", "name": "search_tools", "args": {"query": "unauthorized sessions lock"}}],
            )
        if step["n"] == 2:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "tc_2",
                        "name": "lock_and_revoke_sessions",
                        "args": {"user_id": "usr_007", "reason": "Suspicious Tor exit session"},
                    }
                ],
            )
        return AIMessage(content="Security lockdown complete: 2 sessions revoked and account locked.")

    graph = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script))
    config = {"configurable": {"thread_id": "t-hack-1"}}

    await graph.ainvoke(
        {"messages": [HumanMessage(content="Someone hacked my account!")], "user_email": "george.hacked@example.com"},
        config=config,
    )
    snap = await graph.aget_state(config)
    assert snap.tasks and snap.tasks[0].interrupts
    intr = snap.tasks[0].interrupts[0].value
    assert intr["tool_name"] == "lock_and_revoke_sessions"
    assert intr["risk_tier"] == "high"

    # Approve the interrupt
    await graph.ainvoke(Command(resume={"approved": True, "note": "Confirmed anomalous IP"}), config=config)
    snap2 = await graph.aget_state(config)
    assert not any(getattr(t, "interrupts", None) for t in snap2.tasks)
    assert "2 sessions revoked" in snap2.values["messages"][-1].content

    logs = get_audit_logs(thread_id="t-hack-1")
    assert logs[0]["approval_status"] == "approved"
    assert logs[0]["operator_note"] == "Confirmed anomalous IP"


async def test_high_risk_hitl_rejection_and_cross_session_memory(troy_env):
    """Scenario 8 (Deletion) rejected by operator, plus cross-session memory check on new thread."""
    step = {"n": 0}

    def script(messages, bound_tools):
        step["n"] += 1
        if step["n"] == 1:
            return AIMessage(
                content="",
                tool_calls=[{"id": "tc_1", "name": "search_tools", "args": {"query": "account deletion"}}],
            )
        if step["n"] == 2:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "tc_2",
                        "name": "request_account_deletion",
                        "args": {"user_id": "usr_008", "reason": "Customer requested"},
                    }
                ],
            )
        return AIMessage(content="Deletion was rejected by the operator; your account remains active.")

    graph = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script))
    config1 = {"configurable": {"thread_id": "t-del-1"}}

    await graph.ainvoke(
        {"messages": [HumanMessage(content="Delete my account")], "user_email": "hannah.delete@example.com"},
        config=config1,
    )
    await graph.ainvoke(
        Command(resume={"approved": False, "note": "Need verbal confirmation"}),
        config=config1,
    )
    snap = await graph.aget_state(config1)
    assert "rejected by the operator" in snap.values["messages"][-1].content.lower()

    logs = get_audit_logs(thread_id="t-del-1")
    assert logs[0]["approval_status"] == "rejected"

    # New thread for same user should load the saved episodic memory
    captured_sys = {}

    def script_thread2(messages, bound_tools):
        captured_sys["system"] = messages[0].content
        return AIMessage(content="Welcome back! I see your previous deletion request was paused.")

    graph2 = build_troy_graph(checkpointer=troy_env, llm_factory=lambda: ScriptedLLM(script_thread2))
    config2 = {"configurable": {"thread_id": "t-del-2"}}
    await graph2.ainvoke(
        {"messages": [HumanMessage(content="Hi, checking on my account")], "user_email": "hannah.delete@example.com"},
        config=config2,
    )
    assert "Deletion was rejected by the operator" in captured_sys["system"]
