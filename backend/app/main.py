import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from app.agent.graph import build_troy_graph
from app.config import settings
from app.memory.checkpointer import create_async_checkpointer
from app.memory.store import get_audit_logs, get_customer_memories, init_memory_db
from simulator.db import get_crm_conn, init_crm_db
from simulator.seed import seed_crm_db


class ChatRequest(BaseModel):
    thread_id: str
    message: str
    user_email: str = ""


class ApprovalRequest(BaseModel):
    approved: bool
    note: str = ""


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
        content = getattr(m, "content", "")
        tool_calls = getattr(m, "tool_calls", None)
        entry: dict[str, Any] = {"role": role, "content": content}
        if tool_calls:
            entry["tool_calls"] = tool_calls
        if hasattr(m, "name") and m.name:
            entry["name"] = m.name
        serialized.append(entry)
    return serialized


def _build_chat_response(thread_id: str, snapshot: Any) -> dict[str, Any]:
    values = getattr(snapshot, "values", {}) or {}
    messages = values.get("messages", [])
    interrupt_payload = _extract_interrupt(snapshot)

    reply = ""
    for m in reversed(messages):
        if getattr(m, "type", "") == "ai" and getattr(m, "content", ""):
            reply = str(m.content)
            break

    return {
        "thread_id": thread_id,
        "status": "interrupted" if interrupt_payload else "completed",
        "reply": reply,
        "interrupt_payload": interrupt_payload,
        "active_tools": values.get("active_tools", []),
        "trace": values.get("trace", []),
        "messages": _serialize_messages(messages),
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_data_dir()
    init_crm_db()
    init_memory_db()
    with get_crm_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        seed_crm_db(reset=True)

    checkpointer, conn = await create_async_checkpointer()
    app.state.ckpt_conn = conn
    app.state.troy_graph = build_troy_graph(checkpointer=checkpointer)
    try:
        yield
    finally:
        await conn.close()


app = FastAPI(title="Troy CRM Agent API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "agent": "Troy", "model": settings.llm_model}


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": req.thread_id}}
    try:
        await graph.ainvoke(
            {
                "messages": [HumanMessage(content=req.message)],
                "user_email": req.user_email,
            },
            config=config,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc

    snapshot = await graph.aget_state(config)
    return _build_chat_response(req.thread_id, snapshot)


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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Approval resume failed: {exc}") from exc

    updated = await graph.aget_state(config)
    return _build_chat_response(thread_id, updated)


@app.get("/api/threads/{thread_id}")
async def get_thread(thread_id: str) -> dict[str, Any]:
    graph = app.state.troy_graph
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    return _build_chat_response(thread_id, snapshot)


@app.get("/api/crm/users")
async def list_crm_users() -> dict[str, Any]:
    with get_crm_conn() as conn:
        users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id").fetchall()]
        for u in users:
            u["permissions"] = json.loads(u.pop("permissions_json", "[]"))
            u["mfa_enabled"] = bool(u["mfa_enabled"])
            u["deletion_hold"] = bool(u["deletion_hold"])
            u["login_attempts"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM login_attempts WHERE user_id = ? ORDER BY id DESC LIMIT 5",
                    (u["id"],),
                ).fetchall()
            ]
            u["otp_logs"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM otp_logs WHERE user_id = ? ORDER BY id DESC LIMIT 5",
                    (u["id"],),
                ).fetchall()
            ]
            u["sessions"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM sessions WHERE user_id = ? ORDER BY created_at DESC",
                    (u["id"],),
                ).fetchall()
            ]
    return {"users": users}


@app.get("/api/memory/{user_key}")
async def get_user_memory(user_key: str) -> dict[str, Any]:
    return {
        "user_key": user_key,
        "memories": get_customer_memories(user_key, limit=20),
        "audit_logs": get_audit_logs(user_key=user_key, limit=30),
    }


@app.get("/api/audit")
async def list_audit_logs(limit: int = 50) -> dict[str, Any]:
    return {"audit_logs": get_audit_logs(limit=limit)}


@app.post("/api/admin/reset-seed")
async def reset_and_seed() -> dict[str, Any]:
    result = seed_crm_db(reset=True)
    return {"status": "reset_and_seeded", **result}
