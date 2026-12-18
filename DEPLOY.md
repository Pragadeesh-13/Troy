# Deploying Troy for Recruiters ($0/mo — Render + Neon)

This guide deploys **both the Frontend and Backend on Render** from a single Blueprint (`render.yaml`) backed by **Neon Free PostgreSQL**, with **per-session BYOK** for visitors and **Cloudflare Tunnel / ngrok** support for your local model during live interviews.

---

## 1. Create a Free PostgreSQL Database (Neon)

1. Sign up at [neon.tech](https://neon.tech) and create a free project named `troy`.
2. Copy the **Connection string** (starts with `postgresql://...`).
   - Troy automatically creates all 28 tables (CRM records, LangGraph checkpoints, tickets, pause/resume state, auth, and audit logs) and seeds the CRM on first startup.

---

## 2. Deploy Both Frontend & Backend on Render (1 Blueprint, Free)

1. Push your latest code to GitHub (`Pragadeesh-13/Troy`).
2. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint**.
3. Select your `Troy` repository. Render reads [`render.yaml`](./render.yaml) and creates both `troy-backend` and `troy-frontend`.
4. Fill in the prompted secrets:
   - `DATABASE_URL`: your Neon PostgreSQL connection string
   - `LLM_API_KEY`: your OpenRouter/Vertex API key (or `not-needed` if using a local tunnel)
5. Click **Apply**.
6. Once deployed, check the exact URLs Render assigned to both services:
   - If `troy-backend` got a suffix (e.g. `https://troy-backend-xxxx.onrender.com`), update `NEXT_PUBLIC_API_URL` on `troy-frontend` and trigger a manual redeploy of `troy-frontend` (since Next.js bakes `NEXT_PUBLIC_API_URL` at build time).
   - If `troy-frontend` got a suffix (e.g. `https://troy-frontend-xxxx.onrender.com`), update `ALLOWED_ORIGINS` on `troy-backend`.

> **Note on Render Free Tier:** Services sleep after 15 minutes of inactivity and wake in ~20–40 seconds. Because CRM records, LangGraph checkpoints (HITL interrupt/resume), tickets, pause/resume state, and audit logs all persist in **PostgreSQL (Neon)**, conversations survive restarts cleanly. Troy's frontend shows a progress bar (*"Waking up Troy backend…"*) during cold starts.

---

## 3. Powering Live Demos with Your Local Model (Cloudflare Tunnel / ngrok)

During an interview or live demo, you can run Troy on your own GPU at **$0 API cost**:

### Cloudflare Tunnel (recommended, already installed on your PC)
```powershell
cloudflared tunnel --url http://localhost:1234
```
Copy the `https://<random>.trycloudflare.com` URL.

### Or ngrok
```powershell
ngrok http 1234
```

Open **Admin Database** from the top-right user menu → click ⚙️ **Model configuration**, and set:
- **Provider:** `OpenAI-compatible / Tunnel / Local server`
- **API base URL:** `https://<your-tunnel-url>/v1`
- **Model name:** your local model ID
- **API key:** `not-needed`

Click **Test connection** → **Save configuration**.

When your PC is off, recruiters can still click ⚙️ **Model configuration** and enter their own OpenRouter, Groq, OpenAI, or Google Vertex AI key (**Personal BYOK** — stored only in their own browser session, never shared with other visitors).

---

## 4. What Link to Put on Your Resume & LinkedIn

Share the **Split-Screen Demo** URL:

```text
https://<your-troy-frontend>.onrender.com/demo
```

Recruiters immediately see **Customer Chat** on the left and the **Live Support Desk (HITL Approvals + Human Takeover)** on the right with zero login wall, and can switch between customer accounts from the top-right user icon.
