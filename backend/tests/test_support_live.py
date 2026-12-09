import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage

from app.config import settings
from app.live import ThreadFeed
from app import main
from app.memory.store import close_support_ticket, get_support_ticket, init_memory_db, upsert_support_ticket


@pytest.fixture
def ticket_db(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "tickets.db")
    init_memory_db()


def add_ticket(thread="ticket", status="active"):
    upsert_support_ticket(thread_id=thread, user_email="alex@example.com", customer_name="Alex", category="account_auth", last_message="Help me sign in", status=status)


@pytest.mark.parametrize("status, allowed", [("active", True), ("resolved", True), ("closed", True), ("awaiting_approval", False), ("troy_thinking", False)])
def test_closure_preserves_ticket_details(ticket_db, status, allowed):
    add_ticket(status=status)
    assert close_support_ticket("ticket") is allowed
    ticket = get_support_ticket("ticket")
    assert ticket["status"] == ("closed" if allowed else status)
    assert ticket["last_message"] == "Help me sign in"
    assert ticket["user_email"] == "alex@example.com"
    assert not close_support_ticket("missing")


async def test_close_route_permissions_and_pending_actions(ticket_db, monkeypatch):
    add_ticket()
    snapshot = SimpleNamespace(values={"messages": []}, tasks=[])
    graph = SimpleNamespace(aget_state=AsyncMock(return_value=snapshot))
    monkeypatch.setattr(main.app.state, "troy_graph", graph, raising=False)
    request = SimpleNamespace(state=SimpleNamespace(user={"role": "customer"}))
    with pytest.raises(HTTPException) as error:
        await main.close_ticket("ticket", request)
    assert error.value.status_code == 403
    graph.aget_state.assert_not_called()
    request.state.user["role"] = "support"
    monkeypatch.setitem(main.LIVE_STREAMS, "ticket", "Working")
    with pytest.raises(HTTPException) as error:
        await main.close_ticket("ticket", request)
    assert error.value.status_code == 409
    main.LIVE_STREAMS.pop("ticket")
    snapshot.tasks = [SimpleNamespace(interrupts=[SimpleNamespace(value={"tool_name": "unlock_account"})])]
    with pytest.raises(HTTPException) as error:
        await main.close_ticket("ticket", request)
    assert error.value.status_code == 409
    snapshot.tasks = []
    assert await main.close_ticket("ticket", request) == {"closed": True, "thread_id": "ticket"}
    assert main._build_chat_response("ticket", snapshot)["conversation_closed"] is True


def test_live_reply_resets_between_model_messages_and_disappears_when_saved(monkeypatch):
    monkeypatch.setattr(main, "LIVE_STREAMS", {})
    monkeypatch.setattr(main, "LIVE_MESSAGE_IDS", {})
    monkeypatch.setattr(main, "LIVE_STATUSES", {})
    monkeypatch.setattr(main, "thread_feed", ThreadFeed())
    monkeypatch.setattr(main, "get_support_ticket", lambda _: None)
    main._thread_event("ticket", "token", {"message_id": "first", "token": "Checking account."})
    main._thread_event("ticket", "token", {"message_id": "second", "token": "Account "})
    main._thread_event("ticket", "token", {"message_id": "second", "token": "found."})
    # A completed-message event replaces streamed text rather than appending it.
    main._thread_event("ticket", "message", {"id": "second", "role": "ai", "content": "Account found. Awaiting approval."})
    snapshot = SimpleNamespace(values={"messages": [AIMessage(id="first", content="Checking account.")]}, tasks=[])
    response = main._build_chat_response("ticket", snapshot)
    assert response["streaming_reply"] == "Account found. Awaiting approval."
    snapshot.values["messages"].append(AIMessage(id="second", content="Account found. Awaiting approval."))
    response = main._build_chat_response("ticket", snapshot)
    assert response["streaming_reply"] == ""
    assert [message["id"] for message in response["messages"]] == ["first", "second"]
    main._thread_event("ticket", "done", {})
    assert not main._build_chat_response("ticket", snapshot)["streaming_active"]


