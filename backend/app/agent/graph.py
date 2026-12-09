import json
from uuid import uuid4
from typing import Any, Callable
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.callbacks.manager import adispatch_custom_event
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agent.providers import get_vertex_llm, message_text
from app.agent.classifier import classify_categories, tools_for_categories
from app.agent.prompts import TROY_SYSTEM_PROMPT
from app.agent.state import TroyState
from app.agent.tool_discovery import build_openai_tool_definitions, search_tools
from app.config import settings
from app.mcp_server.catalog import TOOL_CATALOG
from app.mcp_server.server import call_mcp_tool, list_mcp_tools_schema
from app.memory.store import add_customer_memory, get_customer_memories, log_tool_audit


def get_default_llm() -> Any:
    """Create the configured chat model with streaming and tool-call support."""
    if settings.llm_provider == "vertex":
        return get_vertex_llm(streaming=True)
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        temperature=settings.llm_temperature,
        streaming=True,
    )


def build_troy_graph(
    checkpointer: Any,
    llm_factory: Callable[[], Any] | None = None,
    classifier_fn: Callable[[str], Any] | None = None,
):
    """Compile Troy's LangGraph StateGraph with Jev-style routing, dynamic tool discovery, HITL approval, and memory."""
    get_llm = llm_factory or get_default_llm

    async def load_context(state: TroyState) -> dict[str, Any]:
        user_email = (state.get("user_email") or "").strip()
        memories = get_customer_memories(user_email, limit=5) if user_email else []

        classified_cats: list[str] = []
        preloaded_tools: list[str] = []
        should_classify = classifier_fn is not None or (llm_factory is None and settings.enable_classifier)
        if should_classify:
            latest_user_text = ""
            for msg in reversed(state.get("messages") or []):
                if getattr(msg, "type", "") == "human" and getattr(msg, "content", ""):
                    latest_user_text = str(msg.content)
                    break
            if latest_user_text:
                if classifier_fn is not None:
                    classified_cats = await classifier_fn(latest_user_text)
                else:
                    classified_cats = await classify_categories(latest_user_text)
                preloaded_tools = tools_for_categories(classified_cats)

        result: dict[str, Any] = {
            "memory_context": memories,
            "iterations": 0,
            "trace": [
                {
                    "node": "load_context",
                    "user_email": user_email,
                    "memories_loaded": len(memories),
                    "classified_categories": classified_cats,
                    "preloaded_tools": preloaded_tools,
                }
            ],
        }
        if preloaded_tools:
            result["active_tools"] = preloaded_tools
        return result

    async def agent_node(state: TroyState, config: RunnableConfig) -> dict[str, Any]:
        iterations = state.get("iterations", 0)
        if iterations >= settings.max_iterations:
            return {
                "messages": [
                    AIMessage(
                        content="I reached the maximum execution steps for this turn. Please clarify or start a follow-up."
                    )
                ],
                "trace": [{"node": "agent", "status": "max_iterations_reached"}],
            }

        mcp_schemas = await list_mcp_tools_schema()
        active_tools = state.get("active_tools") or []
        tool_defs = build_openai_tool_definitions(active_tools, mcp_schemas)

        mem_lines = [
            f"- [{m['created_at']}] {m['summary']}"
            for m in (state.get("memory_context") or [])
        ]
        mem_block = (
            "\n\nCustomer Memory Context:\n" + "\n".join(mem_lines)
            if mem_lines
            else "\n\nCustomer Memory Context: None recorded yet."
        )
        user_block = (
            f"\nActive Customer Email: {state['user_email']}"
            if state.get("user_email")
            else ""
        )

        system_msg = SystemMessage(content=TROY_SYSTEM_PROMPT + user_block + mem_block)
        llm = get_llm().bind_tools(tool_defs)
        model_messages = [system_msg, *state["messages"]]
        last = state["messages"][-1] if state["messages"] else None
        if getattr(last, "type", "") == "ai" and (
            getattr(last, "additional_kwargs", {}).get("human_operator")
            or message_text(getattr(last, "content", "")).startswith("**[Support Agent]**")
        ):
            # Gemini otherwise treats a final assistant message as a prefill and
            # continues the specialist's wording instead of answering the user.
            # This controller instruction is transient, not a fabricated user turn.
            model_messages.append(HumanMessage(content="Internal handoff instruction: the specialist has returned this conversation to Troy. Give the customer the requested answer now, using the confirmed requirements above. Do not narrate a plan, repeat the catalogue, or greet again."))
        response = await llm.ainvoke(model_messages)

        # Persist and publish visible text before the executor can interrupt.
        # Some models return tool calls without any accompanying explanation.
        outgoing = []
        text = message_text(response.content)
        if not text and not any(
            getattr(message, "type", "") == "ai" and message_text(message.content)
            for message in state["messages"]
        ):
            outgoing.append(AIMessage(
                id=str(uuid4()),
                content="Hi! I'm Troy. I'll review your request and check the information needed to help.",
            ))
        requires_review = any(
            TOOL_CATALOG.get(call["name"]) is None
            or TOOL_CATALOG[call["name"]].risk_tier == "high"
            for call in (response.tool_calls or [])
            if call["name"] not in ("search_tools", "mark_issue_resolved")
        )
        if requires_review and "approv" not in text.lower():
            explanation = "Before I can make this change, a support specialist needs to review it. I'm sending the proposed action for approval."
            content = (
                [*response.content, {"type": "text", "text": f"\n\n{explanation}"}]
                if isinstance(response.content, list)
                else f"{text}\n\n{explanation}".strip()
            )
            response = response.model_copy(update={"content": content})
        if not response.id:
            response = response.model_copy(update={"id": str(uuid4())})
        outgoing.append(response)
        for message in outgoing:
            visible = message_text(message.content)
            if visible:
                await adispatch_custom_event("agent_message", {
                    "id": message.id, "role": "ai", "content": visible,
                }, config=config)

        return {
            "messages": outgoing,
            "iterations": iterations + 1,
            "trace": [
                {
                    "node": "agent",
                    "iteration": iterations + 1,
                    "active_tools": active_tools,
                    "tool_calls": [tc["name"] for tc in (getattr(response, "tool_calls", None) or [])],
                }
            ],
        }

    async def tool_executor(state: TroyState, config: RunnableConfig) -> dict[str, Any]:
        last_msg = state["messages"][-1]
        tool_calls = getattr(last_msg, "tool_calls", None) or []
        thread_id = config.get("configurable", {}).get("thread_id", "default")
        user_email = state.get("user_email") or None

        tool_messages: list[ToolMessage] = []
        newly_loaded: list[str] = []
        trace_events: list[dict[str, Any]] = []

        for tc in tool_calls:
            name = tc["name"]
            args = tc.get("args") or {}
            call_id = tc["id"]

            if name == "search_tools":
                await adispatch_custom_event("tool_progress", {"tool": name}, config=config)
                res = search_tools.invoke(args)
                loaded_names = [t["name"] for t in res.get("loaded_tools", [])]
                newly_loaded.extend(loaded_names)
                tool_messages.append(
                    ToolMessage(content=json.dumps(res), tool_call_id=call_id, name=name)
                )
                trace_events.append(
                    {"node": "tool_executor", "tool": "search_tools", "discovered": loaded_names}
                )
                continue

            if name == "mark_issue_resolved":
                await adispatch_custom_event("tool_progress", {"tool": name}, config=config)
                res = {"resolved": True, "summary": str(args.get("summary") or "Issue resolved.")}
                tool_messages.append(
                    ToolMessage(content=json.dumps(res), tool_call_id=call_id, name=name)
                )
                trace_events.append(
                    {"node": "tool_executor", "tool": "mark_issue_resolved", "summary": res["summary"]}
                )
                continue

            meta = TOOL_CATALOG.get(name)
            risk_tier = meta.risk_tier if meta else "high"
            risk_reason = meta.risk_reason if meta else "Unknown tool requires approval."

            if risk_tier == "high":
                decision = interrupt(
                    {
                        "type": "human_approval",
                        "tool_name": name,
                        "args": args,
                        "risk_tier": risk_tier,
                        "risk_reason": risk_reason,
                    }
                )
                approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
                note = decision.get("note", "") if isinstance(decision, dict) else ""

                if not approved:
                    rejection_payload = {
                        "executed": False,
                        "rejected_by_operator": True,
                        "operator_note": note or "Action rejected by human operator.",
                    }
                    log_tool_audit(
                        thread_id=thread_id,
                        tool_name=name,
                        args=args,
                        risk_tier=risk_tier,
                        approval_status="rejected",
                        result=rejection_payload,
                        user_key=user_email,
                        operator_note=note,
                    )
                    tool_messages.append(
                        ToolMessage(
                            content=json.dumps(rejection_payload),
                            tool_call_id=call_id,
                            name=name,
                        )
                    )
                    trace_events.append(
                        {"node": "approval_gate", "tool": name, "decision": "rejected", "note": note}
                    )
                    continue

                await adispatch_custom_event("tool_progress", {"tool": name}, config=config)
                result = await call_mcp_tool(name, args)
                result = {
                    **result,
                    "approval_status": "approved",
                    "action_status": "failed" if result.get("error") or result.get("isError") else "completed",
                }
                log_tool_audit(
                    thread_id=thread_id,
                    tool_name=name,
                    args=args,
                    risk_tier=risk_tier,
                    approval_status="approved",
                    result=result,
                    user_key=user_email,
                    operator_note=note,
                )
                tool_messages.append(
                    ToolMessage(content=json.dumps(result), tool_call_id=call_id, name=name)
                )
                trace_events.append(
                    {"node": "approval_gate", "tool": name, "decision": "approved", "note": note}
                )
            else:
                await adispatch_custom_event("tool_progress", {"tool": name}, config=config)
                result = await call_mcp_tool(name, args)
                log_tool_audit(
                    thread_id=thread_id,
                    tool_name=name,
                    args=args,
                    risk_tier=risk_tier,
                    approval_status="auto",
                    result=result,
                    user_key=user_email,
                )
                tool_messages.append(
                    ToolMessage(content=json.dumps(result), tool_call_id=call_id, name=name)
                )
                trace_events.append(
                    {"node": "tool_executor", "tool": name, "risk_tier": risk_tier, "decision": "auto"}
                )

        return {
            "messages": tool_messages,
            "active_tools": newly_loaded,
            "trace": trace_events,
        }

    async def save_memory(state: TroyState, config: RunnableConfig) -> dict[str, Any]:
        user_email = (state.get("user_email") or "").strip()
        if not user_email:
            return {"trace": [{"node": "save_memory", "saved": False}]}

        last_msg = state["messages"][-1]
        content = message_text(getattr(last_msg, "content", ""))
        if isinstance(content, str) and content.strip():
            thread_id = config.get("configurable", {}).get("thread_id", "default")
            summary = content.strip()[:280]
            active = state.get("active_tools") or []
            inferred_cat = "general_support"
            for tool_name in reversed(active):
                meta = TOOL_CATALOG.get(tool_name)
                if meta:
                    inferred_cat = meta.category
                    break
            add_customer_memory(
                user_key=user_email,
                summary=summary,
                category=inferred_cat,
                thread_id=thread_id,
            )
            return {"trace": [{"node": "save_memory", "saved": True}]}

        return {"trace": [{"node": "save_memory", "saved": False}]}

    def route_after_agent(state: TroyState) -> str:
        last_msg = state["messages"][-1]
        if getattr(last_msg, "tool_calls", None):
            return "tool_executor"
        return "save_memory"

    builder = StateGraph(TroyState)
    builder.add_node("load_context", load_context)
    builder.add_node("agent", agent_node)
    builder.add_node("tool_executor", tool_executor)
    builder.add_node("save_memory", save_memory)

    builder.add_edge(START, "load_context")
    builder.add_edge("load_context", "agent")
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tool_executor": "tool_executor", "save_memory": "save_memory"},
    )
    builder.add_edge("tool_executor", "agent")
    builder.add_edge("save_memory", END)

    return builder.compile(checkpointer=checkpointer)
