# StudyFlow AI — Intelligent Student Task Manager

CSCI 3509 · ADA University · Team REN · Instructor: Kamila Ismayilova

StudyFlow is a student assignment dashboard with course organization, deadlines, optional Gemini-generated breakdowns and study plans, and an independent monitoring worker that can deliver Telegram alerts. This is an educational prototype, not a production service. The implementation was generated with AI assistance based on the supplied proposal and assignment/rubric; see `AI_DISCLOSURE.md`.

## 1. Quick local start (Windows)

Install Python 3.11–3.13 (add Python to PATH), then extract the ZIP. Open PowerShell in the `StudyFlow-AI` directory. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-local.ps1
```

The script creates a virtual environment, installs dependencies, creates `.env` with a random JWT secret, seeds demo users and starts the web server. On repeat runs it does not overwrite existing user data. Open **http://127.0.0.1:8000/**. This mode uses a persistent SQLite database (`studyflow.db`) by default. It is convenient for initial testing; use PostgreSQL for the proposal-aligned final demo.

Alternatively, manual Windows steps:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
# Paste the generated string into JWT_SECRET in .env
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m studyflow.seed
.\.venv\Scripts\python.exe -m uvicorn studyflow.main:app --host 127.0.0.1 --port 8000
```

Linux/macOS equivalent (from root): `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r backend/requirements.txt`, `cp .env.example .env`, generate JWT secret as above, `export PYTHONPATH=backend`, `python -m studyflow.seed`, `uvicorn studyflow.main:app --port 8000`.

