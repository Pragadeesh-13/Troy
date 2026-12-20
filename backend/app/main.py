import asyncio
import json
import time
import anyio
from contextlib import asynccontextmanager
from functools import partial
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.agent.followup import (
    followup_manager,
    has_resolved_marker,
    is_customer_confirmation,
    pending_customer_action_from_messages,
    record_simulated_password_reset,
    strip_resolved_marker,
)
from app.agent.providers import message_text
from app.agent.graph import build_troy_graph
from app.agent.suggestions import generate_quick_replies
from app.config import settings
from app.crm_postgres import close_pools
from app.live import thread_feed
from app.mcp_server.catalog import TOOL_CATALOG
from app.memory.checkpointer import create_async_checkpointer
from app.memory.store import (
    clear_support_tickets,
    clear_ticket_thinking,
    close_support_ticket,
    delete_support_ticket,
    report_agent_message,
    get_memory_conn,
    get_audit_logs,
    get_customer_memories,
    get_metrics_summary,
    get_support_ticket,
    init_memory_db,
    list_support_tickets,
    record_request_metric,
    reset_stale_thinking_tickets,
    set_ticket_troy_paused,
    set_ticket_typing,
    upsert_support_ticket,
)
from simulator.db import get_crm_conn, init_crm_db
from simulator.seed import seed_crm_db


class ChatRequest(BaseModel):
    thread_id: str
    message: str
    user_email: str = ""


class ApprovalRequest(BaseModel):
    approved: bool
    note: str = ""


class TypingRequest(BaseModel):
    thread_id: str
    user_email: str = ""
    is_typing: bool = False


class SupportReplyRequest(BaseModel):
    message: str
    operator_name: str = "Support Agent"