async def test_observer_streams_tokens_and_reconnects_without_replay(ticket_db, monkeypatch):
    add_ticket()
    feed = ThreadFeed()
    monkeypatch.setattr(main, "thread_feed", feed)
    monkeypatch.setattr(main, "LIVE_STREAMS", {})
    monkeypatch.setattr(main, "LIVE_MESSAGE_IDS", {})
    monkeypatch.setattr(main, "LIVE_STATUSES", {})
    graph = SimpleNamespace(aget_state=AsyncMock(return_value=SimpleNamespace(values={"messages": []}, tasks=[])))
    monkeypatch.setattr(main.app.state, "troy_graph", graph, raising=False)
    response = await main.observe_thread("ticket")
    iterator = response.body_iterator
    assert "event: snapshot" in await anext(iterator)
    main._thread_event("ticket", "token", {"message_id": "reply", "token": "Hello"})
    event = await anext(iterator)
    assert "event: token" in event and '"token": "Hello"' in event
    main._thread_event("ticket", "message", {"id": "reply", "role": "ai", "content": "Hello there"})
    event = await anext(iterator)
    assert "event: message" in event and '"content": "Hello there"' in event
    await iterator.aclose()
    assert "ticket" not in feed.subscribers
    response = await main.observe_thread("ticket")
    iterator = response.body_iterator
    event = await anext(iterator)
    data = json.loads(event.split("data: ", 1)[1])
    assert data["streaming_reply"] == "Hello there"
    main._thread_event("ticket", "token", {"message_id": "reply", "token": " again"})
    assert '"token": " again"' in await anext(iterator)
    await iterator.aclose()


def test_slow_observer_gets_resync_instead_of_dropped_text():
    feed = ThreadFeed()
    slow = feed.subscribe("ticket")
    other = feed.subscribe("other")
    for _ in range(257):
        feed.publish("ticket", "token", {"token": "a"})
    assert slow.get_nowait()[1] == "resync"
    assert other.empty()


async def test_disconnected_source_clears_busy_state(monkeypatch):
    monkeypatch.setattr(main, "LIVE_STREAMS", {"ticket": "Partial reply"})
    monkeypatch.setattr(main, "LIVE_MESSAGE_IDS", {"ticket": "reply"})
    monkeypatch.setattr(main, "LIVE_STATUSES", {"ticket": "Thinking"})
    monkeypatch.setattr(main, "LIVE_REVIEWS", {})
    monkeypatch.setattr(main, "thread_feed", ThreadFeed())
    sync = []
    snapshot = SimpleNamespace(values={"messages": []}, tasks=[])
    graph = SimpleNamespace(aget_state=AsyncMock(return_value=snapshot))
    monkeypatch.setattr(main, "_sync_ticket_from_snapshot", lambda thread, state: sync.append((thread, state)))
    await main._finish_thread_stream("ticket", graph, {})
    assert not main.LIVE_STREAMS and not main.LIVE_MESSAGE_IDS and not main.LIVE_STATUSES
    assert sync == [("ticket", snapshot)]


async def test_troy_pause_resume_human_takeover(ticket_db, monkeypatch):
    add_ticket("takeover-1")
    messages = []
    snapshot = SimpleNamespace(values={"messages": messages, "user_email": "alex@example.com"}, tasks=[])

    async def fake_update(config, payload):
        messages.extend(payload.get("messages", []))

    graph = SimpleNamespace(
        aget_state=AsyncMock(return_value=snapshot),
        aupdate_state=AsyncMock(side_effect=fake_update),
        ainvoke=AsyncMock(),
    )
    monkeypatch.setattr(main.app.state, "troy_graph", graph, raising=False)
    support_req = SimpleNamespace(state=SimpleNamespace(user={"role": "support"}))
    customer_req = SimpleNamespace(state=SimpleNamespace(user={"role": "customer"}))

    with pytest.raises(HTTPException) as err:
        await main.toggle_troy_mode("takeover-1", main.TroyModeRequest(paused=True), customer_req)
    assert err.value.status_code == 403

    res = await main.toggle_troy_mode("takeover-1", main.TroyModeRequest(paused=True), support_req)
    assert res == {"thread_id": "takeover-1", "troy_paused": True, "resumed_turn": False}
    assert get_support_ticket("takeover-1")["troy_paused"] is True

    # Customer message while Troy is paused is saved without invoking the LLM graph.
    chat_res = await main.chat(main.ChatRequest(thread_id="takeover-1", message="Hello human!", user_email="alex@example.com"))
    graph.ainvoke.assert_not_called()
    assert chat_res["troy_paused"] is True
    assert len(messages) == 1

    resumed_calls = []
    async def fake_resume(tid, email, last_msg):
        resumed_calls.append((tid, email, last_msg))

    monkeypatch.setattr(main, "_resume_troy_from_context", fake_resume)
    res = await main.toggle_troy_mode("takeover-1", main.TroyModeRequest(paused=False), support_req)
    assert res == {"thread_id": "takeover-1", "troy_paused": False, "resumed_turn": True}
    assert get_support_ticket("takeover-1")["troy_paused"] is False
    import asyncio
    await asyncio.sleep(0)
    assert resumed_calls == [("takeover-1", "alex@example.com", "Hello human!")]
