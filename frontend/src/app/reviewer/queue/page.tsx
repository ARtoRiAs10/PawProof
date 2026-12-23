"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatRM } from "@/lib/format";
import type { Campaign } from "@/lib/types";
import { RiskBadge, StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";

export default function ReviewerQueuePage() {
  const { user, loading: authLoading } = useAuth();
  const copy = siteConfig.reviewer;
  const [queue, setQueue] = useState<Campaign[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setQueue(await apiFetch<Campaign[]>("/api/review/queue"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the queue.");
    }
  }, []);

  const isStaff = user?.role === "reviewer" || user?.role === "admin";

  useEffect(() => {
    if (!authLoading && isStaff) void load();
  }, [authLoading, isStaff, load]);

  if (authLoading) return <LoadingState label={siteConfig.common.loading} />;
  if (!isStaff) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <div className="state-card">
          <h1>{copy.queueTitle}</h1>
          <p>{copy.accessDenied}</p>
          <Link href="/login" className="btn btn-primary">
            {siteConfig.nav.login}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container">
      <div className="page-head">
        <h1>{copy.queueTitle}</h1>
        <p className="muted">{copy.queueSubtitle}</p>
      </div>
      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : queue === null ? (
        <LoadingState label={copy.queueLoading} />
      ) : queue.length === 0 ? (
        <EmptyState title="All caught up" body={copy.queueEmpty} />
      ) : (
        <div className="queue-list">
          {queue.map((c) => {
            const high = c.findings.filter((f) => f.severity === "high").length;
            const medium = c.findings.filter((f) => f.severity === "medium").length;
            const low = c.findings.filter((f) => f.severity === "low" || f.severity === "info").length;
            return (
              <article key={c.id} className="card queue-card">
                <div>
                  <div className="queue-meta">
                    <h2 style={{ margin: 0, fontSize: "1.25rem" }}>{c.pet_name}</h2>
                    <StatusBadge status={c.status} />
                    <RiskBadge risk={c.risk_level} />
                  </div>
                  <p className="muted small" style={{ marginBottom: "0.4rem" }}>
                    {[c.species, c.breed].filter(Boolean).join(" · ")} · Submitted by{" "}
                    {c.rescuer_name ?? "Unknown rescuer"} on {formatDate(c.submitted_at)}
                  </p>
                  <div className="queue-facts">
                    <span>
                      Goal: <strong>{formatRM(c.goal_rm)}</strong>
                    </span>
                    <span>
                      Bill: <strong>{formatRM(c.bill_total_rm)}</strong>
                    </span>
                    <span>
                      {c.findings.length} {copy.findings}:{" "}
                      <strong>
                        {high} high · {medium} medium · {low} low
                      </strong>
                    </span>
                  </div>
                </div>
                <Link href={`/reviewer/${c.id}`} className="btn btn-primary btn-small">
                  {copy.reviewButton}
                </Link>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
