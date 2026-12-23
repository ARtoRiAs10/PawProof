import { SeverityBadge } from "./StatusBadge";

export type Finding = {
  id: number;
  check_type: string;
  severity: string;
  message: string;
  details: Record<string, unknown>;
};

export function FindingsList({ findings }: { findings: Finding[] }) {
  if (!findings.length) {
    return <p className="muted">No checks were flagged.</p>;
  }
  return (
    <ul className="findings-list">
      {findings.map((f) => {
        const reasons = Array.isArray(f.details?.reasons) ? (f.details.reasons as string[]) : [];
        return (
          <li key={f.id} className={`finding finding-${f.severity}`}>
            <div className="finding-head">
              <SeverityBadge severity={f.severity} />
              <span className="finding-type">{f.check_type.replaceAll("_", " ")}</span>
            </div>
            <p>{f.message}</p>
            {reasons.length > 0 && (
              <ul className="finding-reasons">
                {reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            )}
          </li>
        );
      })}
    </ul>
  );
}
