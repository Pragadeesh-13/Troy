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

---

## Dual-Model Routing Benchmark (Jev 2B + Gemma 4B)

Evaluated across 12 live end-to-end scenarios (all 10 categories + multi-intent + HITL):

| Metric | Baseline (`v1`) | Refined (`v2` — Constrained JSON + Prompt Fix) | Delta |
| :--- | :--- | :--- | :--- |
| **Clean Category Classification** | 4 / 11 (36%) | **11 / 12 (92%)** *(100% w/ fallback)* | **+56 pts** |
| **10-Category Prompt Explosions** | 5 / 11 (45%) | **0 / 12 (0%)** | Eliminated |
| **Redundant `search_tools` Calls** | 7 / 11 (64%) | **0 / 11** | Eliminated |
| **Average Turn Latency** | 18.91s | **12.97s** | **-31.4%** |

> **Hardware Note:** All local dual-model benchmarks and demo recordings were run on an **AMD Radeon RX 6700**, so turn latency reflects local consumer GPU inference. Better hardware or hosted inference endpoints will deliver significantly faster performance.

---

## Quickstart

### 1. Configure Environment
```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your OpenAI / OpenRouter / Ollama / LM Studio / Unsloth Studio endpoint
```

### 2. Run with Docker (recommended)

Install and start Docker Desktop (or Docker Engine with the Compose plugin on Linux), then run from the repository root:

```bash
docker compose up --build -d
```

This starts both services in development mode, waits for the backend to be healthy before starting the frontend, and restarts them automatically when Docker restarts. No local Node.js or Python installation is needed. Frontend edits appear automatically through Next.js Fast Refresh, and backend Python edits restart the API automatically.

If your LLM runs on this computer, update `backend/.env` to use `host.docker.internal` instead of `localhost` or `127.0.0.1` (for example, `LLM_BASE_URL=http://host.docker.internal:11434/v1`). Do the same for `CLASSIFIER_BASE_URL` when applicable. Hosted providers and endpoints on another machine keep their existing URLs. Your LLM provider still needs to be running separately.

- **Customer Workbench:** `http://localhost:3000`
- **Support Desk:** `http://localhost:3000/support`
- **Backend API & Metrics:** `http://localhost:8000/health`, `http://localhost:8000/api/metrics`

```bash
docker compose logs -f        # View both services' logs
docker compose stop           # Stop both services
docker compose up -d          # Start them again
docker compose down           # Remove containers; keep SQLite data
docker compose up --build -d --renew-anon-volumes  # Rebuild after dependency changes
```

SQLite databases remain in `backend/data` on your computer, including any existing CRM data, memory, and checkpoints. Compose sets all database paths to that mounted directory. Keep `backend/.env` private; it is loaded at runtime and excluded from the images. After changing backend environment settings, run `docker compose up -d` to recreate the backend with the new settings.

The default setup is for local use and binds ports 3000 and 8000 to this computer. Stop any existing Troy dev servers before starting Docker so those ports are available. `compose.override.yaml` automatically enables development servers and mounts source files; edit and save to see changes without rebuilding or refreshing. Frontend dependencies and build cache stay in Docker volumes, separate from host files.

To run the optimized production build instead (without hot reload), omit the development override:

```bash
docker compose -f compose.yaml up --build -d
```

The frontend API URL is configured at runtime for development in `compose.override.yaml` and at build time for production in `compose.yaml`.

### Alternative: Run without Docker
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


## Demo logins and customer database

Credentials are documented here only; login screens never display or prefill them.
These are local demonstration accounts. The portal login is separate from simulated
CRM account status, so locked personas can sign in to ask for help.

| Portal | URL | Email | Password |
|---|---|---|---|
| Customer | http://localhost:3000/login | Any customer email below | `TroyCustomer!2026` |
| Support | http://localhost:3000/support/login | `support@troy.local` | `TroySupport!2026` |
| Administrator | http://localhost:3000/admin/login | `admin@troy.local` | `TroyAdmin!2026` |