In another PowerShell terminal in the project folder, start the independent monitor:

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m studyflow.monitor
```

If the database is not configured, the local SQLite file is used by both processes. Keep both terminals open during the demo.

## 2. Final demo: PostgreSQL with Docker Compose (proposed stack)

Install Docker Desktop. Copy `.env.example` to `.env` if it does not already exist. Set a random `JWT_SECRET` (at least 32 characters), a URL-safe `POSTGRES_PASSWORD`, and the external credentials. Close any local server on port 8000. Run:

```powershell
docker compose up --build -d
docker compose exec api python -m studyflow.seed
docker compose ps
docker compose logs -f monitor
```

The API and monitor share PostgreSQL 16 via SQLAlchemy. The named volume persists data across container restarts. Open the same localhost URL. `docker compose down` stops services; **do not use `down -v` unless intentionally deleting all database data**. Compose builds use network access to download images and Python dependencies. PostgreSQL and Compose are configured but were not executable in the generation environment; test them locally before presenting.

## 3. Frontend build

The repository includes the built React and Tailwind CSS assets. To rebuild them, install Node.js 18+ and run the following commands.

```powershell
cd frontend
npm install
npm run build
cd ..
```

This updates the vendored React bundles and compiles Tailwind utilities. The app uses React components and custom responsive CSS as well as Tailwind classes. Restart/rebuild Docker after changes.

## 4. Demo accounts (local demo only)

| Email | Password | Role |
|---|---|---|
| alice@example.test | StudyFlowDemo123! | student |
| bob@example.test | StudyFlowDemo123! | student |
| admin@example.test | StudyFlowDemo123! | admin |

Do not use these credentials on a public deployment. New registrations are students. Administrator access is assigned explicitly in seed data; students cannot elevate their role. Admin can manage all tasks via REST API; admin UI provides aggregate monitoring, and the task workspace shows only the signed-in user's own tasks.

## 5. Connect Gemini and Telegram

- Gemini: open https://aistudio.google.com/apikey, create a key, put it in `GEMINI_API_KEY` in `.env`. Default model is `gemini-3.5-flash-lite`; set `GEMINI_MODEL` to an available compatible Gemini Flash model if needed. Quotas/model availability depend on your account. The key is used only by backend HTTP requests.
- Telegram: create a bot via https://t.me/BotFather (`/newbot`), put its token in `TELEGRAM_BOT_TOKEN`, open the bot and send `/start` (or add it to a demo group and send a command directed to it). Run `python scripts/chat_id.py` using the project's virtual environment, copy the intended chat ID into `TELEGRAM_CHAT_ID`. If using a group, ensure the bot may send messages. Use `MONITOR_INTERVAL_SECONDS=10` during demo setup, 60 normally per proposal. Restart the API and monitor after `.env` edits; Compose: `docker compose up -d --force-recreate`.
- Never share `.env`, API keys, tokens or secrets in GitHub, screenshots or slides. `.env.example` contains placeholders only. With no Gemini key, the AI endpoint intentionally returns a **labeled rule-based fallback**, not live AI. Telegram alerts are stored as undelivered when credentials are absent. Live calls require an internet connection.
- To check live AI: `python scripts/live_ai_eval.py` (with `PYTHONPATH=backend` and venv active). The script uses five synthetic cases and reports schema-valid live output rate and latency. Record your actual results; do not claim a real score until run. This measures validity and response time, not pedagogical quality.

## 6. Demo and tests

- Application: http://127.0.0.1:8000/
- Swagger: http://127.0.0.1:8000/docs
- HW2 greeting: http://127.0.0.1:8000/api/v1/greeting
- Health: http://127.0.0.1:8000/api/v1/health
- Test suite: `python -m pytest -q backend/tests` from root with `PYTHONPATH=backend` (isolated SQLite; never touches your demo DB).
- For a live business alert, start the worker with Telegram credentials and use `python scripts/demo_alert.py` against the local demo server. It creates five **explicitly labeled synthetic assignments** with past deadlines via the actual CRUD API; the worker observes the actual metric and sends a Telegram message. Confirm the message arrives and show the admin monitoring page. Clean up via `python scripts/demo_alert.py --cleanup`. Do not use on a real student account. Allow one worker interval between cleanup and re-triggering to clear its incident state.
- See the [December 15 verification report](docs/TEST_REPORT.md) for results and limitations.

## 7. Structure and design documents

```
backend/studyflow/  API, SQLAlchemy models, authentication, AI, monitor, seed
backend/tests/      isolated integration and contract tests
frontend/           React UI, styles, optional Tailwind build
scripts/            live AI evaluation, alert demo, Telegram chat ID helper
docs/diagrams/      editable Graphviz DOT + PNG diagrams, sequence sources
docs/               requirements traceability, API contract, test report, technical diagrams
```

See `docs/DESIGN.md`, `docs/API.md`, `CONTRIBUTORS.md`, `AI_DISCLOSURE.md`. The HW2 mock token compatibility mode is optional and off by default (`ENABLE_HW2_MOCK_TOKENS=1` with seeded demo data); it demonstrates the specified three bearer tokens, not a separate submitted in-memory HW2 project. The term project uses real authenticated accounts and persisted data.

## 8. Repository and Git shortlog

[StudyFlow AI on GitHub](https://github.com/MiftaliyevEmin/StudyFlow-AI.git)

Git shortlog through the December 15 documentation update (from `git shortlog -sn main`)

```text
     4  Emin Miftaliyev
     2 Asoev Muhammadrabboni
```

See [Contributors](CONTRIBUTORS.md) for the team's proposal work.

## Known limitations

The team verified SQLite, Gemini, Telegram delivery and the browser interface on December 15, 2026. PostgreSQL remains untested. This classroom prototype has no HTTPS deployment, refresh tokens, rate limiting or database migrations. Metric storage is unbounded for this small demo, and worker incident deduplication resets on restart. Browser sessions use sessionStorage and expire after 8 hours.

## Automated Windows setup and verification

See `START_HERE_RU.md`. `SETUP.cmd` installs Python dependencies, prompts for local configuration, builds React 18/Tailwind with npm, starts PostgreSQL via Docker Compose (or explicit SQLite fallback), seeds the demo, and opens the browser. Missing system programs can be installed through winget with consent; restarting may be required. `VERIFY.cmd` produces `VERIFICATION_REPORT.txt` with actual test output, DB dialect, build-file check, five live Gemini evaluations, CRUD/access checks, new overdue-task threshold delivery and operator confirmation, and real Git shortlog. `STOP.cmd` stops the chosen runtime without deleting persisted data. The report is ignored by Git; share only after reviewing it for secrets.
