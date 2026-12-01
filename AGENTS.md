# AGENTS.md — Troy CRM Support Agent

This file guides AI coding agents working inside the **Troy** repository.

## Architecture Overview
Troy is a full-stack **Human-in-the-Loop (HITL)** CRM support agent built with:
- **Backend (`backend/`)**: FastAPI + LangGraph (`StateGraph` with SQLite checkpointer) + MCP Server (`50` tools across `10` support categories) + SQLite simulator (`simulator/`).
- **Frontend (`frontend/`)**: Next.js 16 App Router + Tailwind CSS + `react-markdown` + SSE streaming:
  - `/` — Customer Chat Workbench (shows a read-only **Pending Support Specialist Review** banner during HITL `interrupt()`, never client-side Approve/Reject controls) + Runtime Inspector Drawer (`CRM`, `Domains`, `Memory`, `Audit`).
  - `/support` — Operator Support Desk (live active tickets, typing & thinking indicators, exclusive HITL approval/rejection console, human takeover reply).

## Directory Map
- `backend/app/main.py` — FastAPI routes (`/api/chat`, `/api/chat/stream`, `/api/approvals/{thread_id}/stream`, `/api/tickets`, `/api/metrics`, `/api/crm/records`).
- `backend/app/agent/graph.py` — LangGraph pipeline (`load_context` -> `agent` -> `tool_executor` -> `save_memory`).
- `backend/app/agent/classifier.py` — Optional Jev-style multi-label category router (`ENABLE_CLASSIFIER`).
- `backend/app/agent/suggestions.py` — Dynamic contextual quick-reply generator.
- `backend/app/agent/prompts.py` — `TROY_SYSTEM_PROMPT` (10 categories + read-before-write + HITL + closure rules).
- `backend/app/mcp_server/catalog.py` — `TOOL_CATALOG` metadata (`category`, `tags`, `risk_tier`: `"low" | "high"`, `risk_reason`).
- `backend/app/mcp_server/server.py` — MCP tool registrations (`@mcp.tool()`).
- `backend/app/mcp_server/tools_*.py` — Domain tool implementations (`account`, `billing`, `orders`, `subscriptions`, `tech`, `products`, `returns`, `complaints`, `security`, `feedback`).
- `backend/app/memory/store.py` — SQLite persistence for `customer_memories`, `audit_logs`, `support_tickets`, and `request_metrics`.

## Conventions for Adding New Tools or Domains
1. Implement pure/DB-backed functions in `backend/app/mcp_server/tools_<domain>.py`.
2. Register each tool with `@mcp.tool()` in `backend/app/mcp_server/server.py`.
3. Add `ToolMetadata` in `backend/app/mcp_server/catalog.py` with `risk_tier="high"` and a clear `risk_reason` for any state-changing/financial/security mutation.
4. Add unit tests in `backend/tests/` using isolated `tmp_path` SQLite DBs.

## Verification Commands
- **Backend tests**: `uv --directory backend run pytest -q` (or `cd backend && .venv/bin/pytest -q`)
- **Frontend production build**: `npm run build`
- **Dev servers**: `npm run dev` (or `npm run dev:backend` + `npm run dev:frontend`)
