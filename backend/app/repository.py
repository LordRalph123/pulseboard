from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import List, Optional

from app.database import get_connection
from app.schemas import (
    CheckRecord,
    DashboardSnapshot,
    IncidentCreate,
    IncidentRecord,
    IncidentUpdate,
    OverviewMetrics,
    ServiceCreate,
    ServiceStatus,
    ServiceStatusUpdate,
    ServiceSummary,
)


class DuplicateSlugError(Exception):
    """Raised when attempting to create a service with an existing slug."""


class NotFoundError(Exception):
    """Raised when a requested resource does not exist."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_service_summary(conn: sqlite3.Connection, row: sqlite3.Row) -> ServiceSummary:
    checks = conn.execute(
        """
        SELECT status, latency_ms
        FROM health_checks
        WHERE service_id = ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (row["id"],),
    ).fetchall()

    if checks:
        healthy = sum(1 for c in checks if c["status"] == "operational")
        degraded = sum(1 for c in checks if c["status"] == "degraded")
        # Operational counts as 100%, degraded as 50%, outage as 0%
        uptime_pct = round(((healthy + 0.5 * degraded) / len(checks)) * 100.0, 2)
        recent_latencies = [int(c["latency_ms"]) for c in reversed(checks[:12])]
    else:
        uptime_pct = 100.0 if row["status"] == "operational" else 0.0
        recent_latencies = [int(row["latency_ms"])]

    return ServiceSummary(
        id=row["id"],
        name=row["name"],
        slug=row["slug"],
        endpoint_url=row["endpoint_url"],
        category=row["category"],
        description=row["description"],
        status=row["status"],
        latency_ms=row["latency_ms"],
        uptime_pct=uptime_pct,
        recent_latencies=recent_latencies,
        updated_at=row["updated_at"],
    )


def list_services(
    status: Optional[ServiceStatus] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[ServiceSummary]:
    clauses: List[str] = []
    params: List[object] = []

    if status:
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if search:
        clauses.append("(LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(slug) LIKE ?)")
        like = f"%{search.strip().lower()}%"
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM services {where_sql} ORDER BY id ASC",
            params,
        ).fetchall()
        return [_build_service_summary(conn, row) for row in rows]


def get_service(service_id: int, db_path: Optional[str] = None) -> ServiceSummary:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Service {service_id} not found")
        return _build_service_summary(conn, row)


