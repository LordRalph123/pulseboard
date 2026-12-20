import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import type { DashboardSnapshot } from "../types/telemetry";

const MOCK_SNAPSHOT: DashboardSnapshot = {
  metrics: {
    total_services: 2,
    operational_count: 1,
    degraded_count: 1,
    outage_count: 0,
    average_latency_ms: 175,
    overall_uptime_pct: 92.5,
    active_incidents: 1,
    system_status: "degraded",
  },
  services: [
    {
      id: 1,
      name: "Authentication Gateway",
      slug: "auth-gateway",
      endpoint_url: "https://auth.example.org/health",
      category: "Core API",
      description: "OIDC token issuance and session validation.",
      status: "operational",
      latency_ms: 42,
      uptime_pct: 100,
      recent_latencies: [38, 41, 45, 42],
      updated_at: "2026-12-20T12:00:00Z",
    },
    {
      id: 2,
      name: "Telemetry Ingestion Pipeline",
      slug: "telemetry-ingest",
      endpoint_url: "https://ingest.example.org/v1/health",
      category: "Data & Events",
      description: "Asynchronous event streaming workers.",
      status: "degraded",
      latency_ms: 308,
      uptime_pct: 85,
      recent_latencies: [110, 190, 260, 308],
      updated_at: "2026-12-20T12:00:00Z",
    },
  ],
  incidents: [
    {
      id: 1,
      service_id: 2,
      service_name: "Telemetry Ingestion Pipeline",
      title: "Elevated ingestion latency",
      severity: "minor",
      state: "monitoring",
      summary: "Autoscaling workers added.",
      created_at: "2026-12-20T11:30:00Z",
      updated_at: "2026-12-20T11:55:00Z",
    },
  ],
};

describe("PulseBoard App", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(MOCK_SNAPSHOT), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard metrics, services, and incidents from the REST API", async () => {
    render(<App />);

    expect(
      await screen.findByText("Partial service degradation detected")
    ).toBeInTheDocument();
    expect(screen.getByText("Authentication Gateway")).toBeInTheDocument();
    expect(screen.getByText("Telemetry Ingestion Pipeline")).toBeInTheDocument();
    expect(screen.getByText("Elevated ingestion latency")).toBeInTheDocument();
  });

  it("filters services by status tab and search input", async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText("Authentication Gateway");

    await user.click(screen.getByRole("tab", { name: "Degraded" }));
    expect(screen.queryByText("Authentication Gateway")).not.toBeInTheDocument();
    expect(screen.getByText("Telemetry Ingestion Pipeline")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "All" }));
    await user.type(screen.getByLabelText("Search services"), "OIDC");
    expect(screen.getByText("Authentication Gateway")).toBeInTheDocument();
    expect(
      screen.queryByText("Telemetry Ingestion Pipeline")
    ).not.toBeInTheDocument();
  });

  it("opens and closes the accessible Add Service modal with Escape", async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText("Authentication Gateway");

    await user.click(screen.getByRole("button", { name: "Add service" }));
    expect(
      screen.getByRole("dialog", { name: "Register monitored service" })
    ).toBeInTheDocument();

    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });

  it("has zero automated WCAG accessibility violations (axe-core)", async () => {
    const { container } = render(<App />);
    await screen.findByText("Authentication Gateway");

    // color-contrast requires a real browser canvas/layout engine unavailable in jsdom
    const results = await axe.run(container, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  });
});
