# ReviewRocket

An AI-powered GitHub Pull Request code review bot built exclusively with **free tools**: **FastAPI**, **SQLAlchemy**, **Supabase Postgres**, **Google Gemini (`google-genai`)**, and **React (Vite)**.

When a pull request is opened or updated on an enabled repository, ReviewRocket reviews the diff file by file (skipping lock files, binaries, and minified bundles), respects your noise-control settings, scores the PR (`0–100`), posts **one** crisp summary comment with Top 3 fixes and 🔴/🟡 findings directly on GitHub, and records the full report on your dashboard.

---

## Folder Structure

```text
ReviewRocket/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI app, CORS, table creation on startup
│       ├── config.py            # Environment config loader (no hardcoded secrets)
│       ├── database.py          # SQLAlchemy Postgres engine (no SQLite)
│       ├── models/
│       │   └── models.py        # User, Repo, Review, Issue, Settings
│       ├── routers/
│       │   ├── auth.py          # GitHub OAuth login/callback/logout
│       │   ├── api.py           # /api/me, repos, reviews, stats, settings
│       │   └── webhook.py       # /webhook/github (HMAC-verified, background task)
│       └── services/
│           ├── security.py      # JWT cookies, Fernet token encryption, HMAC verify
│           ├── github_service.py# httpx GitHub REST client
│           ├── gemini_service.py# google-genai prompts, safe JSON parsing, retry/backoff
│           └── review_engine.py # PR file filtering, scoring, markdown comment, DB save
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── public/
    │   └── assets/
    │       └── rocket.png       # <-- Drop your exact attached rocket image here
    └── src/
        ├── api/client.js        # fetch wrapper (VITE_API_URL + credentials)
        ├── context/             # AuthContext, ToastContext
        ├── components/          # Layout, RocketAnimation, ScoreTrendChart, badges, states
        ├── pages/               # Landing, Login, Dashboard, Repositories, Reviews, Detail, Settings
        └── styles/theme.css     # Deep maroon (#570506) & light pink (#E3C0DD) theme
```

> **Rocket Image:** Save your exact attached rocket image as `frontend/public/assets/rocket.png`. Vite serves it at `/assets/rocket.png`, and the Login page uses it directly without redrawing it.

---

## Step-by-Step Setup (Free Tier Only)

### 1. Create a Supabase Project & Copy `DATABASE_URL`

