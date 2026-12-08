from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.config import settings
from app.main import delete_ticket
from app.memory.store import (
    clear_support_tickets, delete_support_ticket, get_support_ticket,
    init_memory_db, upsert_support_ticket,
)


def test_delete_only_requested_queue_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "memory_db_path", tmp_path / "tickets.db")
    init_memory_db()
    for thread in ("first", "second"):
        upsert_support_ticket(thread_id=thread, user_email="alex@example.com", customer_name="Alex", category="account_auth", last_message="Help", status="active")
    assert delete_support_ticket("first")
    assert get_support_ticket("first") is None
    assert get_support_ticket("second") is not None
    assert not delete_support_ticket("missing")
    assert clear_support_tickets() == 1
    assert get_support_ticket("second") is None


async def test_delete_route_requires_support(monkeypatch):
    calls = []
    monkeypatch.setattr("app.main.delete_support_ticket", lambda tid: calls.append(tid) or True)
    request = SimpleNamespace(state=SimpleNamespace(user={"role": "customer"}))
    with pytest.raises(HTTPException) as exc:
        await delete_ticket("first", request)
    assert exc.value.status_code == 403
    assert not calls
    request.state.user["role"] = "support"
    assert await delete_ticket("first", request) == {"deleted": True}
    assert calls == ["first"]
