# Troy — Product Requirements & System Design Document

**Version:** 1.0 (Phase 1: Account & Authentication)  
**Agent Name:** Troy  
**Status:** Approved for Implementation  

---

## 1. Executive Summary

**Troy** is a single, extensible AI agent designed to handle Customer Relationship Management (CRM) support and operations. Rather than building a brittle multi-agent mesh or hardcoding static workflows, Troy uses a **single LangGraph execution loop** paired with **dynamic MCP tool discovery**, **3-layer persistent SQLite memory**, and **risk-tiered Human-in-the-Loop (HITL) approvals**.

Troy will be built and thoroughly tested **category by category**.  
**Phase 1** focuses exclusively on **Category 1: Account & Authentication**, covering 9 core support scenarios end-to-end against a deterministic, SQLite-backed CRM & Auth Simulator exposed via the Model Context Protocol (MCP).

---

## 2. Goals & Non-Goals (Phase 1)

### Goals
- **One Cohesive Agent:** A single LangGraph agent (`Troy`) that reasons, discovers tools, inspects memory, executes diagnostics, and pauses for human approval when required.
- **Dynamic Tool Selection:** Meta-tool discovery (`search_tools`) so Troy only loads relevant MCP tool schemas into its context window—keeping token usage low and tool-calling accuracy high for local models.
- **Risk-Tiered Human Approval:** Read/diagnostic actions auto-execute; high-impact or security-sensitive mutations pause via LangGraph `interrupt()` for explicit operator approval.
- **3-Layer Persistent Memory:** Thread/interrupt state (`SqliteSaver`), cross-session Customer & Episodic Memory, and an immutable Audit Log in SQLite.
- **Local-First LLM:** Powered first by your local **Bionic** model via an OpenAI-compatible API endpoint, configurable via `.env`.
- **Thorough Testability:** Deterministic `pytest` suite + a **Next.js Support Workbench UI** to test all 9 Account & Authentication scenarios interactively.

### Non-Goals (Phase 1)
- Connecting to live production CRM/Auth providers (HubSpot, Salesforce, Auth0) — deferred until Phase 1 simulator tests pass 100%; MCP adapter boundaries will make swapping backends clean later.
- Other CRM categories (Billing, Subscriptions, Order Management, etc.) — will be added sequentially in Phase 2+.

---

## 3. System Architecture

```mermaid
flowchart LR
    UI["Next.js Support Workbench UI"] <-->|REST / SSE| API["FastAPI Backend"]
    API <--> Agent["Troy (LangGraph Execution Loop)"]
    
    subgraph AgentCore["Troy Agent Core"]
        Loop["ReAct Loop + Dynamic Tool Binder"]
        Discover["Meta-Tool: search_tools"]
        HITL["Risk-Tiered HITL (interrupt)"]
    end
    
    Agent <--> AgentCore
    Agent <-->|Checkpoints & Memory| Mem["SQLite 3-Layer Memory"]
    Agent <-->|MCP Python SDK| MCP["CRM & Auth MCP Server"]
    MCP <--> SimDB["SQLite CRM & Auth Simulator"]
```

### Tech Stack
| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Agent Framework** | LangGraph + LangChain (Python) | Execution loop, dynamic tool binding, `SqliteSaver`, `interrupt()` HITL |
| **LLM** | Local Bionic Model (OpenAI-compatible) | Reasoning and tool calling via `langchain-openai` (`base_url`) |
| **Tool Protocol** | Official `mcp` Python SDK | Standardized tool discovery & execution over stdio/SSE |
| **Backend API** | FastAPI + Uvicorn | Chat, streaming execution trace, HITL approval resume, state inspection |
| **Persistence** | SQLite | CRM Simulator DB, LangGraph checkpoints, customer/episodic memory, audit log |
| **Frontend UI** | Next.js (App Router + Tailwind CSS) | Support Workbench: Chat, HITL cards, Live Trace, Memory & CRM Inspector |
| **Testing** | `pytest` + `pytest-asyncio` | Unit, MCP, memory, HITL, and 9-scenario end-to-end tests |

