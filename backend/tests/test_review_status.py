import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import HumanMessage, ToolMessage

from app.main import LIVE_REVIEWS, _build_chat_response, _completed_review


@pytest.mark.parametrize("result, expected", [
    ({"unlocked": True}, "completed"),
    ({"unlocked": False, "error": "User not found"}, "failed"),
    ({"executed": False, "rejected_by_operator": True}, "rejected"),
])
def test_review_uses_tool_outcome(result, expected):
    messages = [HumanMessage(content="Unlock my account"), ToolMessage(
        content=json.dumps(result), name="unlock_account", tool_call_id="unlock-1",
    )]
    review = _completed_review(messages)
    assert review["status"] == expected
    if expected == "completed":
        assert review["label"] == "Account unlocked"
    assert _completed_review([*messages, HumanMessage(content="Another issue")]) is None


def test_running_review_visible_while_checkpoint_still_interrupted(monkeypatch):
    monkeypatch.setattr("app.main.get_support_ticket", lambda _: None)
    pending = {"tool_name": "unlock_account"}
    snapshot = SimpleNamespace(values={"messages": []}, tasks=[
        SimpleNamespace(interrupts=[SimpleNamespace(value=pending)]),
    ])
    monkeypatch.setitem(LIVE_REVIEWS, "review-test", {
        "status": "running", "label": "Unlocking your account",
    })
    response = _build_chat_response("review-test", snapshot)
    assert response["review_state"]["label"] == "Unlocking your account"
    assert response["interrupt_payload"] == pending
