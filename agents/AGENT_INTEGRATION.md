# AGENT_INTEGRATION.md — How to Integrate Troy Into Your App

> **For AI Coding Agents (Antigravity, Cursor, Claude Code, Codex):**  
> Follow this blueprint step-by-step to integrate **Troy** as a standalone AI Customer Support & Human-in-the-Loop (HITL) microservice for a host application.

---

## 1. Integration Architecture
Troy runs alongside your host app as a standalone service:
- **Troy Backend (FastAPI + LangGraph + MCP)**: port `8000`
- **Troy Frontend (Customer Chat `/` + Support Desk `/support`)**: port `3000`
- **Host App**: connects to Troy via **SSE Streaming API** (`/api/chat/stream`), **Support Desk** (`/support`), or an **iframe**, while Troy connects back to your host app's real database/APIs via **MCP Tool Adapters**.

---

## 2. Step-by-Step Integration Checklist

### Step 1: Configure LLM Provider & CORS (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and set:
1. **Primary LLM** (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`): works with any OpenAI-compatible endpoint (OpenAI, OpenRouter, Ollama, LM Studio, Unsloth Studio).
2. **Optional Fast Router** (`ENABLE_CLASSIFIER=false` for single-model setups, or `true` with a dedicated 2B classifier model).
3. **CORS** (`ALLOWED_ORIGINS`): include your host app's origin, e.g. `http://localhost:3000,https://app.yourdomain.com`.

### Step 2: Replace Simulator Tools with Host App Adapters
By default, Troy uses `backend/simulator/` (SQLite). To connect Troy to your real app:
1. Create a new module `backend/app/mcp_server/tools_host.py` (or replace functions in `tools_*.py`) that calls your host app's internal REST/GraphQL APIs or database using `httpx` / your DB client.
2. Register each tool in `backend/app/mcp_server/server.py` with `@mcp.tool()` and clear type annotations + docstrings.
3. Add matching `ToolMetadata` entries in `backend/app/mcp_server/catalog.py`:
   - Set `risk_tier="low"` for read-only lookups (`get_order`, `get_invoice`, `get_user`).
   - Set `risk_tier="high"` + `risk_reason="..."` for any mutation (`issue_refund`, `cancel_order`, `delete_account`, `unlock_user`). **High-risk tools automatically pause for human approval in `/support`.**
4. Update `TROY_SYSTEM_PROMPT` in `backend/app/agent/prompts.py` if you add custom domain categories.

### Step 3: Connect Your Host App Frontend
Choose one of two patterns:

#### Option A: Embed via SSE Streaming API (Recommended for custom UIs)
Send customer messages from your app's chat UI to Troy:
- **Stream chat**: `POST http://localhost:8000/api/chat/stream`
  ```json
  { "thread_id": "ticket-123", "message": "I was charged twice", "user_email": "user@example.com" }
  ```
  Handle SSE events:
  - `event: status` -> `{ "message": "Classifying request..." }`
  - `event: token` -> `{ "token": "..." }` (append to assistant bubble)
  - `event: done` -> full `ChatResponse` (`messages`, `interrupt_payload`, `suggestions`, `conversation_closed`). When `interrupt_payload` is non-null, render a read-only **Pending Support Specialist Review** notice in the customer UI (never expose `Approve`/`Reject` controls to customers) and let operators approve/reject in `/support`.
- **Typing indicator**: `POST /api/tickets/typing` with `{ "thread_id", "user_email", "is_typing": true|false }`.
- **Sync resolved/human-takeover updates**: Poll `GET /api/threads/{thread_id}` while an approval is pending or a ticket is active.

#### Option B: Embed Troy UI Directly
Point an `<iframe>` at `http://localhost:3000` for customers and give your support team `http://localhost:3000/support` for live ticket monitoring, human takeover replies, and HITL approvals.

### Step 4: Verify Integration
1. Run Troy's backend tests: `uv --directory backend run pytest -q` (or `cd backend && .venv/bin/pytest -q`)
2. Check health & metrics: `GET http://localhost:8000/health` and `GET http://localhost:8000/api/metrics`
3. Trigger a high-risk tool from the customer chat and verify it shows a read-only pending-review notice to the customer, appears under **Approvals** in `/support`, and resumes cleanly when approved by an operator.
