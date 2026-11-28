from typing import Annotated, Any, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


def merge_active_tools(existing: list[str] | None, new_items: list[str] | None) -> list[str]:
    """Merge newly discovered MCP tool names into state without duplicates."""
    seen: list[str] = list(existing or [])
    for item in new_items or []:
        if item not in seen:
            seen.append(item)
    return seen


def append_trace(existing: list[dict[str, Any]] | None, new_items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Append execution trace events for UI inspection."""
    return [*(existing or []), *(new_items or [])]


class TroyState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_email: str
    memory_context: list[dict[str, Any]]
    active_tools: Annotated[list[str], merge_active_tools]
    iterations: int
    trace: Annotated[list[dict[str, Any]], append_trace]
