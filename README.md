# PulseBoard

An open-source, accessible **Service Status & Telemetry Monitor** built with **React**, **TypeScript**, **Python (FastAPI)**, **SQLite (WAL)**, and **Server-Sent Events (SSE)**.

PulseBoard is designed around clean REST API contracts, WCAG 2.1 AA accessibility, lightweight zero-bloat UI performance, and straightforward maintainability.

## Key Features

- **Real-time telemetry streaming (SSE)** — Live status, latency, and incident updates pushed over standard HTTP via `EventSource` with keep-alive heartbeats and bounded per-subscriber queues.
- **Clean REST API (FastAPI + OpenAPI)** — Versioned `/api/v1` endpoints with strict Pydantic v2 validation, structured HTTP status codes (`201`, `204`, `404`, `409`), and auto-generated Swagger docs at `/docs`.
- **Accessibility-first UI (WCAG 2.1 AA)** — Semantic landmarks, skip-to-content link, `aria-live="polite"` update announcements, keyboard-navigable filter tabs, focus-managed modal dialogs, non-color-only status indicators, and automated `axe-core` tests.
- **Fast & lightweight frontend** — Zero heavy UI or charting dependencies; custom CSS design tokens supporting light/dark `prefers-color-scheme`, `prefers-reduced-motion`, and lightweight inline SVG latency sparklines.
- **Durable local storage** — SQLite with Write-Ahead Logging (`WAL`), foreign keys, indexed check history, and realistic seed data on first boot.

## Architecture Overview

```text
+-----------------------------------+       REST (/api/v1/*)       +-----------------------------------+
|  React 19 + TypeScript (Vite)     | ---------------------------> |  FastAPI Application (Python)     |
|  - Accessible Dashboard & Modal   |                              |  - Pydantic v2 Schemas            |
|  - SVG Sparklines & Filter Tabs   | <--------------------------- |  - Repository Layer               |
|  - useEventStream (EventSource)   |    SSE (/api/v1/events)      |  - Async EventBroker (Pub/Sub)    |
+-----------------------------------+                              +-----------------+-----------------+
                                                                                     |
                                                                                     v
                                                                   +-----------------------------------+
                                                                   |  SQLite (WAL Mode)                |
                                                                   |  services / health_checks /       |
                                                                   |  incidents                        |
                                                                   +-----------------------------------+
```

For a deeper explanation of design decisions, trade-offs, and production scaling paths, see [ARCHITECTURE.md](./ARCHITECTURE.md).

## Quickstart

### 1. Run the Backend (Python / FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API Health: `http://127.0.0.1:8000/api/v1/health`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

### 2. Run the Frontend (React / TypeScript)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

## Running Tests

### Backend Tests (`pytest`)
```bash
cd backend
source .venv/bin/activate
pytest
```

### Frontend Unit & Accessibility Tests (`vitest` + `axe-core`)
```bash
cd frontend
npm run typecheck
npm test
npm run build
```

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service health and active SSE subscriber count |
| `GET` | `/api/v1/dashboard` | Aggregated metrics, services, and incidents snapshot |
| `GET` | `/api/v1/services` | List services (filterable by `status`, `category`, `q`) |
| `POST` | `/api/v1/services` | Register a new monitored service |
| `PATCH` | `/api/v1/services/{id}/status` | Record a status & latency check |
| `POST` | `/api/v1/services/{id}/probe` | Run a synthetic probe and broadcast via SSE |
| `DELETE` | `/api/v1/services/{id}` | Remove a service and cascade delete history |
| `GET` | `/api/v1/services/{id}/checks` | Retrieve recent health check history |
| `GET` | `/api/v1/incidents` | List incidents (`active_only=true` optional) |
| `POST` | `/api/v1/incidents` | Open a new incident |
| `PATCH` | `/api/v1/incidents/{id}` | Transition incident state (`investigating` -> `resolved`) |
| `GET` | `/api/v1/events/stream` | Server-Sent Events stream for real-time updates |

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](./CONTRIBUTING.md) before opening a pull request.

## License

MIT — see [LICENSE](./LICENSE).