| Customer | Email |
|---|---|
| Alex Mercer | `alex.login@example.com` |
| Beth Harmon | `beth.forgot@example.com` |
| Carlos Mendez | `carlos.otp@example.com` |
| Dana Scully | `dana.suspended@example.com` |
| Evan Wright | `evan.email@example.com` |
| Existing Account | `taken@example.com` |
| Fiona Gallagher | `fiona.2fa@example.com` |
| George Orwell | `george.hacked@example.com` |
| Hannah Abbott | `hannah.delete@example.com` |
| Ivan Drago | `ivan.hold@example.com` |
| Ian Malcolm | `ian.perms@example.com` |
| Claire Underwood | `claire.billing@example.com` |
| Marcus Vance | `marcus.orders@example.com` |
| Elena Rostova | `elena.sub@example.com` |
| Devon Brooks | `devon.tech@example.com` |
| Nina Patel | `nina.product@example.com` |
| Omar Farooq | `omar.returns@example.com` |
| Rachel Zane | `rachel.complaint@example.com` |
| Victor Stone | `victor.security@example.com` |
| Sophia Chen | `sophia.feedback@example.com` |

After administrator sign-in, open `/database` to search customers, inspect their
CRM records, and save name/phone changes directly to PostgreSQL. Support accounts
can use the Support Desk but cannot edit customers through the administrator API.
Customer requests are bound to their signed-in identity and owned conversations;
CRM tool access is restricted to their customer records.

Docker Compose now starts PostgreSQL automatically. CRM reads and writes use its
persistent `postgres_data` volume. The previous SQLite CRM database is retained on
disk but is not automatically imported; PostgreSQL starts with the demo seed data.
Conversation checkpoints, audit/memory data, and hashed login/session records remain
in `backend/data` (SQLite). Passwords are scrypt hashed. Authentication uses opaque bearer tokens stored in the
current tab's `sessionStorage`, with no authentication cookies. Refreshing the tab
preserves the login; closing the tab normally clears it. Server sessions have no
automatic expiry and sign-out revokes the token.

All three login pages offer **Sign in with demo account**. The customer page lets
you choose a seeded customer by name without displaying their password. Support
and administrator demo buttons sign in to their respective demo accounts.
`ENABLE_DEMO_LOGIN=false` disables these passwordless demo endpoints and buttons;
leave demo mode enabled only when intentionally offering public demo access.
Sign out before changing portal accounts.

Without Docker, set `DATABASE_URL` to a PostgreSQL connection URL to use the same
CRM backend. Leaving it empty preserves SQLite for isolated tool tests; authenticated customer API access requires PostgreSQL. On a deployed
system replace the demo account provisioning and configure HTTPS and real secrets.

## Configure models from the site

Sign in with any role and click **Model configuration** in the customer or support
header, or on the administrator database page. Configuration is shared across Troy;
changes made by any signed-in user apply globally. Enter the OpenAI-compatible API base URL, exact
model ID, optional API key, and temperature. Use **Test connection** to list models
from the server, then **Save configuration**. Listing a model confirms connectivity;
it does not verify tool-calling support. Keep your model server running separately.

For a server running on this computer, use `host.docker.internal` rather than
`localhost` in the API URL. An optional separate classifier can be configured in the
same form; it uses the same API key as the main model.

Saved settings override environment defaults, persist in the backend data volume,
and apply to new model calls without a restart. API keys are stored server-side in
the local runtime settings database and are never returned by the configuration API.
Leaving the API key field blank retains the saved key.

### Mobile and remote previews

The browser calls `/api/...` on the frontend's own address. Next.js proxies those
requests to `BACKEND_URL` (`http://backend:8000` in Docker), so a remote preview
only needs to expose frontend port 3000. The phone never calls `localhost:8000`.
For development without Docker, the proxy defaults to `http://127.0.0.1:8000`.
Leave `NEXT_PUBLIC_API_URL` empty to use this proxy; set it only when deliberately
using a separate publicly reachable API. Bearer tokens are forwarded by the proxy.
