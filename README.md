# Troy

Troy is an AI support agent and operator desk for CRM workflows. It streams customer replies, investigates with **50 MCP tools across 10 support domains**, and pauses actions marked high risk for a support specialist's decision. The included CRM simulator lets you try diagnosis, approvals, handoffs, and follow-ups with seeded accounts.

[Visual demo](#visual-demo) · [Evaluation](#evaluation) · [Architecture](#architecture) · [Quickstart](#quickstart) · [Try the workflows](#try-the-workflows) · [Configure a model](#configure-a-model) · [Development](#development)

## Visual demo

[![Troy full end-to-end demo: customer request, specialist approval, and resolution](docs/media/troy-full-execution.gif)](docs/media/troy-full-execution.mp4)

In this end-to-end walkthrough of the updated lavender frosted-glass UI, Troy diagnoses a locked account, pauses for human approval, a support specialist inspects the ticket details and tool calls before approving the unlock, and the customer confirms they can sign in again. [Watch the full MP4 walkthrough](docs/media/troy-full-execution.mp4).

### Step-by-step walkthrough GIFs

#### 1. Customer request to pending specialist review

The customer reports a locked account on the Customer Workbench. Troy greets once, checks account details, explains the proposed unlock, and pauses on **Pending Support Specialist Review**.

![Customer request through pending specialist review](docs/media/demo-part1-customer-pending.gif)

#### 2. Support Desk review, tool-call inspection, and approval

In the Support Desk, the specialist filters **Approvals**, selects the pending ticket, reviews the **Details** and **Conversation** tabs, expands the `Retrieved account details` tool call to inspect its output, and clicks **Approve**.

![Support specialist reviewing ticket details, inspecting tool calls, and approving unlock](docs/media/demo-part2-support-approval.gif)

#### 3. Customer unlock confirmation and resolution

Back on the Customer Workbench, Troy reports that the account is unlocked and active. Once the customer confirms they can sign in, Troy flags the ticket as resolved (`mark_issue_resolved`) and displays the green **Issue resolved — conversation ended.** banner.

![Customer receives unlock confirmation and resolves the ticket](docs/media/demo-part3-customer-resolved.gif)

### Key screens

| Customer workbench | Support Desk |
| --- | --- |
| The customer sees a pending-review notice and waits for the specialist’s decision. | The specialist reviews the ticket, inspects tool calls, and approves or rejects the action. |
| [![Customer waiting for specialist review of an account unlock](docs/media/current-customer-pending.png)](docs/media/current-customer-pending.png) | [![Support Desk showing the unlock request, inspected tool call, and Approve and Reject buttons](docs/media/current-support-approval.png)](docs/media/current-support-approval.png) |

<details>
<summary>After approval and customer confirmation</summary>

| Account unlocked | Conversation resolved |
| --- | --- |
| Troy reports the unlock and asks the customer to verify access. | Customer confirms sign-in and Troy triggers the green **Issue resolved — conversation ended.** banner. |
| [![Troy reports the approved account unlock and asks the customer to sign in](docs/media/current-customer-unlocked.png)](docs/media/current-customer-unlocked.png) | [![Customer confirms sign-in and Troy shows the green Issue resolved banner](docs/media/current-customer-resolved.png)](docs/media/current-customer-resolved.png) |

</details>

[More recorded scenarios and screenshot galleries](evals/evals.md#start-here)

## Evaluation

The live evaluation ran Troy on **Gemini 3.5 Flash** paired with **Gemini Decisions** pre-routing to classify categories and intentions before messages reach the main model—loading only the required top-K tools so Troy avoids tool hallucinations and guards against prompt injection. End-to-end behavior was evaluated using a **GPT-6.2 LLM-as-a-judge** paired with **human exploratory judgement** to catch and fix edge cases. It ran two full passes and two focused follow-ups across **23 seeded scenarios**, exercised **34 domain tools**, and recorded **179 customer and support screenshots**, improving mean diagnosis score from **7.61/10 to 9.00/10** with all 23 scenarios meeting the ≥8/10 target. **Six of 57 initial requests timed out upstream**, and the report keeps those runs alongside the successful retests.

The evaluations cover approval and rejection, password reset follow-up, customer confirmation, a blocked deletion, a handoff to a specialist and back, and a replacement order that stays open until delivery is confirmed. Refunds, shipments, reset links, and data exports are simulated in this repository. See the [evaluation report and screenshot galleries](evals/evals.md).

## Architecture

```mermaid
flowchart LR
    Customer["Customer workbench"] --> API["FastAPI · chat and SSE"]
    Support["Support desk"] --> API
    Admin["Admin database"] --> API
    API --> Graph["LangGraph · context, agent, tools, memory"]
    Graph --> Model["OpenAI-compatible endpoint or Vertex AI Express"]
    Graph --> Tools["MCP tools · 10 support domains"]
    Graph --> State["SQLite · checkpoints, tickets, audit, memory"]
    API --> State
    API --> CRM["PostgreSQL · seeded CRM records"]
    Tools --> CRM
    Graph -->|"High-risk proposal pauses for review"| Support
```

Each customer turn loads saved context, optionally classifies the request, and gives the model a set of available tools. Tool results return to the graph so Troy can ground its reply in CRM data. A high-risk call uses LangGraph’s `interrupt()` to pause and save its state. The support decision resumes the graph, and the audit log records the decision and tool outcome. Troy can also follow up on a simulated password reset event and close a ticket when the customer confirms resolution.

| Support domain | Examples |
| --- | --- |
| Account and authentication | Login, password reset, OTP delivery, account unlock, 2FA, permissions |
| Billing and payments | Duplicate charges, invoices, refunds, discounts, disputes |
| Orders and delivery | Shipment tracking, address updates, cancellations, replacements |
| Subscriptions | Plan changes, renewals, trial issues, license activation |
| Technical support | Diagnostics, data resync, engineering tickets |
| Product enquiries | Catalog search, comparisons, bulk pricing, demos |
| Returns and warranty | Eligibility, repair status, pickups, refund adjustments |
| Customer complaints | Complaint records, manager escalation, goodwill credit |
| Security and privacy | Suspicious access, incident reports, data export and deletion requests |
| Feature feedback | Feature requests, integration suggestions, accessibility feedback |

PostgreSQL holds the CRM records in the default Compose stack. SQLite in `backend/data` stores conversation checkpoints, tickets, memory, audit logs, metrics, authentication records, and saved model settings. SQLite also backs isolated CRM tests. Authenticated customer requests use PostgreSQL and are scoped to the signed-in customer and their conversations.

The frontend forwards `/api/…` and `/health` to FastAPI. For a mobile or remote preview, expose the frontend on port `3000` through your preview tool and leave `NEXT_PUBLIC_API_URL` empty to use the same-origin proxy. In Docker, the proxy targets `http://backend:8000`. Outside Docker it defaults to `http://127.0.0.1:8000`, with `BACKEND_URL` available to override it.

## Quickstart

Install Docker with the Compose plugin. From the repository root, copy the backend environment example if you don’t already have a local configuration.

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` with the settings for a model you can access, then start Troy. See [model configuration](#configure-a-model) for the required values.

```bash
docker compose up --build -d
docker compose ps
```

Compose starts **Next.js, FastAPI, and PostgreSQL**. On a fresh database, Troy creates the seeded CRM records and demo accounts. The default development setup runs the frontend with Fast Refresh and reloads the API when Python source changes.

| Portal | Sign-in page | What you can do |
| --- | --- | --- |
| Customer | [localhost:3000/login](http://localhost:3000/login) | Chat with Troy, see investigation steps, and follow the status of a request in the workbench at `/`. |
| Support | [localhost:3000/support/login](http://localhost:3000/support/login) | Review active tickets, approve or reject proposed actions, reply directly, and pause or resume Troy at `/support`. |
| Administrator | [localhost:3000/admin/login](http://localhost:3000/admin/login) | Browse customer records and edit names and phone numbers at `/database`. |
| API | [localhost:8000/health](http://localhost:8000/health) · [OpenAPI docs](http://localhost:8000/docs) | Check backend readiness and inspect the endpoints. Run a chat turn to verify model access and tool calling. |

Select **Sign in with demo account**. The customer login lets you choose a seeded persona by name. Use a second tab for the support portal so you can watch both sides of the same ticket. A customer's simulated CRM lock or suspension is separate from signing in to the demo portal.

<details>
<summary>Local demo credentials for manual sign-in</summary>

| Role | Email | Password |
| --- | --- | --- |
| Customer | A seeded email, such as `alex.login@example.com` or `beth.forgot@example.com` | `TroyCustomer!2026` |
| Support | `support@troy.local` | `TroySupport!2026` |
| Administrator | `admin@troy.local` | `TroyAdmin!2026` |

See the [scenario manifest](eval-artifacts/manifest.json) for seeded customer emails, prompts, and expected outcomes.

</details>

## Try the workflows

**Locked account and specialist review**

1. Sign in as **Alex Mercer** and ask: “My account says it’s locked. Can you help me regain access?”
2. Troy checks the account and explains the proposed unlock. The customer sees **Pending Support Specialist Review** while the graph waits for a decision.
3. In the Support Desk, open **Approvals** and select the ticket. Review the proposed action and its arguments, then approve or reject it. Troy resumes from the checkpoint and reports the result.
4. If the specialist approves the unlock, follow Troy’s next steps and confirm that you can sign in. Approval gives Troy permission to attempt the change. The ticket can stay open while the customer verifies the result.

[Customer waiting for review](docs/media/current-customer-pending.png) · [Specialist approval controls](docs/media/current-support-approval.png) · [Customer confirmation and closure](docs/media/current-customer-resolved.png)

**Password reset and follow-up**

Sign in as **Beth Harmon** and ask for help with a forgotten password. When Troy sends a reset link in the simulator, choose **Simulate password reset from user's end** in the chat. Troy receives the CRM event and asks whether you were able to sign in. Confirm that you’re back in so Troy marks the ticket resolved.

[Reset completion event](eval-artifacts/pass-02/password_reset-customer-crm-event.png) · [Resolved conversation](eval-artifacts/pass-02/password_reset-customer-confirmed.png)

**Human takeover**

In the Support Desk, open a ticket and choose **Pause Troy**, then reply directly. The customer sees that a specialist has joined. Use **Resume Troy** to return the conversation to the agent with the specialist’s reply and customer context intact.

[Specialist takeover](eval-artifacts/pass-03/operator_takeover-support-paused.png) · [Reply after Troy resumes](eval-artifacts/pass-03/operator_takeover-customer-resumed.png)

For other domains, try **Claire Underwood** for a duplicate charge, **Marcus Vance** for a missing shipment, **Elena Rostova** for license activation, or **Ivan Drago** for a deletion request blocked by a chargeback hold. See the [case manifest](eval-artifacts/manifest.json) for full prompts and the [screenshot galleries](evals/evals.md#start-here) for observed results.

## Configure a model

Edit `backend/.env` before startup or open **Model configuration** from a signed-in portal. Start with `ENABLE_CLASSIFIER=false` to run with a single model.

| Provider | Required settings | Connection check |
| --- | --- | --- |
| OpenAI-compatible endpoint | `LLM_PROVIDER=openai`, `LLM_BASE_URL`, exact `LLM_MODEL`, and `LLM_API_KEY` if the server requires one. Choose a model and endpoint that support function calling and streaming. | Lists models from the configured endpoint. Send a chat request to exercise tool calling. |
| Google Vertex AI Express | `LLM_PROVIDER=vertex`, exact `LLM_MODEL`, and a Google Cloud API key in `LLM_API_KEY`. | Sends a short generation request with the selected model and key. |

For Ollama on the Docker host, use `http://host.docker.internal:11434/v1`. For LM Studio on its usual local port, use `http://host.docker.internal:1234/v1`. Start the model server separately and load the model you configured. Use `127.0.0.1` for a model running on the same machine as a backend started outside Docker. Vertex Express uses the API key to identify the project and ignores `LLM_BASE_URL`. The evaluation used `gemini-3.5-flash`.

Settings saved through the UI apply to new model calls, persist in the backend’s SQLite runtime settings, and take precedence over environment defaults. The current demo allows any signed-in role to change the shared model settings. The API omits the saved key from its responses. A blank key field retains the existing key for the same provider. Switching to Vertex requires a Google Cloud key.

**Category & intent routing (Gemini Decisions).** Set `ENABLE_CLASSIFIER=true` and choose a `CLASSIFIER_MODEL` (such as **Gemini Decisions** or an OpenAI-compatible classifier endpoint via `CLASSIFIER_BASE_URL`). Before each message reaches the main model, the classifier identifies the customer's support category and intent so Troy loads only the required top-K tools for that domain—reducing tool hallucination and helping guard against prompt injection. The model can also invoke `search_tools`, which returns up to eight keyword-ranked matches per search as discovered tools accumulate in the conversation.

## Development

### Docker commands

```bash
docker compose logs -f backend frontend
docker compose stop
docker compose up -d
docker compose up --build -d --renew-anon-volumes
```

Use the rebuild command after changing dependencies or lockfiles. Use `docker compose up -d` after editing `backend/.env` to apply environment changes. Settings saved through the UI continue to take precedence.

`docker compose down` removes containers and keeps CRM data in the named PostgreSQL volume and SQLite files under `backend/data`. `docker compose down -v` also deletes the PostgreSQL volume. Existing SQLite CRM data is separate from the PostgreSQL seed. For an optimized frontend build served without development reload, run `docker compose -f compose.yaml up --build -d`.

### Run the app on your host

Install Node.js 22 or newer, Python 3.11 or newer, and `uv`. Copy and configure `backend/.env` as in the quickstart. Set `DATABASE_URL` to a PostgreSQL instance reachable from your host for authenticated customer flows. Use an empty local database if you want Troy to load fresh demo records.

```bash
npm run install:all
npm run dev
```

The frontend and backend use the same ports as the Docker setup. Stop the Docker frontend and backend first if they occupy ports `3000` and `8000`.

### Checks

Run from the repository root. Set `DATABASE_URL` to a disposable local PostgreSQL database to include the PostgreSQL integration tests.

```bash
uv --directory backend run --extra dev pytest -q
node --test frontend/tests/*.test.mjs
npm run build
```

Use a Node.js release with built-in TypeScript stripping for the frontend tests, such as Node.js 22.18 or newer.

### API and source map

Authenticated API requests use an `Authorization: Bearer <token>` header. Sign-in returns an opaque token, which the UI stores for the tab. Sign-out revokes it. Demo sessions currently have no automatic expiry.

| Entry point | Purpose |
| --- | --- |
| `POST /api/auth/login`, `POST /api/auth/demo` | Sign in with credentials or a demo account. |
| `POST /api/chat/stream` | Run a customer turn over SSE with `status`, `token`, `message`, `done`, and `error` events. |
| `GET /api/threads/{thread_id}`, `GET /api/threads/{thread_id}/events` | Fetch conversation state and observe live updates. |
| `GET /api/tickets`, `POST /api/approvals/{thread_id}/stream` | List tickets and stream the result of an operator decision. |
| `POST /api/tickets/{thread_id}/reply`, `POST /api/tickets/{thread_id}/troy-mode` | Send a specialist reply and pause or resume Troy. |
| `GET /api/metrics` | Support/admin metrics for latency, tool calls, search fallback, approval rate, and category volume. |

- [Agent graph](backend/app/agent/graph.py) and [system prompt](backend/app/agent/prompts.py) define the agent loop and support behavior.
- [MCP catalog](backend/app/mcp_server/catalog.py) and [server](backend/app/mcp_server/server.py) define tool metadata, risk, and registration.
- [FastAPI routes](backend/app/main.py), [CRM simulator](backend/simulator/), and [SQLite store](backend/app/memory/store.py) handle requests and data.
- [Customer workbench](frontend/src/app/page.tsx), [support desk](frontend/src/app/support/page.tsx), and [admin database](frontend/src/app/database/page.tsx) are the frontend entry points.

Use the [integration guide](agents/AGENT_INTEGRATION.md) for adapting CRM tools to your app and [AGENTS.md](agents/AGENTS.md) for repository conventions. Before exposing an instance beyond your local demo, disable passwordless demo sign-in with `ENABLE_DEMO_LOGIN=false`, replace seeded accounts, restrict access to shared model settings, and configure HTTPS and private credentials.

## License

MIT. See [LICENSE](LICENSE).
