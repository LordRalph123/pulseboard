import type { ServiceStatus } from "../types/telemetry";

interface LatencySparklineProps {
  values: number[];
  status: ServiceStatus;
  serviceName: string;
}

const STROKE_BY_STATUS: Record<ServiceStatus, string> = {
  operational: "var(--status-operational-fg)",
  degraded: "var(--status-degraded-fg)",
  outage: "var(--status-outage-fg)",
};

/**
 * Lightweight, zero-dependency SVG sparkline with full screen-reader summary.
 */
export function LatencySparkline({
  values,
  status,
  serviceName,
}: LatencySparklineProps) {
  const safeValues = values.length > 0 ? values : [0];
  const width = 140;
  const height = 34;
  const padding = 4;

  const min = Math.min(...safeValues);
  const max = Math.max(...safeValues);
  const span = Math.max(max - min, 1);

  const points = safeValues
    .map((val, idx) => {
      const x =
        safeValues.length === 1
          ? width / 2
          : padding + (idx / (safeValues.length - 1)) * (width - padding * 2);
      const y =
        height - padding - ((val - min) / span) * (height - padding * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  const latest = safeValues[safeValues.length - 1];
  const ariaLabel = `${serviceName} recent latency trend: minimum ${min}ms, maximum ${max}ms, latest ${latest}ms`;

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={ariaLabel}
    >
      <polyline
        fill="none"
        stroke={STROKE_BY_STATUS[status]}
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  );
}
