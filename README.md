# SentinelOps – AI On-Call Engineer

SentinelOps is an AI-assisted SRE ("on-call engineer") backend built for the Homingo Hackathon. It watches system metrics and registered applications, records incidents with evidence, asks an LLM (Groq) for a root-cause analysis, proposes remediation, and gates any action behind explicit human approval before verifying recovery.

> **Status:** hackathon prototype. It runs locally against PostgreSQL. API access is protected by role-based API keys (see [Authentication](#authentication-breaking-change)) and the backend and frontend have automated test suites (see [Testing](#testing)). See [Limitations](#limitations) for what is not covered.

## Problem statement

When a service degrades, on-call engineers must detect the problem, gather evidence, work out the cause, decide on a fix, and confirm recovery, often under time pressure. SentinelOps automates the detection, evidence-gathering and analysis steps and keeps a human in the loop for any remediation.

## Key features

All of the following are implemented in this repository:

- **System metrics monitoring** – a background thread (`metrics.py`) samples CPU, RAM and disk (via `psutil`) and records evidence when thresholds are exceeded.
- **Application health monitoring** – register applications (name, health URL, environment, interval) and a background scheduler (`app/monitoring/`) checks them with `httpx` and stores health-check history.
- **Incident management** – create, list, fetch and update the status of incidents; view incident history; attach and read evidence.
- **AI root-cause analysis** – `ai_engine.py` calls Groq (`openai/gpt-oss-20b`) and returns a structured RCA stored as an investigation.
- **Remediation proposals** – create and fetch remediation actions per incident.
- **Human approval workflow** – request, approve or reject an action.
- **Guarded execution** – approved actions are executed through an allow-list. Currently the only allowed action is `MEMORY_DIAGNOSTICS`, which is **read-only** (it collects process memory information).
- **Recovery verification** – re-checks metrics after an action and records whether the system recovered.

## Architecture

```
            ┌──────────────────────────────┐
            │ FastAPI app (main.py)        │
            │  /api/incidents  /api/rca    │
            │  /api/remediation            │
            │  /api/approvals              │
            │  /api/execution              │
            │  /api/recovery               │
            │  /api/monitored-apps         │
            └───────┬──────────────┬───────┘
                    │ services/    │ background tasks (started in lifespan)
                    ▼              ▼
          SQLAlchemy models   metrics.py thread (CPU/RAM/disk)
          + Alembic           app/monitoring scheduler (app health checks)
                    │
                    ▼
               PostgreSQL            Groq API (RCA, ai_engine.py)
```

Request flow: detect → collect evidence → RCA → remediation proposal → approval → guarded execution → recovery verification.

## Technology stack

Python 3.12 · FastAPI · Uvicorn · Pydantic · SQLAlchemy 2.x · Alembic · PostgreSQL (psycopg 3) · Groq SDK · httpx · requests · psutil · python-dotenv

## Project structure

```
SentinelOps/
├── main.py                 # FastAPI entry point (run this)
├── ai_engine.py            # Groq-based RCA
├── metrics.py              # CPU/RAM/disk monitoring loop
├── evidence_collector.py, *_engine.py, incident_*.py, rca_*.py, monitor.py, process_monitor.py
│                           # earlier file-based engines/helpers (read/write local .jsonl files)
├── app.py                  # standalone demo app with /health, /simulate-failure, /recover
├── app/
│   ├── api/                # FastAPI routers
│   └── monitoring/         # health checker, monitoring service, scheduler
├── core/                   # config, logging, exceptions, security helper
├── database/               # SQLAlchemy engine/session, connection test script
├── models/                 # ORM models
├── schemas/                # Pydantic schemas
├── services/               # business logic used by the routers
├── migrations/             # Alembic migrations
├── sample_application/     # sample app to monitor, with failure simulation
├── research_data.txt       # scraped Apache HTTP Server docs (see note below)
├── olostep_research.py     # script that regenerates research_data.txt
├── test_groq.py, test_gemini.py, test_olostep.py   # manual API connectivity scripts
├── requirements.txt        # direct dependencies
├── requirements-lock.txt   # full pip freeze of the tested environment
└── .env.example
```

## Prerequisites

- Python 3.12 (developed and tested with 3.12.6)
- PostgreSQL (a local server you can create a database on). The application itself does not need a specific newer version, but the database-backed tests require **PostgreSQL 13 or newer** (they use `DROP DATABASE ... WITH (FORCE)`)
- Node.js and npm, for the frontend
- A [Groq](https://console.groq.com) API key (required – the application will not start without it)

## Installation

```bash
git clone <your-repository-url>
cd SentinelOps

python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# macOS/Linux:           source .venv/bin/activate

pip install -r requirements.txt
```

## Environment variables

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

Edit `.env`:

| Variable | Required | Purpose |
|---|---|---|
| `ADMIN_API_KEY`, `OPERATOR_API_KEY`, `VIEWER_API_KEY` | Yes | API authentication keys, one per role (see [Authentication](#authentication-breaking-change)). A role whose key is unset cannot authenticate |
| `CORS_ALLOWED_ORIGINS` | No | Comma-separated browser origins allowed to call the API (default: `http://localhost:5173,http://127.0.0.1:5173`) |
| `SSRF_ALLOWED_HOSTS` | No | Hostnames allowed to resolve to private/loopback IPs, e.g. a local demo app (default: none) |
| `DEMO_REMEDIATION_TARGETS` | No | `host:port` pairs the `RESET_DEMO_APP` action may contact (default: `127.0.0.1:9000`) |
| `GROQ_API_KEY` | No | Enables AI root-cause analysis. The app starts without it; `/api/rca/investigate` fails with a clear error until it is set |
| `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` | Yes | PostgreSQL connection (defaults: `postgres`, none, `localhost`, `5432`, `sentinelops`) |
| `OLOSTEP_API_KEY` | No | Only for `olostep_research.py` / `test_olostep.py` |
| `GEMINI_API_KEY` | No | Only for `test_gemini.py` |

`.env` is git-ignored. Never commit real keys.

## PostgreSQL setup

Create an empty database matching `DB_NAME`:

```sql
CREATE DATABASE sentinelops;
```

Optionally verify connectivity (run from the project root):

```bash
python -m database.test_connection
```

## Database migrations

```bash
alembic upgrade head
```

The connection URL is built from your `.env` values in `migrations/env.py`.

## Running the application

From the project root:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

On startup it launches the metrics monitor thread and the application-monitoring scheduler. The default health-check URL in `core/config.py` is `http://127.0.0.1:8000/health`.

### Optional: run the sample application to monitor

```bash
uvicorn sample_application.main:app --port 8001
```

Then register `http://127.0.0.1:8001/health` through `POST /api/monitored-apps/`. The sample app exposes `/health`, `/api/status`, `/api/data`, and `/api/failure-simulation` (GET/POST) and `/api/recovery` (POST) to simulate failures and recovery.

## API documentation

FastAPI generates interactive docs automatically while the server is running:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

Route groups (see the Swagger UI for exact request/response schemas):

| Prefix | Notable routes |
|---|---|
| `/` , `/health` | service status and health |
| `/api/incidents` | `POST /`, `GET /`, `GET /{id}`, `PATCH /{id}/status`, `GET /{id}/history`, `POST`/`GET /{id}/evidence` |
| `/api/rca` | `POST /investigate`, `GET /{incident_id}` |
| `/api/remediation` | `POST /create`, `GET /{incident_id}` |
| `/api/approvals` | `POST /request`, `GET /{id}`, `POST /{id}/approve`, `POST /{id}/reject` |
| `/api/execution` | `POST /execute`, `GET /{id}` |
| `/api/recovery` | `POST /verify`, `GET /{incident_id}` (history; `200` with an empty list when there are no records, `404` only if the incident does not exist) |
| `/api/dashboard` | `GET /overview`, `/applications`, `/incidents`, `/health-history` |
| `/api/monitored-apps` | `POST /`, `GET /`, `GET`/`PATCH`/`DELETE /{id}`, `GET /{id}/health`, `GET /{id}/history` |

### Authentication (breaking change)

Every route except `GET /` and `GET /health` now requires an `X-API-Key` header. The key identifies the caller's role; permissions are enforced server-side. A missing or wrong key returns `401`, an insufficient role returns `403`.

| Role | May do |
|---|---|
| `VIEWER` | All read-only `GET` routes |
| `OPERATOR` | Viewer + create incidents/evidence, change incident status, create remediation actions, request approvals, verify recovery, create/update monitored apps, run RCA |
| `ADMIN` | Operator + approve/reject approvals, execute approved actions, delete monitored apps |

The acting user in audit records (`requested_by`, `decided_by`, `performed_by`) is taken from the authenticated key (`admin` / `operator` / `viewer`). Any such field in a request body is ignored. Migrating clients: generate three keys, set them in `.env`, and send `X-API-Key` on every call.

### Recovery verification and resolving incidents

- `POST /api/recovery/verify` takes only `incident_id`, `execution_id` and an optional `manual_observation`. Recovery is decided from a fresh server-side health check (for incidents linked to a monitored app) or fresh server-side host metrics (for host incidents). The previous client-supplied `before_metrics`, `after_metrics`, `application_healthy` and threshold fields were removed; a manual observation is stored for audit but never counts as proof.
- `PATCH /api/incidents/{id}/status` with `RESOLVED` now returns `409`; resolve by verifying recovery.
- `GET /api/recovery/{incident_id}` remains the recovery-history endpoint.

### Remediation safety

Only the allowlisted action types `MEMORY_DIAGNOSTICS` and `RESET_DEMO_APP` can be created (anything else is rejected with `422`; no shell commands are accepted or generated). Every action requires approval. `RESET_DEMO_APP` may only contact an exact `host:port` in `DEMO_REMEDIATION_TARGETS`, derived from the incident's own monitored application and re-validated at execution time.

### Upgrading an existing database

Migrations add partial unique indexes (one `PENDING` approval per action; one `RUNNING`/`SUCCESS` execution per action). If your database already contains duplicates, `alembic upgrade head` fails and rolls back cleanly (`Key (action_id)=... is duplicated`). Resolve the duplicate rows (e.g. mark the extra approvals `REJECTED`), then re-run.
## Testing

The backend suite lives in `tests/` (pytest). Database-backed tests (concurrency, migrations, recovery, authorization) need a **throwaway PostgreSQL 13+ server** and **explicit** configuration; there are no defaults. The test database is dropped and recreated, so the suite fails closed (`tests/db_safety.py`, covered by `tests/test_db_safety.py`). It refuses to run unless all of the following hold:

- `TEST_DB_NAME`, `TEST_DB_HOST`, `TEST_DB_PORT` and `TEST_DB_USER` are all set (`TEST_DB_PASSWORD` is optional).
- `TEST_DB_NAME` matches `^[a-z][a-z0-9_]*_test$` (for example `sentinelops_test`).
- `TEST_DB_HOST` is a loopback address (`127.0.0.1`, `localhost` or `::1`).
- `TEST_DB_PORT` is a valid non-privileged port and is **never 5432**.

Missing or unsafe settings make the database tests error before any connection is opened. If the settings are valid but no server is reachable on that port, the database tests are skipped. Start an isolated PostgreSQL instance on another port (for example 25432) and run:

```bash
pip install -r requirements.txt pytest
export TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=25432 TEST_DB_USER=postgres TEST_DB_NAME=sentinelops_test  # TEST_DB_PASSWORD optional
python -m pytest
```

Frontend: `cd frontend && npm ci && npm run typecheck && npm test && npm run build`. `npm test` runs Vitest routing/auth/role tests against an in-memory fake backend.
The root-level `test_*.py` files and `database/test_connection.py` are **manual connectivity scripts**. They run on import, call real external services or your database, and are not pytest tests:

```bash
python test_groq.py                  # needs GROQ_API_KEY
python test_olostep.py               # needs OLOSTEP_API_KEY
python test_gemini.py                # needs GEMINI_API_KEY
python -m database.test_connection   # needs PostgreSQL
```

## Research data

`research_data.txt` is a scraped copy of the Apache HTTP Server `core` documentation, produced by `olostep_research.py`. It is read only by `research_engine.py`, which the main FastAPI application does not import. It is kept as project reference data and can be regenerated with `python olostep_research.py` (needs `OLOSTEP_API_KEY`).

## Integrations

| Integration | Status |
|---|---|
| Groq (LLM root-cause analysis) | Implemented and used by the API (`ai_engine.py`) |
| PostgreSQL | Implemented |
| Olostep (web scraping for research data) | Standalone script only (`olostep_research.py`); not part of the API runtime |
| Gemini | Connectivity test script only (`test_gemini.py`); not used by the application |

## Limitations

- Authentication is a static API key per role (`X-API-Key`, configured in `.env`); there are no user accounts, sessions, key rotation or per-user audit identities beyond the three role names.
- Several legacy root-level modules use local `.jsonl` / `.log` files in the working directory; these runtime files are git-ignored.
- Only the allowlisted `MEMORY_DIAGNOSTICS` and `RESET_DEMO_APP` actions are executable.
- Frontend tests run against an in-memory fake backend; there are no browser/end-to-end tests against the real API.

## Team

### Siddhesh — Lead Developer
- Backend development and system implementation
- AI-powered root cause analysis
- Incident monitoring and remediation workflows
- Testing, debugging and deployment

### Tanvi — Co-Developer
- System architecture and technical planning
- Data engineering and database design
- Integration strategy
- Code reviews and validation

## License

No license has been chosen yet. Add a `LICENSE` file before others reuse the code.