def _lookup_customer_name(email: str) -> str:
    if not email:
        return ""
    with get_crm_conn() as conn:
        row = conn.execute("SELECT name FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
        return str(row["name"]) if row else ""


def _extract_interrupt(snapshot: Any) -> dict[str, Any] | None:
    tasks = getattr(snapshot, "tasks", None) or []
    for task in tasks:
        interrupts = getattr(task, "interrupts", None) or []
        if interrupts:
            val = interrupts[0].value
            return val if isinstance(val, dict) else {"payload": val}
    return None


def _serialize_messages(messages: list[Any]) -> list[dict[str, Any]]:
    serialized: list[dict[str, Any]] = []
    for m in messages:
        role = getattr(m, "type", "unknown")
        content = message_text(getattr(m, "content", ""))
        if role == "ai":
            content = strip_resolved_marker(content)
        tool_calls = getattr(m, "tool_calls", None)
        entry: dict[str, Any] = {"role": role, "content": content}
        if getattr(m, "id", None):
            entry["id"] = m.id
        if tool_calls:
            entry["tool_calls"] = tool_calls
        if hasattr(m, "name") and m.name:
            entry["name"] = m.name
        serialized.append(entry)
    return serialized


_TICKET_UNSET = object()


def _build_chat_response(thread_id: str, snapshot: Any, ticket: Any = _TICKET_UNSET) -> dict[str, Any]:
    values = getattr(snapshot, "values", {}) or {}
    messages = values.get("messages", [])
    interrupt_payload = _extract_interrupt(snapshot)
    if ticket is _TICKET_UNSET:
        ticket = get_support_ticket(thread_id)
    ticket_status = ticket["status"] if ticket else "active"

    reply = ""
    for m in reversed(messages):
        if getattr(m, "type", "") == "ai" and getattr(m, "content", ""):
            reply = strip_resolved_marker(message_text(m.content))
            break

    serialized = _serialize_messages(messages)
    live_id = LIVE_MESSAGE_IDS.get(thread_id)
    live_text = LIVE_STREAMS.get(thread_id, "")
    if live_id and any(message.get("id") == live_id for message in serialized):
        live_text = ""
    return {
        "thread_id": thread_id,
        "status": "interrupted" if interrupt_payload else "completed",
        "reply": reply,
        "interrupt_payload": interrupt_payload,
        "active_tools": values.get("active_tools", []),
        "trace": values.get("trace", []),
        "messages": serialized,
        "conversation_closed": ticket_status in ("resolved", "closed") and not interrupt_payload,
        "ticket_status": ticket_status,
        "troy_paused": bool((ticket or {}).get("troy_paused", False)),
        "streaming_reply": live_text,
        "streaming_message_id": live_id,
        "streaming_status": LIVE_STATUSES.get(thread_id, ""),
        "streaming_active": thread_id in LIVE_STREAMS,
        "review_state": LIVE_REVIEWS.get(thread_id) or (None if interrupt_payload else _completed_review(messages)),
        "pending_customer_action": (
            None
            if ticket_status in ("resolved", "closed") or interrupt_payload
            else pending_customer_action_from_messages(messages, followup_manager.completed_actions_for(thread_id))
        ),
    }


LIVE_STREAMS: dict[str, str] = {}
LIVE_MESSAGE_IDS: dict[str, str] = {}
LIVE_STATUSES: dict[str, str] = {}
LIVE_REVIEWS: dict[str, dict[str, str]] = {}


async def _build_chat_response_async(thread_id: str, snapshot: Any) -> dict[str, Any]:
    ticket = await anyio.to_thread.run_sync(get_support_ticket, thread_id)
    return _build_chat_response(thread_id, snapshot, ticket=ticket)


def _completed_review(messages: list[Any]) -> dict[str, str] | None:
    """Use actual tool results from this turn, never approval alone, as completion."""
    for message in reversed(messages):
        if getattr(message, "type", "") == "human":
            break
        name = getattr(message, "name", "")
        meta = TOOL_CATALOG.get(name)
        if getattr(message, "type", "") != "tool" or not meta or meta.risk_tier != "high":
            continue
        try:
            result = json.loads(message.content)
        except (ValueError, TypeError):
            continue
        if not isinstance(result, dict):
            continue
        if result.get("rejected_by_operator"):
            return {"status": "rejected", "label": "Action declined by support"}
        if result.get("error") or result.get("isError") or any(result.get(k) is False for k in ("success", "unlocked", "executed")):
            return {"status": "failed", "label": "Action could not be completed"}
        return {"status": "completed", "label": "Account unlocked" if name == "unlock_account" else "Approved action completed"}
    return None



def _sync_ticket_from_snapshot(
    thread_id: str,
    snapshot: Any,
    user_email: str = "",
    last_message: str = "",
    resolved: bool = False,
    customer_name: str = "",
) -> None:
    values = getattr(snapshot, "values", {}) or {}
    email = (values.get("user_email") or user_email or "").strip()
    if email and not customer_name:
        with get_crm_conn() as conn:
            row = conn.execute("SELECT name FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
            if row:
                customer_name = str(row["name"])

    active = values.get("active_tools") or []
    category = "general_support"
    for tool_name in reversed(active):
        meta = TOOL_CATALOG.get(tool_name)
        if meta:
            category = meta.category
            break

    messages = values.get("messages") or []
    visible_msg_count = sum(
        1
        for m in messages
        if (getattr(m, "type", "") == "human" and str(getattr(m, "content", "")).strip())
        or (getattr(m, "type", "") == "ai" and message_text(getattr(m, "content", "")).strip())
    )

    msg_preview = last_message
    if not msg_preview:
        for m in reversed(messages):
            if getattr(m, "type", "") == "human" and getattr(m, "content", ""):
                msg_preview = str(m.content)
                break

    interrupt_payload = _extract_interrupt(snapshot)
    if interrupt_payload:
        status = "awaiting_approval"
        pending_tool = interrupt_payload.get("tool_name")
        pending_args = interrupt_payload.get("args")
        pending_reason = interrupt_payload.get("risk_reason")
    else:
        status = "resolved" if resolved else "active"
        pending_tool = None
        pending_args = None
        pending_reason = None

    upsert_support_ticket(
        thread_id=thread_id,
        user_email=email,
        customer_name=customer_name,
        category=category,
        last_message=msg_preview,
        status=status,
        pending_tool=pending_tool,
        pending_args=pending_args,
        pending_risk_reason=pending_reason,
        message_count=visible_msg_count,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_data_dir()
    init_crm_db()
    init_memory_db()
    reset_stale_thinking_tickets()
    from app.model_config import load_model_config
    load_model_config()
    with get_crm_conn() as conn:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        txn_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    if user_count == 0 or txn_count == 0:
        seed_crm_db(reset=True)

    from app.auth import init_auth
    init_auth()
    checkpointer, conn = await create_async_checkpointer()
    app.state.ckpt_conn = conn
    app.state.troy_graph = build_troy_graph(checkpointer=checkpointer)
    followup_manager.start_watcher(lambda: app.state.troy_graph, _on_followup_update)
    try:
        yield
    finally:
        await followup_manager.shutdown()
        await conn.close()
        close_pools()


app = FastAPI(title="Troy CRM Agent API", version="0.1.0", lifespan=lifespan)

from app.auth import router as auth_router
from app.access import protect
app.include_router(auth_router)
from app.model_config import router as model_config_router
app.include_router(model_config_router)
app.middleware("http")(protect)

_cors_origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception):
    import logging
    from fastapi.responses import JSONResponse

    logging.exception("Unhandled error on %s %s", request.method, request.url.path)
    headers = {}
    origin = request.headers.get("origin")
    if origin and origin in _cors_origins:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Vary"] = "Origin"
    return JSONResponse(status_code=500, content={"detail": str(exc) or "Internal server error"}, headers=headers)


async def _on_followup_update(thread_id: str, last_msg: str, resolved: bool = False) -> None:
    graph = app.state.troy_graph
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    await anyio.to_thread.run_sync(
        partial(_sync_ticket_from_snapshot, thread_id, snapshot, last_message=last_msg, resolved=resolved)
    )
    thread_feed.publish(thread_id, "resync", {})


def _stream_error_detail(exc: Exception) -> str:
    detail = str(exc).strip()
    if isinstance(exc, TimeoutError) or "timeout" in detail.lower() or not detail:
        return "The model request timed out before finishing. Please retry in a moment."
    return detail


def _sync_after_customer_turn(
    thread_id: str,
    snapshot: Any,
    user_email: str,
    customer_message: str,
    graph: Any,
    customer_name: str = "",
) -> bool:
    """Sync ticket state, auto-close on customer confirmation, or start event/inactivity tracking."""
    values = getattr(snapshot, "values", {}) or {}
    messages = values.get("messages", [])
    interrupt_payload = _extract_interrupt(snapshot)
    completed_actions = followup_manager.completed_actions_for(thread_id)
    pending_action = pending_customer_action_from_messages(messages, completed_actions)
    prior_ai_reply = any(
        getattr(m, "type", "") == "ai" and message_text(getattr(m, "content", "")).strip()
        for m in messages[:-1]
    )
    latest_ai_text = ""
    for m in reversed(messages):
        if getattr(m, "type", "") == "human":
            break
        if getattr(m, "type", "") == "ai" and getattr(m, "content", ""):
            latest_ai_text = message_text(m.content)
            break
    awaiting_confirmation = followup_manager.is_awaiting_confirmation(thread_id, messages) or prior_ai_reply
    auto_resolved = bool(
        not interrupt_payload
        and (
            has_resolved_marker(latest_ai_text)
            or (awaiting_confirmation and is_customer_confirmation(customer_message))
        )
    )
    _sync_ticket_from_snapshot(
        thread_id,
        snapshot,
        user_email=user_email,
        last_message=customer_message,
        resolved=auto_resolved,
        customer_name=customer_name,
    )
    if auto_resolved or interrupt_payload:
        followup_manager.stop_tracking(thread_id)
    elif pending_action:
        followup_manager.track_thread(
            thread_id,
            user_email or str(values.get("user_email") or ""),
            pending_action["type"],
            graph,
            _on_followup_update,
        )
    elif followup_manager.get_tracked(thread_id):
        tracked = followup_manager.get_tracked(thread_id)
        assert tracked is not None
        followup_manager.track_thread(
            thread_id,
            user_email or tracked.user_email,
            tracked.action_type,
            graph,
            _on_followup_update,
        )
    return auto_resolved


def _record_turn_metric(thread_id: str, snapshot: Any, elapsed_ms: int) -> None:
    values = getattr(snapshot, "values", {}) or {}
    trace = values.get("trace") or []
    tool_calls = [tc for t in trace if t.get("node") == "agent" for tc in (t.get("tool_calls") or [])]
    used_fallback = "search_tools" in tool_calls
    hitl_triggered = _extract_interrupt(snapshot) is not None
    active = values.get("active_tools") or []
    category = "general_support"
    for tool_name in reversed(active):
        meta = TOOL_CATALOG.get(tool_name)
        if meta:
            category = meta.category
            break
    record_request_metric(
        thread_id=thread_id,
        category=category,
        total_ms=elapsed_ms,
        tool_calls_count=len(tool_calls),
        used_fallback=used_fallback,
        hitl_triggered=hitl_triggered,
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "agent": "Troy", "model": settings.llm_model}


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    t0 = time.monotonic()
    LIVE_REVIEWS.pop(req.thread_id, None)
    followup_manager.cancel_timer(req.thread_id)
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": req.thread_id}}
    existing_ticket = await anyio.to_thread.run_sync(get_support_ticket, req.thread_id)
    if existing_ticket and existing_ticket.get("troy_paused"):
        await graph.aupdate_state(
            config,
            {"messages": [HumanMessage(content=req.message)], "user_email": req.user_email},
        )
        snapshot = await graph.aget_state(config)
        await anyio.to_thread.run_sync(
            partial(
                _sync_ticket_from_snapshot,
                req.thread_id,
                snapshot,
                user_email=req.user_email,
                last_message=req.message,
                customer_name=str((existing_ticket or {}).get("customer_name") or ""),
            )
        )
        thread_feed.publish(req.thread_id, "resync", {})
        resp = await _build_chat_response_async(req.thread_id, snapshot)
        resp["suggestions"] = []
        return resp
    customer_name = await anyio.to_thread.run_sync(_lookup_customer_name, req.user_email)
    await anyio.to_thread.run_sync(
        partial(
            upsert_support_ticket,
            thread_id=req.thread_id,
            user_email=req.user_email,
            customer_name=customer_name,
            category="general_support",
            last_message=req.message,
            status="troy_thinking",
            is_typing=False,
        )
    )
    try:
        await graph.ainvoke(
            {
                "messages": [HumanMessage(content=req.message)],
                "user_email": req.user_email,
            },
            config=config,
        )
    except BaseException as exc:
        with anyio.CancelScope(shield=True):
            try:
                recovered = await graph.aget_state(config)
                await anyio.to_thread.run_sync(
                    partial(
                        _sync_ticket_from_snapshot,
                        req.thread_id,
                        recovered,
                        user_email=req.user_email,
                        last_message=req.message,
                        customer_name=customer_name,
                    )
                )
            except Exception:
                try:
                    await anyio.to_thread.run_sync(clear_ticket_thinking, req.thread_id)
                except Exception:
                    pass
        thread_feed.publish(req.thread_id, "resync", {})
        if isinstance(exc, Exception):
            raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc
        raise

    snapshot = await graph.aget_state(config)
    _sync_after_customer_turn(req.thread_id, snapshot, req.user_email, req.message, graph, customer_name=customer_name)
    await anyio.to_thread.run_sync(_record_turn_metric, req.thread_id, snapshot, int((time.monotonic() - t0) * 1000))
    thread_feed.publish(req.thread_id, "resync", {})
    resp = await _build_chat_response_async(req.thread_id, snapshot)
    if resp["status"] == "completed" and resp["reply"] and not resp["conversation_closed"]:
        resp["suggestions"] = await generate_quick_replies(req.message, resp["reply"])
    else:
        resp["suggestions"] = []
    return resp


TOOL_STATUS_LABELS: dict[str, str] = {
    "search_tools": "Reviewing your request",
    "get_user_account": "Retrieving account details",
    "get_login_attempts": "Reviewing recent sign-in activity",
    "get_otp_logs": "Checking verification code delivery",
    "check_email_availability": "Checking email availability",
    "get_2fa_status": "Reviewing two-factor authentication settings",
    "get_active_sessions": "Reviewing active sign-in sessions",
    "check_deletion_eligibility": "Checking account deletion eligibility",
    "get_user_permissions": "Reviewing account permissions",
    "send_password_reset": "Sending a password reset link",
    "resend_otp": "Resending your verification code",
    "unlock_account": "Unlocking your account",
    "update_user_email": "Updating your email address",
    "reset_2fa": "Resetting two-factor authentication",
    "lock_and_revoke_sessions": "Securing your account",
    "request_account_deletion": "Processing account deletion",
    "update_user_permissions": "Updating account permissions",
    "get_billing_transactions": "Checking your billing transactions",
    "get_invoice_details": "Checking invoice details",
    "generate_invoice": "Generating your invoice",
    "issue_refund": "Preparing your refund",
    "apply_billing_adjustment": "Applying billing adjustment",
    "open_payment_dispute": "Opening payment dispute",
    "get_user_orders": "Checking your orders",
    "track_shipment": "Tracking your shipment",
    "cancel_order": "Cancelling your order",
    "update_delivery_address": "Updating delivery address",
    "create_replacement_order": "Creating replacement order",
    "get_subscription_details": "Checking your subscription",
    "cancel_subscription": "Cancelling your subscription",
    "change_subscription_plan": "Updating subscription plan",
    "repair_subscription_access": "Repairing subscription access",
    "get_system_diagnostics": "Running system diagnostics",
    "trigger_data_resync": "Synchronizing your data",
    "create_engineering_ticket": "Escalating to engineering",
    "search_products": "Searching the product catalogue",
    "compare_products": "Comparing products",
    "schedule_product_demo": "Scheduling product demo",
    "get_return_warranty_records": "Checking return & warranty records",
    "initiate_return_or_warranty": "Processing return or warranty",
    "schedule_return_pickup": "Scheduling return pickup",
    "adjust_return_refund": "Adjusting return refund",
    "get_customer_complaints": "Reviewing complaint history",
    "log_customer_complaint": "Logging your complaint",
    "escalate_to_manager": "Escalating to a manager",
    "issue_goodwill_compensation": "Issuing goodwill compensation",
    "get_security_incidents": "Checking security logs",
    "report_security_incident": "Logging security incident",
    "process_privacy_request": "Processing privacy request",
    "get_feedback_requests": "Checking feedback history",
    "submit_feedback_request": "Submitting your feedback",
}


def _tool_status_from_event(ev: dict[str, Any]) -> str:
    state_input = (ev.get("data") or {}).get("input") or {}
    msgs = state_input.get("messages") if isinstance(state_input, dict) else None
    if msgs:
        last_msg = msgs[-1]
        tool_calls = getattr(last_msg, "tool_calls", None) or []
        if tool_calls:
            first_name = str(tool_calls[0].get("name", ""))
            if first_name in TOOL_STATUS_LABELS:
                return TOOL_STATUS_LABELS[first_name]
    return "Investigating issue"


def _reasoning_status_from_event(ev: dict[str, Any]) -> str:
    state_input = (ev.get("data") or {}).get("input") or {}
    messages = state_input.get("messages", []) if isinstance(state_input, dict) else []
    last = messages[-1] if messages else None
    if getattr(last, "type", "") == "tool" and str(getattr(last, "name", "")).startswith(("get_", "check_", "track_", "compare_")):
        return "Investigating"
    return "Thinking"


def _sse_event(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _sync_stream_step(thread_id: str) -> None:
    """Publish a checkpoint resync between LangGraph supersteps so Support Desk sees
    committed intermediate AI replies and completed tool rows while Troy is still running.
    """
    LIVE_STREAMS[thread_id] = ""
    LIVE_MESSAGE_IDS.pop(thread_id, None)
    thread_feed.publish(thread_id, "resync", {})


def _thread_event(thread_id: str, event: str, payload: dict[str, Any]) -> str:
    if event == "status":
        LIVE_STATUSES[thread_id] = payload.get("message", "")
    elif event == "token":
        message_id = payload.get("message_id")
        if LIVE_MESSAGE_IDS.get(thread_id) != message_id:
            LIVE_STREAMS[thread_id] = ""
            LIVE_MESSAGE_IDS[thread_id] = message_id
        LIVE_STREAMS[thread_id] = LIVE_STREAMS.get(thread_id, "") + payload.get("token", "")
    elif event in ("done", "error"):
        LIVE_MESSAGE_IDS.pop(thread_id, None)
        LIVE_STATUSES.pop(thread_id, None)
        LIVE_STREAMS.pop(thread_id, None)
    thread_feed.publish(thread_id, event, payload)
    return _sse_event(event, payload)


async def _finish_thread_stream(
    thread_id: str,
    graph: Any,
    config: dict,
    *,
    finalized: bool = False,
) -> None:
    interrupted = thread_id in LIVE_STREAMS
    LIVE_STREAMS.pop(thread_id, None)
    LIVE_MESSAGE_IDS.pop(thread_id, None)
    LIVE_STATUSES.pop(thread_id, None)
    if not finalized:
        # A disconnected or failed stream must not leave the support desk permanently busy.
        with anyio.CancelScope(shield=True):
            try:
                snapshot = await graph.aget_state(config)
                await anyio.to_thread.run_sync(_sync_ticket_from_snapshot, thread_id, snapshot)
            except Exception:
                # Best-effort fallback so a transient checkpoint/DB error never leaves the desk stuck.
                try:
                    await anyio.to_thread.run_sync(clear_ticket_thinking, thread_id)
                except Exception:
                    pass
        if interrupted and thread_id in LIVE_REVIEWS:
            LIVE_REVIEWS[thread_id] = {"status": "failed", "label": "Action interrupted. Please contact support"}
        # One trailing resync lets observers recover the recovered ticket/state; completed
        # streams already published their final snapshot with the "done" event.
        thread_feed.publish(thread_id, "resync", {})


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """Stream Troy's response tokens, tool progress, and final state over Server-Sent Events."""
    LIVE_REVIEWS.pop(req.thread_id, None)
    followup_manager.cancel_timer(req.thread_id)
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": req.thread_id}}
    existing_ticket = await anyio.to_thread.run_sync(get_support_ticket, req.thread_id)
    if existing_ticket and existing_ticket.get("troy_paused"):
        await graph.aupdate_state(
            config,
            {"messages": [HumanMessage(content=req.message)], "user_email": req.user_email},
        )
        snapshot = await graph.aget_state(config)
        await anyio.to_thread.run_sync(
            partial(
                _sync_ticket_from_snapshot,
                req.thread_id,
                snapshot,
                user_email=req.user_email,
                last_message=req.message,
                customer_name=str((existing_ticket or {}).get("customer_name") or ""),
            )
        )
        resp = await _build_chat_response_async(req.thread_id, snapshot)
        resp["suggestions"] = []

        async def paused_generator():
            yield _thread_event(req.thread_id, "done", resp)

        return StreamingResponse(
            paused_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    customer_name = (existing_ticket or {}).get("customer_name") or await anyio.to_thread.run_sync(_lookup_customer_name, req.user_email)

    async def event_generator():
        t0 = time.monotonic()
        finalized = False
        try:
            await anyio.to_thread.run_sync(
                partial(
                    upsert_support_ticket,
                    thread_id=req.thread_id,
                    user_email=req.user_email,
                    customer_name=customer_name,
                    category="general_support",
                    last_message=req.message,
                    status="troy_thinking",
                    is_typing=False,
                )
            )
            LIVE_STREAMS[req.thread_id] = ""
            yield _thread_event(req.thread_id, "status", {"message": "Classifying request" if settings.enable_classifier else "Thinking"})
            async for ev in graph.astream_events(
                {
                    "messages": [HumanMessage(content=req.message)],
                    "user_email": req.user_email,
                },
                config=config,
                version="v2",
            ):
                kind = ev.get("event")
                meta = ev.get("metadata") or {}
                node = meta.get("langgraph_node")
                ev_name = ev.get("name")

                if kind == "on_chain_start" and node == "agent" and ev_name == "agent":
                    # Previous superstep (customer prompt or completed tool results) is now checkpointed.
                    _sync_stream_step(req.thread_id)
                    yield _thread_event(req.thread_id, "status", {"message": _reasoning_status_from_event(ev)})
                elif kind == "on_chain_start" and node == "tool_executor" and ev_name == "tool_executor":
                    # Previous agent message (intro text + tool calls) is now checkpointed.
                    _sync_stream_step(req.thread_id)
                elif kind == "on_custom_event" and ev_name == "tool_progress":
                    tool = (ev.get("data") or {}).get("tool", "")
                    label = TOOL_STATUS_LABELS.get(tool, "Processing your request")
                    yield _thread_event(req.thread_id, "status", {"message": label})
                elif kind == "on_chat_model_stream" and node == "agent":
                    chunk = (ev.get("data") or {}).get("chunk")
                    text = message_text(getattr(chunk, "content", "")) if chunk is not None else ""
                    if isinstance(text, str) and text:
                        yield _thread_event(req.thread_id, "token", {"token": text, "message_id": getattr(chunk, "id", None) or ev.get("run_id")})

            LIVE_STREAMS.pop(req.thread_id, None)
            snapshot = await graph.aget_state(config)
            _sync_after_customer_turn(req.thread_id, snapshot, req.user_email, req.message, graph, customer_name=customer_name)
            await anyio.to_thread.run_sync(_record_turn_metric, req.thread_id, snapshot, int((time.monotonic() - t0) * 1000))
            resp = await _build_chat_response_async(req.thread_id, snapshot)
            if resp["status"] == "completed" and resp["reply"] and not resp["conversation_closed"]:
                resp["suggestions"] = await generate_quick_replies(req.message, resp["reply"])
            else:
                resp["suggestions"] = []
            finalized = True
            yield _thread_event(req.thread_id, "done", resp)
        except Exception as exc:
            LIVE_STREAMS.pop(req.thread_id, None)
            yield _thread_event(req.thread_id, "error", {"detail": str(exc)})
        finally:
            await _finish_thread_stream(req.thread_id, graph, config, finalized=finalized)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/approvals/{thread_id}")
async def resolve_approval(thread_id: str, req: ApprovalRequest) -> dict[str, Any]:
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    if not _extract_interrupt(snapshot):
        raise HTTPException(status_code=400, detail="Thread has no pending approval interrupt.")

    try:
        await graph.ainvoke(
            Command(resume={"approved": req.approved, "note": req.note}),
            config=config,
        )
    except BaseException as exc:
        with anyio.CancelScope(shield=True):
            try:
                recovered = await graph.aget_state(config)
                await anyio.to_thread.run_sync(partial(_sync_ticket_from_snapshot, thread_id, recovered, resolved=False))
                thread_feed.publish(thread_id, "resync", {})
            except Exception:
                pass
        if isinstance(exc, Exception):
            raise HTTPException(status_code=500, detail=f"Approval resume failed: {exc}") from exc
        raise

    updated = await graph.aget_state(config)
    updated_values = getattr(updated, "values", {}) or {}
    updated_msgs = updated_values.get("messages", [])
    latest_ai = next(
        (message_text(m.content) for m in reversed(updated_msgs) if getattr(m, "type", "") == "ai" and getattr(m, "content", "")),
        "",
    )
    llm_resolved = not _extract_interrupt(updated) and has_resolved_marker(latest_ai)
    await anyio.to_thread.run_sync(partial(_sync_ticket_from_snapshot, thread_id, updated, resolved=llm_resolved))
    if not llm_resolved and not _extract_interrupt(updated) and req.approved:
        review = _completed_review(updated_msgs)
        if review and review.get("status") == "completed":
            followup_manager.track_thread(
                thread_id,
                str(updated_values.get("user_email") or ""),
                "post_action_confirmation",
                graph,
                _on_followup_update,
                auto_resolve_on_silence=True,
            )
    thread_feed.publish(thread_id, "resync", {})
    return await _build_chat_response_async(thread_id, updated)


@app.post("/api/approvals/{thread_id}/stream")
async def resolve_approval_stream(thread_id: str, req: ApprovalRequest) -> StreamingResponse:
    """Stream Troy's post-approval execution and reply tokens over Server-Sent Events."""
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    if not _extract_interrupt(snapshot):
        raise HTTPException(status_code=400, detail="Thread has no pending approval interrupt.")

    pending = _extract_interrupt(snapshot) or {}
    action_label = TOOL_STATUS_LABELS.get(pending.get("tool_name", ""), "Carrying out approved action")

    async def event_generator():
        finalized = False
        try:
            LIVE_REVIEWS[thread_id] = {
                "status": "running",
                "label": action_label if req.approved else "Processing support decision",
            }
            existing_ticket = await anyio.to_thread.run_sync(get_support_ticket, thread_id)
            await anyio.to_thread.run_sync(
                partial(
                    upsert_support_ticket,
                    thread_id=thread_id,
                    user_email=(existing_ticket or {}).get("user_email", ""),
                    customer_name=(existing_ticket or {}).get("customer_name", ""),
                    category=(existing_ticket or {}).get("category", "general_support"),
                    last_message=(existing_ticket or {}).get("last_message", ""),
                    status="troy_thinking",
                    is_typing=False,
                )
            )
            # Push the "review running" state immediately instead of waiting for the next snapshot poll.
            thread_feed.publish(thread_id, "resync", {})
            LIVE_STREAMS[thread_id] = ""
            yield _thread_event(thread_id, "status", {"message": "Resuming action..."})
            async for ev in graph.astream_events(
                Command(resume={"approved": req.approved, "note": req.note}),
                config=config,
                version="v2",
            ):
                kind = ev.get("event")
                meta = ev.get("metadata") or {}
                node = meta.get("langgraph_node")
                ev_name = ev.get("name")
                if kind == "on_chain_start" and node == "agent" and ev_name == "agent":
                    _sync_stream_step(thread_id)
                    yield _thread_event(thread_id, "status", {"message": _reasoning_status_from_event(ev)})
                elif kind == "on_chain_start" and node == "tool_executor" and ev_name == "tool_executor":
                    _sync_stream_step(thread_id)
                elif kind == "on_custom_event" and ev_name == "tool_progress":
                    tool = (ev.get("data") or {}).get("tool", "")
                    label = TOOL_STATUS_LABELS.get(tool, "Processing your request")
                    yield _thread_event(thread_id, "status", {"message": label})
                elif kind == "on_chat_model_stream" and node == "agent":
                    chunk = (ev.get("data") or {}).get("chunk")
                    text = message_text(getattr(chunk, "content", "")) if chunk is not None else ""
                    if isinstance(text, str) and text:
                        yield _thread_event(thread_id, "token", {"token": text, "message_id": getattr(chunk, "id", None) or ev.get("run_id")})

            LIVE_STREAMS.pop(thread_id, None)
            updated = await graph.aget_state(config)
            updated_values = getattr(updated, "values", {}) or {}
            updated_msgs = updated_values.get("messages", [])
            latest_ai = next(
                (message_text(m.content) for m in reversed(updated_msgs) if getattr(m, "type", "") == "ai" and getattr(m, "content", "")),
                "",
            )
            llm_resolved = not _extract_interrupt(updated) and has_resolved_marker(latest_ai)
            await anyio.to_thread.run_sync(partial(_sync_ticket_from_snapshot, thread_id, updated, resolved=llm_resolved))
            if not llm_resolved and not _extract_interrupt(updated) and req.approved:
                review = _completed_review(updated_msgs)
                if review and review.get("status") == "completed":
                    followup_manager.track_thread(
                        thread_id,
                        str(updated_values.get("user_email") or (existing_ticket or {}).get("user_email") or ""),
                        "post_action_confirmation",
                        graph,
                        _on_followup_update,
                        auto_resolve_on_silence=True,
                    )
            LIVE_REVIEWS.pop(thread_id, None)
            resp = await _build_chat_response_async(thread_id, updated)
            resp["suggestions"] = []
            finalized = True
            yield _thread_event(thread_id, "done", resp)
        except Exception as exc:
            LIVE_STREAMS.pop(thread_id, None)
            LIVE_REVIEWS[thread_id] = {"status": "failed", "label": "Action interrupted. Please contact support"}
            yield _thread_event(thread_id, "error", {"detail": str(exc)})
        finally:
            await _finish_thread_stream(thread_id, graph, config, finalized=finalized)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/tickets")
def get_tickets(request: Request) -> dict[str, Any]:
    """List active and awaiting-approval support tickets engaged by Troy."""
    # Stale "troy_thinking" rows are repaired at startup and when a stream disconnects;
    # this read path must stay read-only so support-desk polling cannot write to the DB.
    tickets = list_support_tickets(limit=50)
    if request.state.user["role"] == "customer":
        tickets = [t for t in tickets if t["user_email"].lower() == request.state.user["email"].lower()]
    pending_count = sum(1 for t in tickets if t.get("status") == "awaiting_approval")
    return {"tickets": tickets, "pending_approvals": pending_count}


@app.post("/api/tickets/typing")
def update_ticket_typing(req: TypingRequest) -> dict[str, Any]:
    """Update live customer-is-typing indicator for a support ticket."""
    set_ticket_typing(
        thread_id=req.thread_id,
        user_email=req.user_email,
        customer_name=_lookup_customer_name(req.user_email) if req.is_typing else "",
        is_typing=req.is_typing,
    )
    return {"ok": True}


@app.post("/api/tickets/{thread_id}/reply")
async def support_reply(thread_id: str, req: SupportReplyRequest) -> dict[str, Any]:
    """Allow a human support operator to post a direct takeover reply into a thread."""
    text = req.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Reply message cannot be empty.")
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    formatted = f"**[{req.operator_name}]** {text}"
    await graph.aupdate_state(
        config,
        {"messages": [AIMessage(content=formatted, additional_kwargs={"human_operator": True})]},
    )
    updated = await graph.aget_state(config)
    await anyio.to_thread.run_sync(partial(_sync_ticket_from_snapshot, thread_id, updated, last_message=text))
    await anyio.to_thread.run_sync(set_ticket_troy_paused, thread_id, True)
    followup_manager.cancel_timer(thread_id)
    thread_feed.publish(thread_id, "resync", {})
    return await _build_chat_response_async(thread_id, updated)


class TroyModeRequest(BaseModel):
    paused: bool


async def _resume_troy_from_context(thread_id: str, user_email: str, last_customer_msg: str) -> None:
    """Run Troy on the latest updated conversation context right where the human specialist left off."""
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    t0 = time.monotonic()
    finalized = False
    try:
        LIVE_STREAMS[thread_id] = ""
        customer_name = await anyio.to_thread.run_sync(_lookup_customer_name, user_email)
        await anyio.to_thread.run_sync(
            partial(
                upsert_support_ticket,
                thread_id=thread_id,
                user_email=user_email,
                customer_name=customer_name,
                category="general_support",
                last_message=last_customer_msg,
                status="troy_thinking",
                is_typing=False,
            )
        )
        _thread_event(thread_id, "status", {"message": "Thinking"})
        async for ev in graph.astream_events(
            {"messages": [], "user_email": user_email},
            config=config,
            version="v2",
        ):
            kind = ev.get("event")
            meta = ev.get("metadata") or {}
            node = meta.get("langgraph_node")
            ev_name = ev.get("name")
            if kind == "on_chain_start" and node == "agent" and ev_name == "agent":
                _sync_stream_step(thread_id)
                _thread_event(thread_id, "status", {"message": _reasoning_status_from_event(ev)})
            elif kind == "on_chain_start" and node == "tool_executor" and ev_name == "tool_executor":
                _sync_stream_step(thread_id)
            elif kind == "on_custom_event" and ev_name == "tool_progress":
                tool = (ev.get("data") or {}).get("tool", "")
                label = TOOL_STATUS_LABELS.get(tool, "Processing your request")
                _thread_event(thread_id, "status", {"message": label})
            elif kind == "on_chat_model_stream" and node == "agent":
                chunk = (ev.get("data") or {}).get("chunk")
                text = message_text(getattr(chunk, "content", "")) if chunk is not None else ""
                if isinstance(text, str) and text:
                    _thread_event(thread_id, "token", {"token": text, "message_id": getattr(chunk, "id", None) or ev.get("run_id")})

        LIVE_STREAMS.pop(thread_id, None)
        snapshot = await graph.aget_state(config)
        _sync_after_customer_turn(thread_id, snapshot, user_email, last_customer_msg, graph)
        await anyio.to_thread.run_sync(_record_turn_metric, thread_id, snapshot, int((time.monotonic() - t0) * 1000))
        resp = await _build_chat_response_async(thread_id, snapshot)
        resp["suggestions"] = []
        finalized = True
        _thread_event(thread_id, "done", resp)
    except Exception as exc:
        LIVE_STREAMS.pop(thread_id, None)
        _thread_event(thread_id, "error", {"detail": str(exc)})
    finally:
        await _finish_thread_stream(thread_id, graph, config, finalized=finalized)


@app.post("/api/tickets/{thread_id}/troy-mode")
async def toggle_troy_mode(thread_id: str, body: TroyModeRequest, request: Request) -> dict[str, Any]:
    """Pause or resume Troy's automated responses on a ticket during human takeover."""
    if request.state.user["role"] not in ("support", "admin"):
        raise HTTPException(403, "Support access required.")
    if not await anyio.to_thread.run_sync(set_ticket_troy_paused, thread_id, body.paused):
        raise HTTPException(404, "Ticket not found.")
    resumed_turn = False
    if body.paused:
        followup_manager.cancel_timer(thread_id)
    else:
        graph = getattr(app.state, "troy_graph", None)
        if graph is not None and thread_id not in LIVE_STREAMS:
            snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
            values = getattr(snapshot, "values", {}) or {}
            messages = values.get("messages") or []
            if messages and not _extract_interrupt(snapshot):
                last_msg = messages[-1]
                is_human_last = getattr(last_msg, "type", "") == "human"
                is_operator_last = getattr(last_msg, "type", "") == "ai" and (
                    getattr(last_msg, "additional_kwargs", {}).get("human_operator")
                    or message_text(getattr(last_msg, "content", "")).startswith("**[")
                )
                if is_human_last or is_operator_last:
                    ticket = await anyio.to_thread.run_sync(get_support_ticket, thread_id) or {}
                    email = str(values.get("user_email") or ticket.get("user_email") or "")
                    last_customer_msg = ""
                    for m in reversed(messages):
                        if getattr(m, "type", "") == "human" and str(getattr(m, "content", "")).strip():
                            last_customer_msg = str(m.content)
                            break
                    asyncio.create_task(_resume_troy_from_context(thread_id, email, last_customer_msg))
                    resumed_turn = True
    thread_feed.publish(thread_id, "resync", {})
    return {"thread_id": thread_id, "troy_paused": body.paused, "resumed_turn": resumed_turn}


@app.post("/api/tickets/clear")
def clear_tickets() -> dict[str, Any]:
    """Clear all support tickets from the Support Desk queue."""
    deleted = clear_support_tickets()
    return {"cleared": deleted}


@app.delete("/api/tickets/{thread_id}")
async def delete_ticket(thread_id: str, request: Request) -> dict[str, Any]:
    if request.state.user["role"] not in ("support", "admin"):
        raise HTTPException(403, "Support access required.")
    if not await anyio.to_thread.run_sync(delete_support_ticket, thread_id):
        raise HTTPException(404, "Ticket not found.")
    return {"deleted": True}


@app.get("/api/threads/{thread_id}")
async def get_thread(thread_id: str) -> dict[str, Any]:
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    return await _build_chat_response_async(thread_id, snapshot)


class MessageReportRequest(BaseModel):
    message_index: int = Field(ge=0)
    message_content: str | None = Field(default=None, max_length=100000)
    reason: str = Field(min_length=1, max_length=1000)


@app.post("/api/threads/{thread_id}/reports")
async def report_message(thread_id: str, body: MessageReportRequest, request: Request) -> dict[str, Any]:
    reason = body.reason.strip()
    if not reason:
        raise HTTPException(422, "Enter a reason for this report.")
    snapshot = await app.state.troy_graph.aget_state({"configurable": {"thread_id": thread_id}})
    messages = (getattr(snapshot, "values", {}) or {}).get("messages", [])
    if body.message_index >= len(messages):
        raise HTTPException(404, "Reply not found.")
    message = messages[body.message_index]
    content = message_text(message.content)
    if getattr(message, "type", "") != "ai" or not content.strip():
        raise HTTPException(422, "Only agent replies can be reported.")
    if body.message_content is not None and body.message_content != content:
        raise HTTPException(409, "The reply changed. Refresh the conversation and try again.")
    report_id = await anyio.to_thread.run_sync(
        report_agent_message, thread_id, body.message_index, request.state.user["email"], content, reason
    )
    return {"id": report_id, "reported": True}


@app.get("/api/message-reports")
async def list_message_reports(request: Request) -> dict[str, Any]:
    if request.state.user["role"] not in ("support", "admin"):
        raise HTTPException(403, "Support access required.")
    reports = await anyio.to_thread.run_sync(_fetch_message_reports)
    return {"reports": reports}


def _fetch_message_reports() -> list[dict[str, Any]]:
    with get_memory_conn() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM message_reports ORDER BY created_at DESC LIMIT 100")]


@app.post("/api/tickets/{thread_id}/close")
async def close_ticket(thread_id: str, request: Request) -> dict[str, Any]:
    if request.state.user["role"] not in ("support", "admin"):
        raise HTTPException(403, "Support access required.")
    if not await anyio.to_thread.run_sync(get_support_ticket, thread_id):
        raise HTTPException(404, "Ticket not found.")
    snapshot = await app.state.troy_graph.aget_state({"configurable": {"thread_id": thread_id}})
    if thread_id in LIVE_STREAMS or _extract_interrupt(snapshot):
        raise HTTPException(409, "Wait for Troy to finish and approve or reject pending actions before closing this ticket.")
    await anyio.to_thread.run_sync(reset_stale_thinking_tickets, set(LIVE_STREAMS.keys()))
    if not await anyio.to_thread.run_sync(close_support_ticket, thread_id):
        raise HTTPException(409, "This ticket is still being processed. Try again once processing finishes.")
    followup_manager.stop_tracking(thread_id)
    thread_feed.publish(thread_id, "resync", {})
    return {"closed": True, "thread_id": thread_id}


class CustomerEventRequest(BaseModel):
    event_type: str = "password_reset_completed"


@app.post("/api/threads/{thread_id}/customer-event")
async def trigger_customer_event(thread_id: str, body: CustomerEventRequest, request: Request) -> dict[str, Any]:
    """Simulate or receive a CRM customer-action completion event (no LLM tool polling)."""
    ticket = await anyio.to_thread.run_sync(get_support_ticket, thread_id)
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    values = getattr(snapshot, "values", {}) or {}
    email = (
        (ticket or {}).get("user_email")
        or str(values.get("user_email") or "")
        or str(request.state.user.get("email") or "")
    ).strip()
    if not email:
        raise HTTPException(400, "No customer email associated with this conversation.")
    if body.event_type == "password_reset_completed":
        crm_res = await anyio.to_thread.run_sync(record_simulated_password_reset, email)
        if not crm_res.get("ok"):
            raise HTTPException(404, crm_res.get("error", "Customer not found in CRM."))
    await followup_manager.handle_crm_event(
        thread_id=thread_id,
        user_email=email,
        event_type=body.event_type,
        graph=graph,
        on_update=_on_followup_update,
    )
    updated = await graph.aget_state(config)
    return await _build_chat_response_async(thread_id, updated)


@app.get("/api/threads/{thread_id}/events")
async def observe_thread(thread_id: str) -> StreamingResponse:
    if not await anyio.to_thread.run_sync(get_support_ticket, thread_id):
        raise HTTPException(404, "Ticket not found.")
    async def events():
        queue = thread_feed.subscribe(thread_id)
        cursor = -1
        try:
            async def snapshot_event():
                nonlocal cursor
                # Capture the revision before awaiting so events published during the checkpoint
                # read are never skipped by a stale cursor advance.
                revision = thread_feed.revisions.get(thread_id, 0)
                snapshot = await app.state.troy_graph.aget_state({"configurable": {"thread_id": thread_id}})
                response = await _build_chat_response_async(thread_id, snapshot)
                cursor = max(cursor, revision)
                return _sse_event("snapshot", response)
            yield await snapshot_event()
            while True:
                try:
                    revision, event, payload = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if revision <= cursor:
                    continue
                cursor = revision
                if event in ("status", "token", "error"):
                    yield _sse_event(event, payload)
                # Only re-read the checkpoint when durable state may have changed. Status and
                # token events are forwarded live; polling them with full snapshots caused a
                # checkpoint + ticket query per event (and per idle second before this change).
                if event in ("resync", "done", "error"):
                    yield await snapshot_event()
        finally:
            thread_feed.unsubscribe(thread_id, queue)
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/crm/users")
def list_crm_users() -> dict[str, Any]:
    def latest_per_user(table: str, limit: int = 5) -> list[dict[str, Any]]:
        rows = conn.execute(
            f"""
            SELECT * FROM (
                SELECT {table}.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY id DESC) AS _rn
                FROM {table}
            ) ranked
            WHERE _rn <= ?
            ORDER BY user_id, id DESC
            """,
            (limit,),
        ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item.pop("_rn", None)
            result.append(item)
        return result
    with get_crm_conn() as conn:
        users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id").fetchall()]
        attempts = latest_per_user("login_attempts", limit=5)
        otps = latest_per_user("otp_logs", limit=5)
        sessions = [dict(r) for r in conn.execute("SELECT * FROM sessions ORDER BY user_id, created_at DESC").fetchall()]

    def group(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            grouped.setdefault(row["user_id"], []).append(row)
        return grouped

    attempts_by_user = group(attempts)
    otps_by_user = group(otps)
    sessions_by_user = group(sessions)
    for u in users:
        user_id = u["id"]
        u["permissions"] = json.loads(u.pop("permissions_json", "[]"))
        u["mfa_enabled"] = bool(u["mfa_enabled"])
        u["deletion_hold"] = bool(u["deletion_hold"])
        u["login_attempts"] = attempts_by_user.get(user_id, [])
        u["otp_logs"] = otps_by_user.get(user_id, [])
        u["sessions"] = sessions_by_user.get(user_id, [])
    return {"users": users}


@app.get("/api/crm/records")
def list_crm_domain_records() -> dict[str, Any]:
    """Return domain records across Categories 2-10 for the extended CRM Inspector."""
    with get_crm_conn() as conn:
        return {
            "transactions": [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY id").fetchall()],
            "orders": [dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY id").fetchall()],
            "subscriptions": [dict(r) for r in conn.execute("SELECT * FROM subscriptions ORDER BY id").fetchall()],
            "diagnostics": [dict(r) for r in conn.execute("SELECT * FROM system_diagnostics ORDER BY id").fetchall()],
            "products": [dict(r) for r in conn.execute("SELECT * FROM products ORDER BY id").fetchall()],
            "returns": [dict(r) for r in conn.execute("SELECT * FROM returns_warranty ORDER BY id").fetchall()],
            "complaints": [dict(r) for r in conn.execute("SELECT * FROM complaints ORDER BY id").fetchall()],
            "security": [dict(r) for r in conn.execute("SELECT * FROM security_incidents ORDER BY id").fetchall()],
            "feedback": [dict(r) for r in conn.execute("SELECT * FROM feedback_requests ORDER BY id").fetchall()],
        }


@app.get("/api/memory/{user_key}")
def get_user_memory(user_key: str) -> dict[str, Any]:
    return {
        "user_key": user_key,
        "memories": get_customer_memories(user_key, limit=20),
        "audit_logs": get_audit_logs(user_key=user_key, limit=30),
    }


@app.get("/api/audit")
def list_audit_logs(request: Request, limit: int = 50) -> dict[str, Any]:
    logs = get_audit_logs(limit=limit)
    if request.state.user["role"] == "customer":
        logs = [row for row in logs if row.get("user_key", "").lower() == request.state.user["email"].lower()]
    return {"audit_logs": logs}


@app.get("/api/metrics")
def get_metrics() -> dict[str, Any]:
    """Return aggregate LLMOps metrics (latency, tool calls, fallback rate, HITL rate)."""
    return get_metrics_summary()


@app.post("/api/admin/reset-seed")
def reset_and_seed() -> dict[str, Any]:
    result = seed_crm_db(reset=True)
    cleared_tickets = clear_support_tickets()
    return {"status": "reset_and_seeded", "cleared_tickets": cleared_tickets, **result}


class CustomerEdit(BaseModel):
    name: str
    phone: str | None = None


@app.patch("/api/database/customers/{customer_id}")
def edit_customer(customer_id: str, body: CustomerEdit):
    if not body.name.strip() or len(body.name) > 120 or (body.phone and len(body.phone) > 40):
        raise HTTPException(422, "Enter a valid name and phone number.")
    with get_crm_conn() as conn:
        if not conn.execute("SELECT id FROM users WHERE id=?", (customer_id,)).fetchone():
            raise HTTPException(404, "Customer not found.")
        conn.execute("UPDATE users SET name=?, phone=? WHERE id=?", (body.name.strip(), body.phone, customer_id))
    return {"ok": True}