---

## 4. Core Agent Design

### 4.1 Execution Loop (LangGraph StateGraph)
Troy runs a bounded ReAct-style state machine:
1. **`load_context` Node:** Loads relevant customer profile & episodic memory from SQLite based on user identifier/email if present.
2. **`agent` Node:** Invokes the local Bionic LLM with the system prompt, conversation history, loaded memory context, `search_tools`, and any **dynamically loaded MCP tools** in `state.active_tools`.
3. **`tool_router` / `approval_gate` Node:**
   - If the LLM calls `search_tools`: executes discovery, appends matching MCP tool schemas to `state.active_tools`, and loops back to `agent`.
   - If the LLM calls a **LOW-risk** MCP tool: executes immediately via the MCP client, logs to the Audit Log, and loops back to `agent`.
   - If the LLM calls a **HIGH-risk** MCP tool: triggers `langgraph.types.interrupt(...)` with the tool name, arguments, and risk reason. Execution pauses cleanly until the human operator approves or rejects.
4. **`save_memory` Node:** Before finishing the turn, summarizes key incident facts/resolutions into the Customer & Episodic Memory Store.

**Guardrails:**
- `max_iterations` cap (default: `12` steps per turn) to prevent infinite loops.
- Graceful tool error handling: tool exceptions are returned as `ToolMessage` errors so Troy can self-correct or explain the issue.

---

### 4.2 Dynamic Tool Selection (Meta-Tool Discovery)
As CRM categories grow, binding dozens of tools upfront degrades local model accuracy. Troy uses **Meta-Tool Discovery**:
- **Always Bound:** `search_tools(query: str, category: str | None = None)`
- **How it works:**
  1. The MCP Server exposes a rich tool catalog with `name`, `description`, `category`, `tags`, and `risk_tier` (`low` | `high`).
  2. When Troy receives a request (e.g., *"I didn't get my OTP"*), it calls `search_tools(query="otp delivery resend", category="account_auth")`.
  3. `search_tools` performs keyword + tag matching against the MCP tool registry, returns the matching tool descriptions, and registers their JSON schemas into `state.active_tools`.
  4. On the very next `agent` step, LangGraph binds `search_tools` + `state.active_tools` to the LLM so Troy can call the discovered tools directly.

---

### 4.3 Risk-Tiered Human-in-the-Loop (HITL) Approval
Every MCP tool is tagged with a `risk_tier`:

| Risk Tier | Behavior | Examples |
| :--- | :--- | :--- |
| **`low` (Auto-Run)** | Executes immediately without pausing | Inspect user profile, check login logs, check OTP delivery status, verify 2FA state, check RBAC permissions, send password reset link, resend OTP |
| **`high` (Human Approval Required)** | Pauses via LangGraph `interrupt()` and surfaces an Approval Card in the UI | Unlock admin/fraud-suspended account, change user email, reset/disable 2FA, revoke all sessions & lock compromised account, delete account, modify user roles/permissions |

**Operator Actions on Interrupt:**
- **Approve:** Resumes graph and executes the exact tool call.
- **Reject (with optional reason):** Resumes graph with a `ToolMessage` stating the operator rejected the action and why, allowing Troy to inform the user or propose an alternative.

---

### 4.4 3-Layer Persistent Memory (SQLite)
1. **Layer 1 — Thread & Interrupt State (`SqliteSaver`):**
   - Stores full message history, `active_tools`, and pending `interrupt()` checkpoints keyed by `thread_id`. Enables pause/resume across server restarts.
2. **Layer 2 — Customer & Episodic Memory Store:**
   - Keyed by `user_id` / `email`.
   - Stores cross-session facts: past tickets, recurring issues (e.g., *"Had 3 OTP failures last week"*), preferred contact channel, and resolution summaries.
