import type { ServiceStatus, ServiceSummary } from "../types/telemetry";
import { LatencySparkline } from "./LatencySparkline";

interface ServiceCardProps {
  service: ServiceSummary;
  busy: boolean;
  onProbe: (serviceId: number) => void;
  onSetStatus: (serviceId: number, status: ServiceStatus) => void;
  onDelete: (serviceId: number) => void;
}

const STATUS_SYMBOL: Record<ServiceStatus, string> = {
  operational: "●",
  degraded: "▲",
  outage: "■",
};

export function ServiceCard({
  service,
  busy,
  onProbe,
  onSetStatus,
  onDelete,
}: ServiceCardProps) {
  return (
    <li className="service-card">
      <div className="service-card-header">
        <div>
          <h3 className="service-title">{service.name}</h3>
          <p className="service-meta">
            {service.category} · {service.endpoint_url}
          </p>
        </div>
        <span className={`badge badge--${service.status}`}>
          <span aria-hidden="true">{STATUS_SYMBOL[service.status]}</span>
          {service.status}
        </span>
      </div>

      {service.description && (
        <p className="service-description">{service.description}</p>
      )}

      <div className="service-metrics-row">
        <div className="metric-stats">
          <div>
            <span>Uptime</span>
            <strong>{service.uptime_pct.toFixed(1)}%</strong>
          </div>
          <div>
            <span>Latency</span>
            <strong>{service.latency_ms} ms</strong>
          </div>
        </div>

        <LatencySparkline
          values={service.recent_latencies}
          status={service.status}
          serviceName={service.name}
        />
      </div>

      <div className="service-actions" role="group" aria-label={`Actions for ${service.name}`}>
        <button
          type="button"
          className="btn btn-sm"
          disabled={busy}
          onClick={() => onProbe(service.id)}
        >
          Run probe
        </button>

        {service.status !== "operational" && (
          <button
            type="button"
            className="btn btn-sm"
            disabled={busy}
            onClick={() => onSetStatus(service.id, "operational")}
          >
            Mark operational
          </button>
        )}

        {service.status !== "degraded" && (
          <button
            type="button"
            className="btn btn-sm"
            disabled={busy}
            onClick={() => onSetStatus(service.id, "degraded")}
          >
            Simulate degraded
          </button>
        )}

        <button
          type="button"
          className="btn btn-sm btn-danger"
          disabled={busy}
          onClick={() => onDelete(service.id)}
          aria-label={`Remove ${service.name}`}
        >
          Remove
        </button>
      </div>
    </li>
  );
}
