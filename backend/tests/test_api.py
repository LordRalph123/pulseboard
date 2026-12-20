from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.database import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    db_file = tmp_path / "test_pulseboard.db"
    os.environ["PULSEBOARD_DB_PATH"] = str(db_file)
    init_db(str(db_file), seed=True)
    with TestClient(app) as test_client:
        yield test_client
    os.environ.pop("PULSEBOARD_DB_PATH", None)


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "1.0.0"


def test_dashboard_returns_seeded_metrics_services_and_incidents(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["metrics"]["total_services"] == 5
    assert data["metrics"]["active_incidents"] == 1
    assert data["metrics"]["system_status"] == "degraded"
    assert len(data["services"]) == 5
    assert len(data["incidents"]) == 1


def test_service_lifecycle_crud_and_duplicate_slug(client: TestClient) -> None:
    payload = {
        "name": "Billing Webhook",
        "slug": "billing-webhook",
        "endpoint_url": "https://billing.example.org/health",
        "category": "Core API",
        "description": "Stripe webhook verification and invoice events.",
    }
    create_res = client.post("/api/v1/services", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["slug"] == "billing-webhook"
    assert created["status"] == "operational"
    service_id = created["id"]

    # Duplicate slug should return 409 Conflict
    dup_res = client.post("/api/v1/services", json=payload)
    assert dup_res.status_code == 409

    # Update status and verify check history grows
    patch_res = client.patch(
        f"/api/v1/services/{service_id}/status",
        json={"status": "degraded", "latency_ms": 275},
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["status"] == "degraded"
    assert updated["latency_ms"] == 275
    assert updated["uptime_pct"] == 75.0

    checks_res = client.get(f"/api/v1/services/{service_id}/checks")
    assert checks_res.status_code == 200
    assert len(checks_res.json()) == 2

    # Probe endpoint records a new check
    probe_res = client.post(f"/api/v1/services/{service_id}/probe")
    assert probe_res.status_code == 200
    assert len(client.get(f"/api/v1/services/{service_id}/checks").json()) == 3

    # Delete service
    del_res = client.delete(f"/api/v1/services/{service_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/services/{service_id}").status_code == 404


def test_incident_creation_and_resolution(client: TestClient) -> None:
    services = client.get("/api/v1/services").json()
    target_id = services[0]["id"]

    create_res = client.post(
        "/api/v1/incidents",
        json={
            "service_id": target_id,
            "title": "Elevated 502 responses from edge proxy",
            "severity": "major",
            "summary": "Investigating upstream TLS handshake timeouts.",
        },
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    resolve_res = client.patch(
        f"/api/v1/incidents/{incident_id}",
        json={"state": "resolved", "summary": "TLS certificate chain rotated."},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["state"] == "resolved"
