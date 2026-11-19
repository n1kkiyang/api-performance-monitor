# API Performance Monitor

[![CI](https://github.com/nikkiyang677-source/api-performance-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/nikkiyang677-source/api-performance-monitor/actions/workflows/ci.yml)

A self-hosted uptime and latency monitor. Add any HTTP endpoint, and a background
checker requests it on a schedule, records the status code and response time, and
turns the history into uptime, p95 latency, and time-series charts.

Built with **FastAPI**, **PostgreSQL**, and **React**.

![Dashboard listing four monitors with status, 24-hour uptime, average and p95 latency](docs/screenshots/dashboard.jpg)

![Monitor detail page: 7-day stats, response-time chart with failure markers, and an uptime strip showing a 90-minute outage](docs/screenshots/monitor-detail.jpg)

*Screenshots use the bundled demo data (`make demo`).*

## Features

- **Scheduled checks** with a per-monitor interval (10 s to 1 h), run concurrently with a configurable limit
- **Smart failure handling**: network errors, timeouts, and 5xx responses are retried once before counting as down; 4xx responses are not
- **Success rules**: optional expected status code, and a latency threshold that marks slow-but-working checks as **Slow**
- **History and stats**: uptime %, average / min / max / **p95** latency over 1 hour to 30 days
- **Charts on a real time axis**: PostgreSQL buckets raw checks into at most ~120 points, so a 30-day chart is as fast as a 1-hour one; an uptime strip shades each slot by its share of failed checks
- **Edit, pause, and resume** monitors without losing history
- **Shareable URLs** for every page and time range (`/monitors/3?range=7d`)
- **Automatic data retention** (30 days by default)
- **Security**: SSRF protection (private/internal targets are blocked, including via DNS and redirects), optional password protection, error responses that never leak internals
- **150 automated tests** (pytest + Vitest) and CI on every push and pull request

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, httpx, Pydantic |
| Database | PostgreSQL 17 |
| Frontend | React 19, React Router, Recharts, Vite |
| Testing | pytest, Vitest, Testing Library |
| Tooling | GitHub Actions, oxlint, Docker (optional deployment) |

## Architecture

```mermaid
flowchart LR
    Browser["React dashboard<br/>(browser)"] -- "JSON over HTTP<br/>/api/..." --> API

    subgraph Backend["FastAPI process"]
        API["REST API<br/>monitors, results, stats"]
        Checker["Background checker<br/>(asyncio loop)"]
        Cleanup["Retention cleanup<br/>(hourly)"]
    end

    API <--> DB[("PostgreSQL")]
    Checker -- "find due monitors,<br/>save results" --> DB
    Cleanup -- "delete results<br/>older than 30 days" --> DB
    Checker -- "HTTP requests<br/>(SSRF-guarded)" --> Targets["Monitored APIs"]
```

The checker runs **inside** the FastAPI process as an `asyncio` task started by the
app's lifespan handler, which keeps local setup to a single process. Every few seconds it:

1. Reads which active monitors are due, from `monitors.last_checked_at` (no scan of the results table).
2. Checks them concurrently, limited by an `asyncio.Semaphore`, retrying temporary failures once.
3. Judges each response against the monitor's rules, saves the results in one transaction, and logs only **state changes** (UP → DOWN → UP).

## Getting started

**Prerequisites:** Python 3.13, Node.js 22, PostgreSQL 17 (on macOS: `brew install postgresql@17`).

```bash
# 1. Database
brew services start postgresql@17
createdb api_monitor

# 2. Backend (http://localhost:8000, API docs at /docs)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
fastapi dev app/main.py

# 3. Frontend, in a second terminal (http://localhost:5173)
cd frontend
npm install
npm run dev
```

Database migrations run automatically when the backend starts.

### Try it with demo data

```bash
make demo
```

This creates a separate `api_monitor_demo` database with a week of generated history
(including an outage and a slow period) and serves the app at http://localhost:8001.
Your real data is never touched.

## Running tests

```bash
make test
```

This runs the backend tests, frontend tests, lint, and a check that the SQLAlchemy models
and Alembic migrations match. Backend tests use a separate `api_monitor_test` database
(`createdb api_monitor_test` once) and never touch real data. Network calls are faked
with `httpx.MockTransport`, so the tests are fast and deterministic.

CI runs the same checks on GitHub Actions, against a fresh PostgreSQL service container.

## Project structure

```
backend/
  app/
    main.py            App setup: lifespan, middleware, error handlers, routes
    config.py          Settings from environment variables / .env
    models.py          SQLAlchemy tables
    schemas.py         Pydantic request/response models
    auth.py            Optional HTTP Basic Auth
    spa.py             Serves the built React app, including deep links
    routers/           API endpoints (monitors, results, stats, time series)
    services/
      checker.py       Background checks: scheduling, retries, concurrency
      url_safety.py    SSRF protection
      stats.py         Shared stats queries
      cleanup.py       Data retention
  migrations/          Alembic migrations
  scripts/seed_demo.py Demo data generator
  tests/               pytest suite
frontend/
  src/
    pages/             Dashboard, MonitorDetail
    components/        Chart, uptime strip, form, table, status badge
    api/client.js      The only module that talks to the backend
.github/workflows/     CI
```

## API overview

Interactive documentation is generated by FastAPI at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/monitors` | List monitors |
| `POST` | `/api/monitors` | Create a monitor |
| `GET` / `PATCH` / `DELETE` | `/api/monitors/{id}` | Read, edit (incl. pause), delete |
| `GET` | `/api/monitors/summary?hours=24` | Every monitor with its stats, in one request |
| `GET` | `/api/monitors/{id}/stats?hours=24` | Uptime and latency stats |
| `GET` | `/api/monitors/{id}/timeseries?hours=24` | Bucketed chart data |
| `GET` | `/api/monitors/{id}/results?limit=&since=&until=` | Raw check results |
| `GET` | `/health` | Liveness and database check (public) |

## Design decisions

- **Aggregation happens in PostgreSQL.** Stats use one `GROUP BY` query with `percentile_cont` for p95. Charts use `generate_series` + `date_bin` so empty time slots (e.g. the server was off) appear as honest gaps instead of being silently skipped.
- **A slow check still counts as up.** "Degraded" is recorded separately, so uptime stays a measure of availability and latency problems remain visible.
- **Retries only for failures that are likely temporary.** A 404 won't fix itself in two seconds; a timeout or 503 often will. The result records how many attempts were needed, so flaky endpoints are still visible.
- **SSRF is checked at two levels.** Saving a monitor rejects obvious private targets for fast feedback; every request and redirect is checked again after DNS resolution, since a public-looking hostname can point at `127.0.0.1` and a public site can redirect to a metadata endpoint.
- **Schema changes go through Alembic**, and both CI and `make test` fail if the models and migrations diverge.

## Known limitations

- The checker runs in the web process, so the app must run with **one worker**; scaling out would mean moving it to a separate worker with a shared lock.
- DNS is resolved by the SSRF guard and again by the HTTP client, which leaves a small window for DNS rebinding. Fully closing it requires pinning the resolved IP for the connection.
- Checks run from a single location, so the monitor's own network problems look like target failures.

## Roadmap

- Alerts (email / Discord / Slack webhooks) when a monitor goes down or recovers
- Incident history with time-to-recovery
- Response-body assertions, custom headers, and SSL certificate expiry checks
