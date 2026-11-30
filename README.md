# SentinelOps – AI On-Call Engineer

SentinelOps is an AI-assisted SRE ("on-call engineer") backend built for the Homingo Hackathon. It watches system metrics and registered applications, records incidents with evidence, asks an LLM (Groq) for a root-cause analysis, proposes remediation, and gates any action behind explicit human approval before verifying recovery.

> **Status:** hackathon prototype. It runs locally against PostgreSQL. It has no authentication on its API and no automated test suite yet (see [Limitations](#limitations)).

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
- PostgreSQL (a local server you can create a database on)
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
| `GROQ_API_KEY` | Yes | Groq LLM access (`ai_engine.py` raises at import without it) |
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
| `/api/recovery` | `POST /verify`, `GET /{incident_id}` |
| `/api/monitored-apps` | `POST /`, `GET /`, `GET`/`PATCH`/`DELETE /{id}`, `GET /{id}/health`, `GET /{id}/history` |

## Testing

There is currently **no automated test suite**: `tests/` contains only an empty `__init__.py`. The `test_*.py` files in the project root and `database/test_connection.py` are **manual connectivity scripts**. They run on import, call real external services or your database, and are not pytest tests:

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

- No authentication or authorisation on the API (`core/security.py` has a helper that is not wired into any route).
- Several legacy root-level modules use local `.jsonl` / `.log` files in the working directory; these runtime files are git-ignored.
- Only the read-only `MEMORY_DIAGNOSTICS` action is executable.
- No automated tests.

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