3. **Layer 3 — Immutable Audit Log:**
   - Records every MCP tool call, arguments, risk tier, approval decision (`auto` | `approved` | `rejected`), operator note, result, and timestamp.

---

## 5. Category 1 Scope: Account & Authentication (9 Sub-Intents)

All 9 scenarios are supported with dedicated diagnostic (`low`) and remediation (`low` or `high`) MCP tools:

| # | Sub-Intent | Diagnostic Tools (`low`) | Remediation Tools | Risk Tier |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Unable to log in** | `get_user_account`, `get_login_attempts` | `unlock_bruteforce_lock` (if temp lock) or escalate/reset | `low` / `high` |
| **2** | **Forgot password** | `get_user_account` | `send_password_reset` | `low` |
| **3** | **OTP not received** | `get_user_account`, `get_otp_logs` | `resend_otp` (checks rate limits & carrier blocks) | `low` |
| **4** | **Account locked or suspended** | `get_user_account`, `get_login_attempts` | `unlock_account` (requires reason & verification) | `high` |
| **5** | **Unable to change email address** | `get_user_account`, `check_email_availability` | `update_user_email` | `high` |
| **6** | **Two-factor authentication failure** | `get_user_account`, `get_2fa_status` | `reset_2fa` (invalidates old TOTP, issues recovery) | `high` |
| **7** | **Unauthorized account access** | `get_user_account`, `get_active_sessions`, `get_login_attempts` | `lock_and_revoke_sessions` (immediate security lockdown) | `high` |
| **8** | **Account deletion request** | `get_user_account`, `check_deletion_eligibility` | `request_account_deletion` (soft-delete + retention window) | `high` |
| **9** | **Incorrect user permissions** | `get_user_account`, `get_user_permissions` | `update_user_permissions` | `high` |

---

## 6. CRM & Auth Simulator (SQLite Schema & Seed Data)

### Core Tables
- `users`: `id`, `email`, `name`, `status` (`active`, `locked_bruteforce`, `suspended_fraud`, `pending_deletion`), `lock_reason`, `role` (`viewer`, `editor`, `admin`), `permissions_json`, `mfa_enabled`, `mfa_status` (`healthy`, `clock_drift`, `locked`), `phone`, `created_at`
- `login_attempts`: `id`, `user_id`, `ip_address`, `location`, `device`, `success`, `failure_reason`, `created_at`
- `otp_logs`: `id`, `user_id`, `channel` (`sms`, `email`), `status` (`delivered`, `carrier_blocked`, `rate_limited`, `expired`), `created_at`
- `sessions`: `id`, `user_id`, `ip_address`, `location`, `device`, `is_active`, `created_at`
- `customer_memories`: `id`, `user_id`, `summary`, `category`, `created_at`
- `audit_logs`: `id`, `thread_id`, `user_id`, `tool_name`, `args_json`, `risk_tier`, `approval_status`, `operator_note`, `result_json`, `created_at`

### Seeded Test Personas (9+ Realistic Edge Cases)
We will provide a deterministic `seed_db()` script with pre-configured users matching each of the 9 scenarios (e.g., a user with `carrier_blocked` OTPs, a user with suspicious foreign-IP active sessions, a user with `clock_drift` 2FA, a user with `viewer` role needing `editor`, etc.) plus a one-click **Reset & Re-seed** endpoint for repeatable testing.

---

## 7. FastAPI Backend Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/chat` | Send a user message (`thread_id`, `message`, `user_email`); returns response or `interrupted` state |
| `POST` | `/api/chat/stream` | SSE stream of live LangGraph node transitions, `search_tools` discoveries, tool calls, and interrupts |
| `POST` | `/api/approvals/{thread_id}` | Resume an interrupted thread with `{ "approved": true/false, "note": "..." }` |
| `GET` | `/api/threads/{thread_id}` | Fetch current conversation messages, active loaded tools, and pending interrupt |
| `GET` | `/api/crm/users` | Inspect all simulated CRM users, sessions, OTP logs, and login attempts |
| `GET` | `/api/memory/{user_id}` | Inspect cross-session Customer & Episodic Memory + Audit Log |
| `POST` | `/api/admin/reset-seed` | Reset and re-seed the SQLite simulator for clean test runs |

