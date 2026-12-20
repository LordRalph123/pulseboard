from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "pulseboard.db"


def get_db_path() -> str:
    return os.environ.get("PULSEBOARD_DB_PATH", str(DEFAULT_DB_PATH))


@contextmanager
def get_connection(db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None, seed: bool = True) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                slug TEXT NOT NULL UNIQUE,
                endpoint_url TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Core API',
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'operational'
                    CHECK (status IN ('operational', 'degraded', 'outage')),
                latency_ms INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS health_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER NOT NULL,
                status TEXT NOT NULL
                    CHECK (status IN ('operational', 'degraded', 'outage')),
                latency_ms INTEGER NOT NULL,
                checked_at TEXT NOT NULL,
                FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_health_checks_service_time
                ON health_checks(service_id, checked_at DESC);

            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                severity TEXT NOT NULL
                    CHECK (severity IN ('minor', 'major', 'critical')),
                state TEXT NOT NULL DEFAULT 'investigating'
                    CHECK (state IN ('investigating', 'identified', 'monitoring', 'resolved')),
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
            );
            """
        )

        if seed:
            count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
            if count == 0:
                _seed_initial_data(conn)


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc)

    seed_services = [
        (
            "Authentication Gateway",
            "auth-gateway",
            "https://auth.example.org/health",
            "Core API",
            "OIDC token issuance, session validation, and SSO federation.",
            "operational",
            42,
            [38, 41, 45, 39, 44, 40, 43, 41, 46, 42],
        ),
        (
            "Package Registry CDN",
            "package-cdn",
            "https://packages.example.org/healthz",
            "Edge & Delivery",
            "Global artifact mirror and signed package metadata distribution.",
            "operational",
            28,
            [26, 29, 31, 25, 27, 30, 28, 29, 27, 28],
        ),
        (
            "Telemetry Ingestion Pipeline",
            "telemetry-ingest",
            "https://ingest.example.org/v1/health",
            "Data & Events",
            "Asynchronous event streaming workers and metrics aggregation.",
            "degraded",
            318,
            [95, 102, 118, 145, 210, 265, 290, 340, 305, 318],
        ),
        (
            "Documentation Portal",
            "docs-portal",
            "https://docs.example.org/status",
            "Web Frontend",
            "Static & SSR developer documentation, search index, and guides.",
            "operational",
            54,
            [51, 55, 53, 58, 52, 50, 56, 54, 53, 54],
        ),
        (
            "Build Artifact Workers",
            "build-workers",
            "https://builds.example.org/health",
            "Compute",
            "Distributed Linux & WebAssembly container build fleet.",
            "operational",
            86,
            [82, 88, 91, 84, 79, 85, 89, 87, 83, 86],
        ),
    ]

    service_ids = {}
    for name, slug, url, category, desc, status, latency, history in seed_services:
        updated_at = now.isoformat()
        cursor = conn.execute(
            """
            INSERT INTO services (name, slug, endpoint_url, category, description, status, latency_ms, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, slug, url, category, desc, status, latency, updated_at),
        )
        service_id = cursor.lastrowid
        service_ids[slug] = service_id

        for idx, lat in enumerate(history):
            check_time = (now - timedelta(minutes=(len(history) - idx) * 5)).isoformat()
            check_status = "degraded" if (slug == "telemetry-ingest" and lat >= 250) else "operational"
            conn.execute(
                """
                INSERT INTO health_checks (service_id, status, latency_ms, checked_at)
                VALUES (?, ?, ?, ?)
                """,
                (service_id, check_status, lat, check_time),
            )

    conn.execute(
        """
        INSERT INTO incidents (service_id, title, severity, state, summary, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            service_ids["telemetry-ingest"],
            "Elevated ingestion latency in eu-west partition",
            "minor",
            "monitoring",
            "Consumer lag increased after a traffic spike; autoscaling workers added and p95 latency is recovering.",
            (now - timedelta(minutes=35)).isoformat(),
            (now - timedelta(minutes=8)).isoformat(),
        ),
    )