def create_service(payload: ServiceCreate, db_path: Optional[str] = None) -> ServiceSummary:
    now = _utc_now()
    with get_connection(db_path) as conn:
        try:
            cursor = conn.execute(
                """
                INSERT INTO services (name, slug, endpoint_url, category, description, status, latency_ms, updated_at)
                VALUES (?, ?, ?, ?, ?, 'operational', 45, ?)
                """,
                (
                    payload.name.strip(),
                    payload.slug.strip(),
                    str(payload.endpoint_url),
                    payload.category.strip(),
                    payload.description.strip(),
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateSlugError(f"Service slug '{payload.slug}' already exists") from exc

        service_id = int(cursor.lastrowid)
        conn.execute(
            """
            INSERT INTO health_checks (service_id, status, latency_ms, checked_at)
            VALUES (?, 'operational', 45, ?)
            """,
            (service_id, now),
        )
        row = conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
        return _build_service_summary(conn, row)


def record_service_check(
    service_id: int, payload: ServiceStatusUpdate, db_path: Optional[str] = None
) -> ServiceSummary:
    now = _utc_now()
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT id FROM services WHERE id = ?", (service_id,)).fetchone()
        if existing is None:
            raise NotFoundError(f"Service {service_id} not found")

        conn.execute(
            """
            UPDATE services
            SET status = ?, latency_ms = ?, updated_at = ?
            WHERE id = ?
            """,
            (payload.status, payload.latency_ms, now, service_id),
        )
        conn.execute(
            """
            INSERT INTO health_checks (service_id, status, latency_ms, checked_at)
            VALUES (?, ?, ?, ?)
            """,
            (service_id, payload.status, payload.latency_ms, now),
        )
        row = conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
        return _build_service_summary(conn, row)


def delete_service(service_id: int, db_path: Optional[str] = None) -> None:
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM services WHERE id = ?", (service_id,))
        if cursor.rowcount == 0:
            raise NotFoundError(f"Service {service_id} not found")


def list_service_checks(
    service_id: int, limit: int = 20, db_path: Optional[str] = None
) -> List[CheckRecord]:
    with get_connection(db_path) as conn:
        exists = conn.execute("SELECT id FROM services WHERE id = ?", (service_id,)).fetchone()
        if exists is None:
            raise NotFoundError(f"Service {service_id} not found")
        rows = conn.execute(
            """
            SELECT id, service_id, status, latency_ms, checked_at
            FROM health_checks
            WHERE service_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (service_id, limit),
        ).fetchall()
        return [CheckRecord(**dict(row)) for row in rows]


def list_incidents(
    active_only: bool = False, db_path: Optional[str] = None
) -> List[IncidentRecord]:
    where_sql = "WHERE i.state != 'resolved'" if active_only else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT i.*, s.name AS service_name
            FROM incidents i
            JOIN services s ON s.id = i.service_id
            {where_sql}
            ORDER BY i.id DESC
            """
        ).fetchall()
        return [IncidentRecord(**dict(row)) for row in rows]


def create_incident(payload: IncidentCreate, db_path: Optional[str] = None) -> IncidentRecord:
    now = _utc_now()
    with get_connection(db_path) as conn:
        service = conn.execute(
            "SELECT id, name FROM services WHERE id = ?", (payload.service_id,)
        ).fetchone()
        if service is None:
            raise NotFoundError(f"Service {payload.service_id} not found")

        cursor = conn.execute(
            """
            INSERT INTO incidents (service_id, title, severity, state, summary, created_at, updated_at)
            VALUES (?, ?, ?, 'investigating', ?, ?, ?)
            """,
            (
                payload.service_id,
                payload.title.strip(),
                payload.severity,
                payload.summary.strip(),
                now,
                now,
            ),
        )
        incident_id = int(cursor.lastrowid)
        row = conn.execute(
            """
            SELECT i.*, s.name AS service_name
            FROM incidents i
            JOIN services s ON s.id = i.service_id
            WHERE i.id = ?
            """,
            (incident_id,),
        ).fetchone()
        return IncidentRecord(**dict(row))


def update_incident(
    incident_id: int, payload: IncidentUpdate, db_path: Optional[str] = None
) -> IncidentRecord:
    now = _utc_now()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (incident_id,)
        ).fetchone()
        if existing is None:
            raise NotFoundError(f"Incident {incident_id} not found")

        next_summary = payload.summary.strip() if payload.summary else existing["summary"]
        conn.execute(
            """
            UPDATE incidents
            SET state = ?, summary = ?, updated_at = ?
            WHERE id = ?
            """,
            (payload.state, next_summary, now, incident_id),
        )
        row = conn.execute(
            """
            SELECT i.*, s.name AS service_name
            FROM incidents i
            JOIN services s ON s.id = i.service_id
            WHERE i.id = ?
            """,
            (incident_id,),
        ).fetchone()
        return IncidentRecord(**dict(row))


def get_dashboard_snapshot(db_path: Optional[str] = None) -> DashboardSnapshot:
    services = list_services(db_path=db_path)
    incidents = list_incidents(db_path=db_path)

    total = len(services)
    operational = sum(1 for s in services if s.status == "operational")
    degraded = sum(1 for s in services if s.status == "degraded")
    outage = sum(1 for s in services if s.status == "outage")
    avg_latency = round(sum(s.latency_ms for s in services) / total, 1) if total else 0.0
    overall_uptime = round(sum(s.uptime_pct for s in services) / total, 2) if total else 100.0
    active_incidents = sum(1 for i in incidents if i.state != "resolved")

    if outage > 0:
        system_status: ServiceStatus = "outage"
    elif degraded > 0 or active_incidents > 0:
        system_status = "degraded"
    else:
        system_status = "operational"

    metrics = OverviewMetrics(
        total_services=total,
        operational_count=operational,
        degraded_count=degraded,
        outage_count=outage,
        average_latency_ms=avg_latency,
        overall_uptime_pct=overall_uptime,
        active_incidents=active_incidents,
        system_status=system_status,
    )
    return DashboardSnapshot(metrics=metrics, services=services, incidents=incidents)
