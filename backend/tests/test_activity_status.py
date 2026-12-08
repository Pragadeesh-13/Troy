import pytest
from langchain_core.messages import HumanMessage, ToolMessage

from app.main import _reasoning_status_from_event


@pytest.mark.parametrize("messages, expected", [
    ([HumanMessage(content="Hello")], "Thinking"),
    ([ToolMessage(content="{}", name="get_user_account", tool_call_id="read")], "Investigating"),
    ([ToolMessage(content="{}", name="unlock_account", tool_call_id="write")], "Thinking"),
    ([], "Thinking"),
])
def test_reasoning_status_matches_current_stage(messages, expected):
    assert _reasoning_status_from_event({"data": {"input": {"messages": messages}}}) == expected
