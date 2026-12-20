export type ServiceStatus = "operational" | "degraded" | "outage";

export type IncidentSeverity = "minor" | "major" | "critical";

export type IncidentState =
  | "investigating"
  | "identified"
  | "monitoring"
  | "resolved";

export interface ServiceSummary {
  id: number;
  name: string;
  slug: string;
  endpoint_url: string;
  category: string;
  description: string;
  status: ServiceStatus;
  latency_ms: number;
  uptime_pct: number;
  recent_latencies: number[];
  updated_at: string;
}

export interface IncidentRecord {
  id: number;
  service_id: number;
  service_name: string;
  title: string;
  severity: IncidentSeverity;
  state: IncidentState;
  summary: string;
  created_at: string;
  updated_at: string;
}

export interface OverviewMetrics {
  total_services: number;
  operational_count: number;
  degraded_count: number;
  outage_count: number;
  average_latency_ms: number;
  overall_uptime_pct: number;
  active_incidents: number;
  system_status: ServiceStatus;
}

export interface DashboardSnapshot {
  metrics: OverviewMetrics;
  services: ServiceSummary[];
  incidents: IncidentRecord[];
}

export interface CreateServiceInput {
  name: string;
  slug: string;
  endpoint_url: string;
  category: string;
  description: string;
}

export interface UpdateServiceStatusInput {
  status: ServiceStatus;
  latency_ms: number;
  note?: string;
}

export interface CreateIncidentInput {
  service_id: number;
  title: string;
  severity: IncidentSeverity;
  summary: string;
}
