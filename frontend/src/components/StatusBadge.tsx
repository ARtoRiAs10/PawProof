import { statusLabel } from "@/lib/format";

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge status-${status}`}>{statusLabel(status)}</span>;
}

export function RiskBadge({ risk }: { risk: string }) {
  return (
    <span className={`badge risk-${risk}`} aria-label={`Risk level: ${risk}`}>
      Risk: {risk}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  return <span className={`badge severity-${severity}`}>{severity}</span>;
}
