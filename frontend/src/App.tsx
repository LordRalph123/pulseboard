import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiClient } from "./api/client";
import { AddServiceModal } from "./components/AddServiceModal";
import { IncidentPanel } from "./components/IncidentPanel";
import { ServiceCard } from "./components/ServiceCard";
import { useEventStream } from "./hooks/useEventStream";
import type {
  CreateServiceInput,
  DashboardSnapshot,
  IncidentState,
  ServiceStatus,
} from "./types/telemetry";

type StatusFilter = "all" | ServiceStatus;

const STATUS_BANNER_COPY: Record<ServiceStatus, string> = {
  operational: "All monitored systems are operational",
  degraded: "Partial service degradation detected",
  outage: "Active service outage detected",
};

export function App() {
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [announcement, setAnnouncement] = useState("");

  const addBtnRef = useRef<HTMLButtonElement>(null);

  const loadDashboard = useCallback(async () => {
    try {
      const data = await apiClient.getDashboard();
      setSnapshot(data);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load telemetry dashboard"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleStreamEvent = useCallback(
    (eventType: string) => {
      setAnnouncement(`Live update received: ${eventType.replace(".", " ")}`);
      void loadDashboard();
    },
    [loadDashboard]
  );

  const streamState = useEventStream({
    url: apiClient.eventStreamUrl,
    enabled: !loading,
    onEvent: handleStreamEvent,
  });

  const filteredServices = useMemo(() => {
    if (!snapshot) return [];
    const normalizedQuery = searchQuery.trim().toLowerCase();
    return snapshot.services.filter((svc) => {
      if (statusFilter !== "all" && svc.status !== statusFilter) {
        return false;
      }
      if (!normalizedQuery) return true;
      return (
        svc.name.toLowerCase().includes(normalizedQuery) ||
        svc.category.toLowerCase().includes(normalizedQuery) ||
        svc.description.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [snapshot, statusFilter, searchQuery]);

  const handleAddService = async (input: CreateServiceInput) => {
    const created = await apiClient.createService(input);
    setAnnouncement(`Added service ${created.name}`);
    await loadDashboard();
  };

  const handleProbe = async (serviceId: number) => {
    setBusy(true);
    try {
      const updated = await apiClient.probeService(serviceId);
      setAnnouncement(
        `Probe completed for ${updated.name}: ${updated.latency_ms}ms (${updated.status})`
      );
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Probe failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSetStatus = async (serviceId: number, status: ServiceStatus) => {
    setBusy(true);
    try {
      const latency = status === "operational" ? 48 : status === "degraded" ? 290 : 0;
      const updated = await apiClient.updateServiceStatus(serviceId, {
        status,
        latency_ms: latency,
      });
      setAnnouncement(`${updated.name} marked as ${updated.status}`);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Status update failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (serviceId: number) => {
    setBusy(true);
    try {
      await apiClient.deleteService(serviceId);
      setAnnouncement("Service removed from monitoring");
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateIncident = async (
    incidentId: number,
    state: IncidentState
  ) => {
    setBusy(true);
    try {
      const updated = await apiClient.updateIncidentState(incidentId, state);
      setAnnouncement(`Incident "${updated.title}" marked ${updated.state}`);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Incident update failed");
    } finally {
      setBusy(false);
    }
  };

  const handleCloseModal = useCallback(() => {
    setModalOpen(false);
    // Restore focus to the trigger button (WCAG focus management)
    requestAnimationFrame(() => addBtnRef.current?.focus());
  }, []);

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {announcement}
      </div>

      <header className="site-header">
        <div className="container header-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">
              PB
            </div>
            <div>
              <h1>PulseBoard</h1>
              <p>Accessible service status &amp; real-time telemetry</p>
            </div>
          </div>

          <div className="header-actions">
            <span className="stream-pill" aria-label={`Live stream status: ${streamState}`}>
              <span
                className={`stream-dot ${
                  streamState === "live" ? "stream-dot--live" : ""
                }`}
                aria-hidden="true"
              />
              {streamState === "live"
                ? "Live SSE"
                : streamState === "reconnecting"
                ? "Reconnecting"
                : "Connecting"}
            </span>

            <button
              ref={addBtnRef}
              type="button"
              className="btn btn-primary"
              onClick={() => setModalOpen(true)}
            >
              Add service
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="container main-content">
        {error && (
          <div className="form-error" role="alert">
            {error}{" "}
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void loadDashboard()}
            >
              Retry
            </button>
          </div>
        )}

        {loading && !snapshot ? (
          <p role="status">Loading telemetry snapshot...</p>
        ) : snapshot ? (
          <>
            <section
              aria-label="System health summary"
              className={`status-banner status-banner--${snapshot.metrics.system_status}`}
            >
              <h2>{STATUS_BANNER_COPY[snapshot.metrics.system_status]}</h2>
              <span>
                {snapshot.metrics.operational_count} of{" "}
                {snapshot.metrics.total_services} services operational
              </span>
            </section>

            <section aria-label="Key telemetry metrics" className="kpi-grid">
              <div className="kpi-card">
                <p className="kpi-label">Overall uptime</p>
                <p className="kpi-value">
                  {snapshot.metrics.overall_uptime_pct.toFixed(1)}%
                </p>
              </div>
              <div className="kpi-card">
                <p className="kpi-label">Average latency</p>
                <p className="kpi-value">
                  {snapshot.metrics.average_latency_ms} ms
                </p>
              </div>
              <div className="kpi-card">
                <p className="kpi-label">Monitored services</p>
                <p className="kpi-value">{snapshot.metrics.total_services}</p>
              </div>
              <div className="kpi-card">
                <p className="kpi-label">Active incidents</p>
                <p className="kpi-value">{snapshot.metrics.active_incidents}</p>
              </div>
            </section>

            <div className="dashboard-grid">
              <section aria-labelledby="services-heading">
                <h2 id="services-heading" className="sr-only">
                  Monitored services
                </h2>

                <div className="toolbar">
                  <div
                    className="filter-tabs"
                    role="tablist"
                    aria-label="Filter services by status"
                  >
                    {(["all", "operational", "degraded", "outage"] as const).map(
                      (tab) => (
                        <button
                          key={tab}
                          type="button"
                          role="tab"
                          aria-selected={statusFilter === tab}
                          className="filter-tab"
                          onClick={() => setStatusFilter(tab)}
                        >
                          {tab.charAt(0).toUpperCase() + tab.slice(1)}
                        </button>
                      )
                    )}
                  </div>

                  <div>
                    <label htmlFor="service-search" className="sr-only">
                      Search services
                    </label>
                    <input
                      id="service-search"
                      type="search"
                      className="search-input"
                      placeholder="Filter by name or category..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                    />
                  </div>
                </div>

                {filteredServices.length === 0 ? (
                  <div className="panel">
                    <p>No services match the current filter.</p>
                  </div>
                ) : (
                  <ul className="service-list">
                    {filteredServices.map((service) => (
                      <ServiceCard
                        key={service.id}
                        service={service}
                        busy={busy}
                        onProbe={(id) => void handleProbe(id)}
                        onSetStatus={(id, next) => void handleSetStatus(id, next)}
                        onDelete={(id) => void handleDelete(id)}
                      />
                    ))}
                  </ul>
                )}
              </section>

              <IncidentPanel
                incidents={snapshot.incidents}
                busy={busy}
                onUpdateState={(id, state) => void handleUpdateIncident(id, state)}
              />
            </div>
          </>
        ) : null}
      </main>

      <footer className="site-footer">
        <div className="container">
          PulseBoard · Open-source MIT licensed telemetry monitor · Built with
          React, TypeScript &amp; FastAPI
        </div>
      </footer>

      <AddServiceModal
        open={modalOpen}
        onClose={handleCloseModal}
        onSubmit={handleAddService}
      />
    </>
  );
}

export default App;
