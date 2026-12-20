import type {
  CreateIncidentInput,
  CreateServiceInput,
  DashboardSnapshot,
  IncidentRecord,
  IncidentState,
  ServiceSummary,
  UpdateServiceStatusInput,
} from "../types/telemetry";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = (await response.json()) as { detail?: string };
      if (typeof data.detail === "string") {
        detail = data.detail;
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getDashboard: (): Promise<DashboardSnapshot> =>
    request<DashboardSnapshot>("/dashboard"),

  createService: (input: CreateServiceInput): Promise<ServiceSummary> =>
    request<ServiceSummary>("/services", {
      method: "POST",
      body: JSON.stringify(input),
    }),

  updateServiceStatus: (
    serviceId: number,
    input: UpdateServiceStatusInput
  ): Promise<ServiceSummary> =>
    request<ServiceSummary>(`/services/${serviceId}/status`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),

  probeService: (serviceId: number): Promise<ServiceSummary> =>
    request<ServiceSummary>(`/services/${serviceId}/probe`, {
      method: "POST",
    }),

  deleteService: (serviceId: number): Promise<void> =>
    request<void>(`/services/${serviceId}`, {
      method: "DELETE",
    }),

  createIncident: (input: CreateIncidentInput): Promise<IncidentRecord> =>
    request<IncidentRecord>("/incidents", {
      method: "POST",
      body: JSON.stringify(input),
    }),

  updateIncidentState: (
    incidentId: number,
    state: IncidentState
  ): Promise<IncidentRecord> =>
    request<IncidentRecord>(`/incidents/${incidentId}`, {
      method: "PATCH",
      body: JSON.stringify({ state }),
    }),

  eventStreamUrl: `${API_BASE}/events/stream`,
};
