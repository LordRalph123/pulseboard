from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, HttpUrl

ServiceStatus = Literal["operational", "degraded", "outage"]
IncidentSeverity = Literal["minor", "major", "critical"]
IncidentState = Literal["investigating", "identified", "monitoring", "resolved"]


class ServiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80, description="Display name of the service")
    slug: str = Field(
        ...,
        min_length=2,
        max_length=60,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="URL-safe unique identifier (kebab-case)",
    )
    endpoint_url: HttpUrl = Field(..., description="Health check URL for the service")
    category: str = Field(default="Core API", min_length=2, max_length=40)
    description: str = Field(default="", max_length=240)


class ServiceStatusUpdate(BaseModel):
    status: ServiceStatus
    latency_ms: int = Field(..., ge=0, le=60000, description="Observed response time in milliseconds")
    note: Optional[str] = Field(default=None, max_length=200)


class CheckRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    status: ServiceStatus
    latency_ms: int
    checked_at: str


class ServiceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    endpoint_url: str
    category: str
    description: str
    status: ServiceStatus
    latency_ms: int
    uptime_pct: float
    recent_latencies: List[int]
    updated_at: str


class IncidentCreate(BaseModel):
    service_id: int = Field(..., ge=1)
    title: str = Field(..., min_length=4, max_length=140)
    severity: IncidentSeverity = "minor"
    summary: str = Field(..., min_length=4, max_length=500)


class IncidentUpdate(BaseModel):
    state: IncidentState
    summary: Optional[str] = Field(default=None, min_length=4, max_length=500)


class IncidentRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    service_name: str
    title: str
    severity: IncidentSeverity
    state: IncidentState
    summary: str
    created_at: str
    updated_at: str


class OverviewMetrics(BaseModel):
    total_services: int
    operational_count: int
    degraded_count: int
    outage_count: int
    average_latency_ms: float
    overall_uptime_pct: float
    active_incidents: int
    system_status: ServiceStatus


class DashboardSnapshot(BaseModel):
    metrics: OverviewMetrics
    services: List[ServiceSummary]
    incidents: List[IncidentRecord]
