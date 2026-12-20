# Architecture & Design Decisions

This document explains how PulseBoard is structured, why specific technical choices were made, and how the system can evolve for larger production deployments.

## 1. Layered Backend Design

The FastAPI backend separates concerns into four focused modules:

- **`app/schemas.py`** — Defines the public REST contract using Pydantic v2. Request validation (e.g., kebab-case slugs, valid HTTP URLs, bounded latency ranges) happens at the HTTP boundary before touching the database.
- **`app/database.py`** — Owns SQLite connection lifecycle, foreign-key enforcement, WAL mode, schema creation, and idempotent seeding.
- **`app/repository.py`** — Encapsulates SQL queries, uptime aggregation, and domain exceptions (`NotFoundError`, `DuplicateSlugError`), keeping route handlers thin and free of raw SQL.
- **`app/events.py`** — Implements an in-process asynchronous pub/sub `EventBroker` backed by bounded `asyncio.Queue` instances per client.
- **`app/main.py`** — Maps HTTP routes to repository operations, translates domain exceptions into semantic HTTP status codes (`404`, `409`), and publishes events to connected SSE clients.

## 2. Why Server-Sent Events (SSE) Instead of WebSockets?

Status dashboards are predominantly **server-to-client push** workloads:
- SSE runs over standard HTTP/1.1 and HTTP/2, requiring no protocol upgrade and working reliably behind reverse proxies and firewalls.
- The browser's native `EventSource` API handles automatic reconnection out of the box.
- Bounded per-subscriber queues in `EventBroker` provide backpressure: if a slow client's queue fills up, it is evicted cleanly without blocking publishers or other viewers.

## 3. Accessibility & Frontend Performance

- **WCAG 2.1 AA by default**:
  - Skip-to-content link and semantic landmarks (`header`, `main`, `aside`, `footer`).
  - Status badges pair high-contrast colors with distinct geometric shapes (`●`, `▲`, `■`) and explicit text labels so status is never conveyed by color alone.
  - `AddServiceModal` uses `role="dialog"`, `aria-modal="true"`, `Escape` dismissal, initial input focus, and restores focus to the trigger button upon close.
  - Live SSE updates and user actions announce politely through a screen-reader-only `aria-live="polite"` region.
  - `axe-core` runs in the automated test suite (`src/test/App.test.tsx`) to catch accessibility regressions in CI.
- **Performance**:
  - Zero runtime UI library or charting library overhead — inline SVG sparklines and custom CSS tokens keep the production bundle tiny.
  - Derived filtering is memoized with `useMemo`, and CSS respects `prefers-reduced-motion` and `prefers-color-scheme`.

## 4. Reliability & Scaling Path

PulseBoard uses SQLite + an in-process event broker so contributors can run the full stack in seconds with zero external infrastructure. In a multi-instance production deployment:

1. **Data Store**: Swap `app/database.py` + `app/repository.py` to PostgreSQL (with connection pooling and time-series partitioning or TimescaleDB for `health_checks`).
2. **Event Fan-out**: Replace the in-process `EventBroker` with **Redis Pub/Sub** or **NATS** so SSE clients connected to any API replica receive every event.
3. **Active Probing**: Offload periodic health checks to a dedicated worker pool (e.g., Celery, Go workers, or scheduled jobs) that writes checks to the database and publishes events to the broker.
4. **Observability**: Add structured JSON logging, Prometheus metrics (request latency, active SSE connections, probe failures), and OpenTelemetry tracing.
