from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage

from app.config import settings
from app.main import app, MessageReportRequest, report_message, list_message_reports
from app.memory.store import get_memory_conn


@pytest.fixture
def report_env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "reports.db")
    class Graph:
        async def aget_state(self, config):
            return SimpleNamespace(values={"messages": [HumanMessage(content="Help"), AIMessage(content="Try resetting your password.")]})
    monkeypatch.setattr(app.state, "troy_graph", Graph(), raising=False)
    return SimpleNamespace(state=SimpleNamespace(user={"email": "alex@example.com", "role": "customer"}))


async def test_reports_save_real_reply_and_deduplicate(report_env):
    body = MessageReportRequest(message_index=1, reason="Incorrect guidance")
    first = await report_message("thread-1", body, report_env)
    second = await report_message("thread-1", body, report_env)
    assert first == second
    with get_memory_conn() as conn:
        rows = conn.execute("SELECT * FROM message_reports").fetchall()
    assert len(rows) == 1
    assert rows[0]["message_content"] == "Try resetting your password."
    assert rows[0]["reporter_email"] == "alex@example.com"


@pytest.mark.parametrize("index, reason, expected", [(0, "Bad", 422), (9, "Bad", 404), (1, "   ", 422)])
async def test_invalid_reports_are_rejected(report_env, index, reason, expected):
    with pytest.raises(HTTPException) as exc:
        await report_message("thread-1", MessageReportRequest(message_index=index, reason=reason), report_env)
    assert exc.value.status_code == expected


async def test_only_staff_can_read_reports(report_env):
    with pytest.raises(HTTPException) as exc:
        await list_message_reports(report_env)
    assert exc.value.status_code == 403
    report_env.state.user["role"] = "support"
    assert await list_message_reports(report_env) == {"reports": []}


async def test_report_cannot_be_attached_to_a_different_reply(report_env):
    with pytest.raises(HTTPException) as exc:
        await report_message("thread-1", MessageReportRequest(message_index=1, reason="Incorrect", message_content="A different reply"), report_env)
    assert exc.value.status_code == 409


async def test_customer_cannot_report_another_customers_thread(report_env, monkeypatch):
    from fastapi import Request
    from app.access import protect
    monkeypatch.setattr(settings, "database_url", "postgresql://unused-in-this-test")
    monkeypatch.setattr("app.memory.store._use_postgres", lambda _: False)
    monkeypatch.setattr("app.access.current_user", lambda request: {"email": "alex@example.com", "role": "customer", "customer_id": "alex"})
    with get_memory_conn() as conn:
        conn.execute("CREATE TABLE auth_threads (thread_id TEXT PRIMARY KEY, customer_id TEXT)")
        conn.execute("INSERT INTO auth_threads VALUES ('other-thread', 'someone-else')")
    async def receive():
        return {"type": "http.request", "body": b'{"message_index":1,"reason":"Incorrect"}'}
    request = Request({"type": "http", "method": "POST", "path": "/api/threads/other-thread/reports", "headers": []}, receive)
    async def forbidden_next(request):
        pytest.fail("Request should have been blocked before reaching the report route")
    response = await protect(request, forbidden_next)
    assert response.status_code == 403
