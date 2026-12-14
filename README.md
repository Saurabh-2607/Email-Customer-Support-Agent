# AI Customer Support Agent

An autonomous AI customer support agent built with **FastAPI**, **PydanticAI**, **Gmail**, **Supabase**, and a **React + shadcn/ui** admin dashboard. It polls an inbox for incoming emails, classifies and drafts replies grounded in a Supabase-backed knowledge base, escalates sensitive or out-of-scope requests to a human, and logs every event and conversation.

*(Includes a pre-configured example knowledge base for a global digital design & development freelancing agency, **Northcraft Digital**.)*

## Architecture

- **API (`app/main.py`)**: FastAPI server exposing `/api/*` endpoints (HTTP Basic Auth) and serving the built React admin dashboard from `dashboard/dist`.
- **Poller (`app/poller.py`)**: Polls Gmail on an interval (`POLL_INTERVAL_SECONDS`), runs the AI triage/reply pipeline (`app/pipeline.py`), and sends replies or escalates to a human colleague.
- **Guards (`app/guards.py`)**: Plain-Python checks preventing replies to own sent mail, auto-submitted/out-of-office messages, and bulk/list mail.
- **AI Pipeline (`app/ai/`)**:
  - `classifier.py`: Classifies incoming threads into knowledge base sections (`services-and-pricing`, `process-and-onboarding`, `billing-and-contracts`, `support-and-maintenance`, `other`) and checks escalation rules.
  - `agent.py`: Drafts plain-text replies grounded strictly in the knowledge base.
  - `rules.py`: Deterministic Python rules for bug reports, quote requests, and maintenance inquiries.
  - `decide.py`: Combines classifier, agent, and rules into a final `Decision`.
- **Knowledge Base (`knowledge_base/`)**: Markdown files for brand/tone, escalation rules, services & pricing, process & onboarding, billing & contracts, and support & maintenance.
- **Admin Dashboard (`dashboard/`)**: Vite + React + TypeScript + shadcn/ui app for viewing events, reading ticket threads, triggering manual inbox polls, and editing knowledge base entries.
- **Evals (`evals/`)**: `pydantic_evals` suite with 18 golden emails to verify section classification and action decisions.

## 1. Prerequisites