1. Go to [https://supabase.com](https://supabase.com) and sign in.
2. Click **New Project** (Free plan), pick a name, region, and strong database password.
3. Wait for the project to finish provisioning.
4. Open **Connect** (top bar) → choose **URI** under **Session pooler** (recommended for IPv4 networks) or **Direct connection**.
5. Copy the connection string and replace `[YOUR-PASSWORD]` with your database password:
   ```text
   postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   *(ReviewRocket automatically creates all tables on startup via SQLAlchemy — SQLite is never used.)*

### 2. Create a GitHub OAuth App

1. Open [https://github.com/settings/developers](https://github.com/settings/developers) → **OAuth Apps** → **New OAuth App**.
2. Fill in:
   - **Application name:** `ReviewRocket Local`
   - **Homepage URL:** `http://localhost:5173`
   - **Authorization callback URL:** `http://localhost:8000/auth/github/callback`
3. Click **Register application**.
4. Copy the **Client ID** and click **Generate a new client secret** to copy the **Client Secret**.

### 3. Get a Free Google Gemini API Key

1. Open [Google AI Studio API Keys](https://aistudio.google.com/apikey).
2. Click **Create API key** (free tier).
3. Copy the key for `GEMINI_API_KEY`.
4. Set `GEMINI_MODEL=gemini-2.5-flash` (or another free-tier model available to your key).

### 4. Generate Secrets & Configure `.env` Files

Copy the example files (real `.env` files are excluded by `.gitignore`):

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

Generate random secrets for `JWT_SECRET` and `GITHUB_WEBHOOK_SECRET`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Fill in `backend/.env`:
- `DATABASE_URL` — your Supabase PostgreSQL URI
- `GITHUB_CLIENT_ID` & `GITHUB_CLIENT_SECRET`
- `GITHUB_WEBHOOK_SECRET` — random hex string
- `GEMINI_API_KEY` & `GEMINI_MODEL`
- `JWT_SECRET` — random hex string (also derives the Fernet key used to encrypt GitHub tokens at rest)
- `FRONTEND_URL=http://localhost:5173`
- `BACKEND_URL=http://localhost:8000` (update to your tunnel URL when testing webhooks locally — see step 6!)

Verify `frontend/.env`:
- `VITE_API_URL=http://localhost:8000` *(public values only; never put secrets in frontend)*

---

## 5. Run Both Servers Locally

### Backend (FastAPI)

> Note: Python 3.11–3.13 works best with `psycopg2-binary` prebuilt wheels.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Check health: `http://localhost:8000/health`

### Frontend (React + Vite)

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the app at: `http://localhost:5173`

---

## 6. Expose the Webhook for Local Testing (ngrok or cloudflared)

GitHub cannot reach `http://localhost:8000` directly when sending `pull_request` webhook events. Expose port `8000` with a free tunnel:

### Option A: Cloudflare Tunnel (no account required)

```powershell
cloudflared tunnel --url http://localhost:8000
```

Copy the generated `https://<random>.trycloudflare.com` URL.

### Option B: ngrok (free account)

```powershell
ngrok http 8000
```

Copy the generated `https://<random>.ngrok-free.app` URL.

### Connect the Tunnel

1. Update `BACKEND_URL` in `backend/.env` to your public tunnel URL (no trailing slash), then restart FastAPI.
2. *(Important for OAuth)* Either add the tunnel URL temporarily or keep your OAuth callback on `http://localhost:8000/auth/github/callback` when enabling repos via localhost: if you change `BACKEND_URL`, GitHub webhook creation uses `${BACKEND_URL}/webhook/github`.
   - Alternatively, you can keep `BACKEND_URL=http://localhost:8000` for OAuth and manually set the webhook Payload URL in your repo's **Settings → Webhooks** to `https://<your-tunnel>/webhook/github` with:
     - **Content type:** `application/json`
     - **Secret:** your `GITHUB_WEBHOOK_SECRET`
     - **Events:** Pull requests only
3. Open a pull request or push a new commit to an enabled repo — watch FastAPI logs and check the PR comment & ReviewRocket Dashboard!

---

## API Overview

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/auth/github/login` | Redirect to GitHub OAuth |
| `GET` | `/auth/github/callback` | Exchange code, upsert user, encrypt token, set `httpOnly` JWT cookie |
| `POST` | `/auth/logout` | Clear session cookie |
| `GET` | `/api/me` | Current user profile (never returns token) |
| `GET` | `/api/repos` | List user's GitHub repos + enabled state |
| `POST` | `/api/repos/{id}/enable` | Create `pull_request` webhook & enable reviews |
| `POST` | `/api/repos/{id}/disable` | Delete webhook & disable reviews |
| `POST` | `/webhook/github` | Verify `X-Hub-Signature-256`, queue background PR review |
| `GET` | `/api/reviews` | List reviews (filters: `repo`, `language`, `severity`) |
| `GET` | `/api/reviews/{id}` | Review detail, score, Top 3 fixes, issues grouped by file |
| `GET` | `/api/stats` | Dashboard metrics, score trend, recent reviews |
| `GET/PUT` | `/api/settings` | Severity threshold, max issues/file, enabled languages |

---

## Security Highlights

- All secrets loaded from `.env`; `.env` files are gitignored.
- GitHub OAuth uses a CSRF `state` check stored in an `httpOnly` cookie.
- JWT session stored strictly in an `httpOnly` cookie (`SameSite=Lax`, `Secure` when HTTPS).
- GitHub access tokens are **encrypted at rest with Fernet** (derived from `JWT_SECRET`) and never logged or sent to the frontend.
- Incoming GitHub webhooks require valid `X-Hub-Signature-256` verified with constant-time `hmac.compare_digest`.
- Scoring formula: `max(0, 100 - (high * 15) - (medium * 5))`.
