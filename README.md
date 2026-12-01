# Troy — Human-in-the-Loop (HITL) CRM Support Agent

**Troy** is a full-stack, open-source **AI Customer Support & Operations Agent** built with **LangGraph**, **Model Context Protocol (MCP)**, **FastAPI**, and **Next.js**. It handles **50 MCP tools across 10 CRM support categories**, streams responses over SSE, pauses high-risk mutations at a **Human-in-the-Loop (HITL)** approval gate, and includes a live **Support Desk (`/support`)** for operators to monitor active tickets, approve/reject actions, or take over conversations.

> **Using an AI coding agent to integrate Troy into your own app?**  
> Point your agent at [`AGENT_INTEGRATION.md`](./AGENT_INTEGRATION.md) (and [`AGENTS.md`](./AGENTS.md) for Troy internals).

---

## Live Execution Demo

![Troy Full Execution Preview](docs/media/troy-full-execution.gif)

<video src="https://github.com/Pragadeesh-13/Troy/raw/master/docs/media/troy-full-execution.mp4" controls muted playsinline width="100%"></video>

> **HD Full-Speed Video:** [Watch `troy-full-execution.mp4` on GitHub](https://github.com/Pragadeesh-13/Troy/blob/master/docs/media/troy-full-execution.mp4)

### 1. Customer Workbench (`/`)
![Customer Home](docs/media/01-customer-home.png)

### 2. Switch Customer Persona (`Switch User`)
![Switch User](docs/media/02-switch-user.png)

### 3. Live Investigation Indicator (No Raw Tool Clutter in Customer View)
![Troy Investigating](docs/media/03-troy-investigating.png)

### 4. Markdown Summary & Dynamic Contextual Quick-Reply Bubbles
![Dynamic Quick Replies](docs/media/04-troy-reply-dynamic-bubbles.png)

### 5. Pending Support Specialist Review (HITL Gate in Customer View)
![Customer HITL Pending](docs/media/05-customer-hitl-pending.png)

### 6. Support Desk (`/support`) — Active Tickets, Tool Logs & Operator Approval
![Support Desk Approval](docs/media/06-support-desk-approval.png)

### 7. Support Desk — Live Post-Approval Thinking & Streaming
![Support Desk Thinking](docs/media/07-support-desk-thinking-stream.png)

### 8. Support Desk — Streaming Resolution & Ticket Closure
![Support Desk Resolved](docs/media/08-support-desk-resolved.png)

### 9. Customer View — Synced Resolution & Conversation Ended Banner
![Customer Resolved](docs/media/09-customer-resolved-view.png)

### 10. Runtime Inspector (`CRM`, `Domains`, `Memory`, `Audit`)
![Runtime Inspector](docs/media/10-runtime-inspector.png)

---

## Architecture

```mermaid
flowchart LR
    Customer["Customer UI (/)<br/>SSE Stream + Markdown"] -->|POST /api/chat/stream| API["FastAPI Backend"]
    Support["Support Desk (/support)<br/>Live Tickets + HITL + Takeover"] -->|POST /api/approvals/:id/stream| API

    subgraph Graph["LangGraph StateGraph (SQLite Checkpointer)"]
        Load["load_context<br/>Memory + Optional Jev 2B Router"] --> Agent["agent_node<br/>Primary LLM (OpenAI-Compatible)"]
        Agent --> Tools["tool_executor<br/>Low-Risk Auto / High-Risk interrupt()"]
        Tools --> Agent
        Agent --> Save["save_memory + request_metrics"]
    end

    API --> Graph
    Tools --> MCP["MCP Server (50 Tools / 10 Categories)"]
    MCP --> DB["CRM SQLite Simulator / Host App Adapter"]
```

### Key Capabilities
- **10 Support Categories (50 MCP Tools):**
  1. `account_auth` (Login, password reset, OTP, unlock, 2FA, RBAC, deletion)
  2. `billing_payments` (Duplicate charges, refunds, tax/coupons, invoices, disputes)
  3. `orders_delivery` (Tracking, address updates, cancellations, replacements)
  4. `subscription_management` (Plan changes, renewals, trials, license activation)
  5. `technical_support` (Diagnostics, data resync, engineering escalations)
  6. `product_enquiries` (Catalog search, comparisons, bulk/demo requests)
  7. `returns_warranty` (Eligibility, warranty repairs, pickups, refund disputes)
  8. `customer_complaints` (Complaint logging, manager escalation, goodwill credit)
  9. `security_privacy` (Suspicious logins, phishing, GDPR data export/deletion)
  10. `feature_feedback` (Feature requests, integrations, UX/accessibility feedback)
- **Optional Dual-Model Routing:** Pair a fast 2B decision model (e.g. `Jev-Style-Qwen3.5-2B-Decision-GGUF`) for multi-label category pre-loading with a primary reasoning model (or run any single OpenAI-compatible model with `ENABLE_CLASSIFIER=false`).
- **LLMOps Metrics (`GET /api/metrics`):** Tracks total turns, average & p95 latency, average tool calls, `search_tools` fallback rate, HITL trigger rate, and per-category volume.

---

## Engineering Impact & Key Metrics

- **Dual-Model Latency & Tool-Routing Efficiency:** Reduced average end-to-end turn latency by **31.4%** (`18.91s` → `12.97s`) and eliminated **100%** of redundant `search_tools` fallback calls (`7/11` → `0/11`) across 12 live E2E scenarios by pairing a `2B` constrained-JSON router (`Jev-Style-Qwen3.5-2B-Decision-GGUF`) with a `4B` primary agent (`gemma-4-E4B-it-GGUF`) for dynamic per-turn MCP tool pre-loading.
- **Intent Classification & Prompt Control:** Improved clean multi-label category classification by **+56 percentage points** (`36%` → `92%`, `100%` with fallback) and eliminated **100%** of 10-category prompt explosions (`5/11` → `0/12`) by enforcing strict JSON-schema routing across **50 MCP tools in 10 CRM support domains**.
- **Deterministic HITL Safety & Auditability:** Enforced human-in-the-loop approval gating on **100%** of high-risk financial, security, and account mutations using LangGraph `interrupt()` checkpoints and persistent SQLite `audit_logs`, paired with live operator review and takeover in the `/support` Support Desk.
- **Real-Time Streaming & LLMOps Observability:** Delivered sub-second SSE token/status streaming (`/api/chat/stream`, `/api/approvals/{thread_id}/stream`) and live telemetry (`GET /api/metrics` for avg/p95 latency, tool-call volume, fallback rate, and HITL rate), verified by **18 automated backend tests** and a full Next.js 16 production build.

---

## Dual-Model Routing Benchmark (Jev 2B + Gemma 4B)

Evaluated across 12 live end-to-end scenarios (all 10 categories + multi-intent + HITL):

| Metric | Baseline (`v1`) | Refined (`v2` — Constrained JSON + Prompt Fix) | Delta |
| :--- | :--- | :--- | :--- |
| **Clean Category Classification** | 4 / 11 (36%) | **11 / 12 (92%)** *(100% w/ fallback)* | **+56 pts** |
| **10-Category Prompt Explosions** | 5 / 11 (45%) | **0 / 12 (0%)** | Eliminated |
| **Redundant `search_tools` Calls** | 7 / 11 (64%) | **0 / 11** | Eliminated |
| **Average Turn Latency** | 18.91s | **12.97s** | **-31.4%** |

> **Hardware Note:** All local dual-model benchmarks and demo recordings were run on an **AMD Radeon RX 6700** (`10 GB` VRAM), so turn latency reflects local consumer GPU inference. Better hardware or hosted inference endpoints will deliver significantly faster performance.

---

## Quickstart

### 1. Configure Environment
```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your OpenAI / OpenRouter / Ollama / LM Studio / Unsloth Studio endpoint
```

### 2. Install & Run
```bash
npm run install:all
npm run dev
```
- **Customer Workbench:** `http://localhost:3000`
- **Support Desk:** `http://localhost:3000/support`
- **Backend API & Metrics:** `http://localhost:8000/health`, `http://localhost:8000/api/metrics`

### 3. Verify
```bash
cd backend && .venv/bin/pytest -q
npm run build
```

---

## License
MIT — see [`LICENSE`](./LICENSE).