- Python **3.13+** and [`uv`](https://docs.astral.sh/uv/)
- Node.js **22+** and `npm` (for building the dashboard)
- A **Supabase** account and the [Supabase CLI](https://supabase.com/docs/guides/cli)
- An **Anthropic** account and API key
- A **Google** account (for the support Gmail inbox + Google Cloud Console)
- Docker & Docker Compose (for VPS deployment)

## 2. Clone & Install Dependencies

```bash
git clone <your-repo-url>
cd ai-customer-support

# Install Python dependencies
uv sync

# Install dashboard dependencies
cd dashboard && npm install && cd ..
```

## 3. Environment File

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
chmod 600 .env
```

You will fill in the values across the next steps. Keep `POLL_INTERVAL_SECONDS=30` while testing locally and `600` (10 minutes) in production.

## 4. Gmail API & Refresh Token Setup

Because mail is private, the support Gmail account must approve OAuth access once in a browser to generate a `GOOGLE_REFRESH_TOKEN`.

### 4.1 Create the Support Gmail Account
Create a dedicated Gmail account (for example `northcraft.support@gmail.com`) and stay logged into it in your browser. Archive any initial Google welcome emails so the poller does not treat them as client mail.

### 4.2 Create a Google Cloud Project & Enable Gmail API
1. Open the [Google Cloud Console](https://console.cloud.google.com/) with your support Gmail account.
2. Click the project picker at the top -> **New project**, name it `ai-customer-support`, and click **Create**. Select it.
3. Go to **APIs & Services** -> **Library**.
4. Search for **Gmail API**, open it, and click **Enable**.

### 4.3 Configure the OAuth Consent Screen
1. Open **Google Auth platform** -> **Branding** and click **Get started**.
2. Set **App name** to `AI customer support`, **User support email** to your support Gmail address, and **Audience** to **External**.
3. Enter your support Gmail address as the **Contact email**, accept the policy, and click **Create**.
4. Open **Audience**, scroll to **Test users**, click **Add users**, and add your support Gmail address. Leave the app in **Testing** mode.
   > **Note:** In Testing mode, Google expires refresh tokens after 7 days. If the poller logs `invalid_grant`, re-run `scripts/get_refresh_token.py` and update `.env` (and the server `.env`).

### 4.4 Add the Gmail Scope
1. Open **Data access** and click **Add or remove scopes**.
2. Filter for `gmail.modify`, tick `https://www.googleapis.com/auth/gmail.modify`, click **Update**, and click **Save**.

### 4.5 Create Desktop Client Credentials
1. Open **Clients** and click **Create client**.
2. Choose **Application type: Desktop app**, name it `ai-customer-support`, and click **Create**.
3. Download the JSON file, rename it to `credentials.json`, and place it in the project root (`ai-customer-support/credentials.json`). Never commit this file (it is in `.gitignore`).

### 4.6 Generate the Refresh Token
Run the helper script from the project root:

```bash
uv run python scripts/get_refresh_token.py
```

1. In the browser window that opens, sign in with your support Gmail account.
2. If Google warns *"Google hasn't verified this app"*, click **Advanced** -> **Go to AI customer support (unsafe)**, then allow Gmail access.
3. Copy the three printed lines from the terminal into `.env`:
   - `GOOGLE_CLIENT_ID=...`
   - `GOOGLE_CLIENT_SECRET=...`
   - `GOOGLE_REFRESH_TOKEN=...`

*(Optional)* Verify Gmail connectivity with:
```bash
uv run python -m scripts.gmail_check
```

## 5. Supabase Database & Knowledge Base Setup

### 5.1 Create Project & Push Migrations
1. Create a new project in [Supabase](https://supabase.com/) named `ai-customer-support` (pick the region closest to your server and save the database password).
2. Link your local repo and push the schema:
   ```bash
   supabase login
   supabase link --project-ref <your-project-ref>
   supabase db push
   ```
   This creates `events`, `tickets`, `messages`, and `knowledge_base` with Row Level Security (RLS) enabled.

### 5.2 Set `DATABASE_URL`
In the Supabase dashboard, click **Connect** and copy the **Session pooler** connection string (port `5432`, IPv4-compatible). Replace `[YOUR-PASSWORD]` with your database password and set it in `.env`:

```env
DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
```

### 5.3 Seed the Knowledge Base
Load the Markdown files from `knowledge_base/` into Supabase:

```bash
uv run python -m scripts.seed_knowledge_base
```

*(Once the Admin Dashboard is running, edit knowledge base entries in the dashboard UI rather than re-running the seed script, which overwrites dashboard edits.)*

## 6. Anthropic API Key & Dashboard Password

In `.env`, set:
- `ANTHROPIC_API_KEY=sk-ant-...` (from [Claude Console](https://console.anthropic.com/))
- `DASHBOARD_USERNAME=admin`
- `DASHBOARD_PASSWORD=<long-random-password>`

Verify no `.env` values are empty:

```bash
grep -c '=$' .env
# Should output 0
```

## 7. Running the App

You can run the agent either **locally** (three terminals for hot-reload during development) or with **Docker Compose** (both locally and on a VPS).

### Option A: Local Setup

Open three terminals:

**Terminal 1: FastAPI backend**
```bash
uv run fastapi dev app/main.py
```

**Terminal 2: Email poller**
```bash
uv run watchfiles "python -m app.poller" app .env
```

**Terminal 3: React dashboard (dev mode with `/api` proxy to `127.0.0.1:8000`)**
```bash
cd dashboard && npm run dev
```

Open the URL Vite prints (typically `http://localhost:5173`) and log in with `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD`.

### Option B: Docker Compose (Local or VPS)

The `Dockerfile` uses a multi-stage build: Node 22 builds `dashboard/dist`, and Python 3.13-slim runs both `api` and `poller` via `docker-compose.yml`.

1. Stop any local poller first so two pollers do not answer the same inbox.
2. Build and start both services:
   ```bash
   docker compose up -d --build
   docker compose ps
   ```
   - `api` binds to `127.0.0.1:8080:8080`.
   - `poller` runs `python -m app.poller` in the background.
3. View logs:
   ```bash
   docker compose logs -f poller
   ```
4. Open the Admin Dashboard:
   - **If running Docker locally:** open `http://localhost:8080` in your browser.
   - **If running Docker on a VPS:** open an SSH tunnel from your laptop and then visit `http://localhost:8080`:
     ```bash
     ssh -L 8080:localhost:8080 deploy@<VPS_IPV4>
     ```

## 8. Running Evaluations

Test the AI classification and action pipeline against the 18 golden emails in `evals/golden_emails.py`:

```bash
uv run python -m evals.run_evals
```

## 9. VPS Setup & Security (Optional)

If you are deploying to a remote VPS:

### 9.1 Server Setup & Deploy Key
On your VPS:
```bash
ssh-keygen -t ed25519 -f ~/.ssh/github-deploy -N "" -C "support-vps"
cat >> ~/.ssh/config <<'EOF'
Host github.com
  IdentityFile ~/.ssh/github-deploy
  IdentitiesOnly yes
EOF
cat ~/.ssh/github-deploy.pub
```
Add the public key as a read-only **Deploy key** in your GitHub repository (**Settings -> Deploy keys -> Add deploy key**), then clone the repo:
```bash
cd ~
git clone git@github.com:<your-github-user>/ai-customer-support.git
cd ai-customer-support
```

### 9.2 Configure `.env` & Start Containers
Stop any local poller on your laptop first so two pollers do not answer the same inbox. On the server:
```bash
cp .env.example .env
chmod 600 .env
nano .env   # Fill in secrets and set POLL_INTERVAL_SECONDS=600
docker compose up -d --build
docker compose ps
```
- `api` binds to `127.0.0.1:8080:8080` (reachable only from the server itself).
- `poller` runs `python -m app.poller` in the background.

View poller logs:
```bash
docker compose logs -f poller
```

### 9.3 Restrict Supabase Network Access (Recommended)
In Supabase **Database settings -> Network restrictions**, add `<YOUR_LAPTOP_IPV4>/32` and `<VPS_IPV4>/32` so only your laptop and VPS can connect to Postgres.

### 9.4 Access the Admin Dashboard via SSH Tunnel
From your laptop:
```bash
ssh -L 8080:localhost:8080 deploy@<VPS_IPV4>
```
Keep the terminal open and visit `http://localhost:8080` in your browser. Traffic is encrypted over SSH, and the dashboard login provides a second lock.

## 10. Customizing for Your Own Business (Real-World Use)

To adapt this system for your own company or agency, follow these steps:

1. **Update the Knowledge Base (`knowledge_base/`):**
   - Edit or replace the `.md` files in `knowledge_base/`. Each file is one section, and each `## Heading` becomes one row in Supabase.
   - Keep `brand-and-tone.md` (your voice, sign-off, and hard rules) and `escalation-rules.md` (when a human takes over).
   - Re-seed Supabase after editing the files:
     ```bash
     uv run python -m scripts.seed_knowledge_base
     ```
   - Once live, you can edit entries directly in the **Knowledge base** tab of the Admin Dashboard without re-seeding.

2. **Update the AI Pipeline (`app/ai/`):**
   - `app/ai/schemas.py`: Update `Section` literals to match your `knowledge_base/` filenames, and adjust `Issue` fields for the problems your business handles.
   - `app/ai/classifier.py`: Update `INSTRUCTIONS` with your business description, section descriptions, and sign-off.
   - `app/ai/agent.py`: Update `INSTRUCTIONS` with your business context and what details the agent should ask for.
   - `app/ai/rules.py`: Update `resolve_issue` and `next_step` with your deterministic business rules (e.g., warranty windows, escalation triggers).

3. **Update Branding:**
   - `app/gmail.py`: Update the outgoing sender role label in `format_thread`.
   - `dashboard/src/pages/login.tsx` and `dashboard/src/App.tsx`: Update the dashboard title.

4. **Update & Run Evals (`evals/`):**
   - Replace the cases in `evals/golden_emails.py` with realistic emails for your own business.
   - Run `uv run python -m evals.run_evals` after every prompt or knowledge base change before deploying.

5. **Publish Your Google OAuth App (Recommended for Production):**
   - In Google Cloud Console (**Google Auth platform -> Audience**), publish the app instead of leaving it in **Testing** mode so your `GOOGLE_REFRESH_TOKEN` does not expire every 7 days.