---

## 8. Next.js Support Workbench UI

A 3-panel testing & operator workbench:
1. **Left/Center — Chat & HITL Approval Panel:**
   - Quick-select dropdown to simulate any of the 9 seeded customer personas.
   - Streaming chat messages from Troy.
   - **Inline Approval Cards** whenever Troy hits a `HIGH`-risk tool: displays tool name, exact JSON arguments, risk reason, and **Approve** / **Reject (with note)** buttons.
2. **Top-Right — Live Execution & Dynamic Tools Inspector:**
   - Shows LangGraph node steps in real time (`load_context` -> `agent` -> `search_tools` -> `approval_gate`).
   - Lists which MCP tools are currently loaded in `state.active_tools`.
3. **Bottom-Right — Memory & CRM State Inspector:**
   - Tabs for **CRM User State** (live status, locks, 2FA, sessions, permissions), **Episodic Memory**, and **Audit Log**.
   - **Reset & Re-seed DB** button for rapid re-testing.

---

## 9. Testing & Verification Strategy

Both automated (`pytest`) and manual (Workbench UI) testing must pass before moving to Category 2:

1. **Unit Tests:**
   - `search_tools` ranking and dynamic schema loading.
   - Risk-tier classification (`low` vs `high`).
   - SQLite 3-layer memory read/write & audit logging.
2. **MCP Server Tests:**
   - Direct MCP client-server calls verifying all diagnostic and mutating tools against the SQLite simulator.
3. **LangGraph Integration & HITL Tests:**
   - Verify `low`-risk tools auto-execute without interruption.
   - Verify `high`-risk tools pause via `interrupt()`, persist checkpoint, and resume cleanly on both `approve` and `reject`.
   - Verify cross-session memory persists across different `thread_id`s for the same user.
4. **End-to-End 9-Scenario Suite:**
   - Scripted verification of all 9 Account & Authentication sub-intents against the seeded personas.

---

## 10. Proposed Project Structure

```text
Troy/
├── docs/
│   └── PRD_AND_DESIGN.md
├── backend/
│   ├── pyproject.toml
│   ├── .env.example
│   ├── app/
│   │   ├── config.py              # LLM (Bionic), DB paths, max_iterations
│   │   ├── main.py                # FastAPI app & routes
│   │   ├── agent/
│   │   │   ├── graph.py           # LangGraph StateGraph & execution loop
│   │   │   ├── state.py           # TroyState schema
│   │   │   ├── prompts.py         # System prompt & memory summarization
│   │   │   └── tool_discovery.py  # search_tools meta-tool & dynamic binder
│   │   ├── memory/
│   │   │   ├── store.py           # Customer/Episodic memory & Audit Log
│   │   │   └── checkpointer.py    # LangGraph SqliteSaver setup
│   │   └── mcp_server/
│   │       ├── server.py          # Official MCP Python SDK server
│   │       ├── catalog.py         # Tool metadata (category, tags, risk_tier)
│   │       └── tools_account.py   # Category 1: Account & Auth tools
│   ├── simulator/
│   │   ├── db.py                  # SQLite schema & connection helper
│   │   └── seed.py                # Deterministic 9-scenario personas
│   └── tests/
│       ├── test_simulator.py
│       ├── test_mcp_tools.py
│       ├── test_memory.py
│       └── test_agent_scenarios.py
└── frontend/                      # Next.js Support Workbench UI
    ├── package.json
    └── src/
        ├── app/
        └── components/
```
