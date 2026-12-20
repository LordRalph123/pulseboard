import type { IncidentRecord, IncidentState } from "../types/telemetry";

interface IncidentPanelProps {
  incidents: IncidentRecord[];
  busy: boolean;
  onUpdateState: (incidentId: number, state: IncidentState) => void;
}

export function IncidentPanel({
  incidents,
  busy,
  onUpdateState,
}: IncidentPanelProps) {
  return (
    <aside className="panel" aria-labelledby="incidents-heading">
      <h2 id="incidents-heading">Incident timeline</h2>
      {incidents.length === 0 ? (
        <p className="service-description">
          No incidents recorded. All monitored systems are operating normally.
        </p>
      ) : (
        <ul className="incident-list">
          {incidents.map((incident) => {
            const isResolved = incident.state === "resolved";
            return (
              <li key={incident.id} className="incident-item">
                <h3>{incident.title}</h3>
                <p className="incident-meta">
                  {incident.service_name} · {incident.severity} ·{" "}
                  <strong>{incident.state}</strong>
                </p>
                <p className="incident-summary">{incident.summary}</p>
                <div>
                  {isResolved ? (
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={busy}
                      onClick={() => onUpdateState(incident.id, "investigating")}
                    >
                      Reopen
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={busy}
                      onClick={() => onUpdateState(incident.id, "resolved")}
                    >
                      Mark resolved
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );
}
