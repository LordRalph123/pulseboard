from __future__ import annotations

import random
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app import repository
from app.database import init_db
from app.events import broker
from app.schemas import (
    CheckRecord,
    DashboardSnapshot,
    IncidentCreate,
    IncidentRecord,
    IncidentUpdate,
    ServiceCreate,
    ServiceStatus,
    ServiceStatusUpdate,
    ServiceSummary,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db(seed=True)
    yield


app = FastAPI(
    title="PulseBoard API",
    version="1.0.0",
    description="Open-source accessible service status, telemetry, and incident REST API with Server-Sent Events.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


@app.get("/api/v1/health", tags=["Health"])
def health_check() -> Dict[str, object]:
    return {
        "status": "ok",
        "version": app.version,
        "sse_subscribers": broker.subscriber_count,
    }


@app.get("/api/v1/dashboard", response_model=DashboardSnapshot, tags=["Dashboard"])
def get_dashboard() -> DashboardSnapshot:
    return repository.get_dashboard_snapshot()


@app.get("/api/v1/services", response_model=List[ServiceSummary], tags=["Services"])
def list_services(
    service_status: Optional[ServiceStatus] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None, max_length=80),
) -> List[ServiceSummary]:
    return repository.list_services(status=service_status, category=category, search=q)


@app.post(
    "/api/v1/services",
    response_model=ServiceSummary,
    status_code=status.HTTP_201_CREATED,
    tags=["Services"],
)
async def create_service(payload: ServiceCreate) -> ServiceSummary:
    try:
        created = repository.create_service(payload)
    except repository.DuplicateSlugError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    await broker.publish("service.created", created.model_dump())
    return created


@app.get("/api/v1/services/{service_id}", response_model=ServiceSummary, tags=["Services"])
def get_service(service_id: int) -> ServiceSummary:
    try:
        return repository.get_service(service_id)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.patch(
    "/api/v1/services/{service_id}/status",
    response_model=ServiceSummary,
    tags=["Services"],
)
async def update_service_status(
    service_id: int, payload: ServiceStatusUpdate
) -> ServiceSummary:
    try:
        updated = repository.record_service_check(service_id, payload)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await broker.publish("service.updated", updated.model_dump())
    return updated


@app.post(
    "/api/v1/services/{service_id}/probe",
    response_model=ServiceSummary,
    tags=["Services"],
)
async def simulate_service_probe(service_id: int) -> ServiceSummary:
    """Runs a synthetic latency probe and broadcasts the new telemetry point via SSE."""
    try:
        current = repository.get_service(service_id)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    jitter = random.randint(-12, 18)
    base_latency = max(15, current.latency_ms + jitter)
    next_status: ServiceStatus = current.status
    if current.status == "degraded" and base_latency < 180:
        next_status = "operational"
    elif current.status == "operational" and base_latency > 250:
        next_status = "degraded"

    updated = repository.record_service_check(
        service_id,
        ServiceStatusUpdate(status=next_status, latency_ms=base_latency),
    )
    await broker.publish("service.updated", updated.model_dump())
    return updated


@app.delete(
    "/api/v1/services/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Services"],
)
async def delete_service(service_id: int) -> Response:
    try:
        repository.delete_service(service_id)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await broker.publish("service.deleted", {"id": service_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/api/v1/services/{service_id}/checks",
    response_model=List[CheckRecord],
    tags=["Services"],
)
def get_service_checks(
    service_id: int, limit: int = Query(default=20, ge=1, le=100)
) -> List[CheckRecord]:
    try:
        return repository.list_service_checks(service_id, limit=limit)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.get("/api/v1/incidents", response_model=List[IncidentRecord], tags=["Incidents"])
def list_incidents(active_only: bool = Query(default=False)) -> List[IncidentRecord]:
    return repository.list_incidents(active_only=active_only)


@app.post(
    "/api/v1/incidents",
    response_model=IncidentRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["Incidents"],
)
async def create_incident(payload: IncidentCreate) -> IncidentRecord:
    try:
        incident = repository.create_incident(payload)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await broker.publish("incident.created", incident.model_dump())
    return incident


@app.patch(
    "/api/v1/incidents/{incident_id}",
    response_model=IncidentRecord,
    tags=["Incidents"],
)
async def update_incident(incident_id: int, payload: IncidentUpdate) -> IncidentRecord:
    try:
        incident = repository.update_incident(incident_id, payload)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await broker.publish("incident.updated", incident.model_dump())
    return incident


@app.get("/api/v1/events/stream", tags=["Events"])
async def stream_events() -> StreamingResponse:
    """Server-Sent Events (SSE) stream pushing live telemetry and incident changes."""
    return StreamingResponse(
        broker.subscribe(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
