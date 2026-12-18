# Deploying Troy for Recruiters ($0/mo Stack)

This guide deploys Troy on **Vercel (Frontend)** + **Render Free Tier (Backend)** + **Neon Free PostgreSQL**, with **per-session BYOK** for visitors and **Cloudflare Tunnel / ngrok** support for your local model during live interviews.

---

## 1. Create a Free PostgreSQL Database (Neon)

1. Sign up at [neon.tech](https://neon.tech) and create a free project named `troy`.
2. Copy the **Connection string** (starts with `postgresql://...`).
   - Troy automatically initializes and seeds the CRM tables on first startup.

---

## 2. Deploy the Backend on Render (Free)

1. Push your latest code to GitHub.
2. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint** (or **Web Service** using `backend/Dockerfile`).
3. Select your `Troy` repository. Render reads [`render.yaml`](./render.yaml).
4. Set the required environment variables:
   - `DATABASE_URL`: your Neon PostgreSQL connection string
   - `ALLOWED_ORIGINS`: your Vercel URL (e.g. `https://troy-demo.vercel.app`) — you can update this right after Step 3
   - `LOCK_SERVER_MODEL_CONFIG`: `true` *(keeps visitors in browser-only BYOK mode while letting you change the server default as Admin)*
   - `ENABLE_DEMO_LOGIN`: `true`
   - Default LLM (choose one):
     - **Option A — Local model via tunnel** (see Step 4): `LLM_PROVIDER=openai`, `LLM_BASE_URL=https://<tunnel>.trycloudflare.com/v1`, `LLM_MODEL=<your-model-id>`, `LLM_API_KEY=not-needed`
     - **Option B — OpenRouter free**: `LLM_PROVIDER=openai`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_MODEL=openrouter/free`, `LLM_API_KEY=<your-openrouter-key>`
     - **Option C — Vertex AI**: `LLM_PROVIDER=vertex`, `LLM_MODEL=gemini-3.5-flash`, `LLM_API_KEY=<your-google-key>`
5. Deploy and copy your Render URL (e.g. `https://troy-backend.onrender.com`).

> **Note on Render Free Tier:** The backend sleeps after 15 minutes of inactivity and wakes in ~20–40 seconds. Because CRM records, LangGraph checkpoints (HITL interrupt/resume), tickets, pause/resume state, and audit logs all persist in **PostgreSQL (Neon)**, conversations survive restarts cleanly! Troy's frontend automatically shows a progress bar (*"Waking up Troy backend…"*) during cold starts.

---

## 3. Deploy the Frontend on Vercel (Free)

1. Go to [vercel.com/new](https://vercel.com/new) and import your `Troy` GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add one Environment Variable:
   - `NEXT_PUBLIC_API_URL` = `https://troy-backend.onrender.com` *(your Render URL, no trailing slash)*
4. Click **Deploy**.
5. Copy your Vercel URL (e.g. `https://troy-demo.vercel.app`) and paste it into `ALLOWED_ORIGINS` on Render (then trigger a quick Render redeploy).

---

## 4. Powering Live Demos with Your Local Model (Cloudflare Tunnel / ngrok)

During an interview or live demo, you can run Troy on your own GPU at **$0 API cost**:

### Cloudflare Tunnel (recommended, free, no interstitial warning)
```powershell
cloudflared tunnel --url http://localhost:1234
```
Copy the `https://<random>.trycloudflare.com` URL.

### Or ngrok
```powershell
ngrok http 1234
```

Then sign into **Admin** (`https://<your-app>.vercel.app/admin/login` → `admin@troy.local` / `TroyAdmin!2026`), open ⚙️ **Model configuration**, and set:
- **Provider:** `OpenAI-compatible / Tunnel / Local server`
- **API base URL:** `https://<your-tunnel-url>/v1`
- **Model name:** your local model ID
- **API key:** `not-needed`

Click **Test connection** → **Save configuration**.

When your PC is off, recruiters can still click ⚙️ **Model configuration** and enter their own OpenRouter, Groq, OpenAI, or Google Vertex AI key (**Personal BYOK** — stored only in their own browser session, never shared with other visitors).

---

## 5. What Link to Put on Your Resume & LinkedIn

Share the **1-click Split-Screen Demo** URL:

```text
https://<your-app>.vercel.app/demo
```

Recruiters immediately see **Customer Chat (Alex Mercer)** on the left and the **Live Support Desk (HITL Approvals + Human Takeover)** on the right without juggling two logins.
