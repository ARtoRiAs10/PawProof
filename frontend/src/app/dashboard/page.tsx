"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatRM } from "@/lib/format";
import type { Campaign } from "@/lib/types";
import { RiskBadge, StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";

export default function DashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const router = useRouter();
  const copy = siteConfig.dashboard;
  const [campaigns, setCampaigns] = useState<Campaign[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await apiFetch<Campaign[]>("/api/campaigns");
      setCampaigns(data);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.push("/login");
        return;
      }
      setError("Could not load your campaigns.");
    }
  }, [router]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }
    if (user) void load();
  }, [user, authLoading, load, router]);

  if (authLoading || !user) return <LoadingState label={siteConfig.common.loading} />;

  return (
    <div className="container">
      <div className="page-head section-head">
        <div>
          <h1>{copy.title}</h1>
          <p className="muted">{copy.subtitle}</p>
        </div>
        {user.role === "rescuer" && (
          <Link href="/campaigns/new" className="btn btn-primary">
            {copy.newButton}
          </Link>
        )}
      </div>

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : campaigns === null ? (
        <LoadingState label={copy.loading} />
      ) : campaigns.length === 0 ? (
        <EmptyState
          title={copy.emptyTitle}
          body={copy.emptyBody}
          actionHref="/campaigns/new"
          actionLabel={copy.newButton}
        />
      ) : (
        <div className="queue-list">
          {campaigns.map((c) => {
            const editable = c.status === "draft" || c.status === "needs_info";
            const href =
              c.status === "approved"
                ? `/campaigns/${c.slug}`
                : `/campaigns/manage/${c.id}/bill-review`;
            const highCount = c.findings.filter((f) => f.severity === "high").length;
            const medCount = c.findings.filter((f) => f.severity === "medium").length;
            return (
              <article key={c.id} className="card queue-card">
                <div>
                  <div className="queue-meta">
                    <h2 style={{ margin: 0, fontSize: "1.2rem" }}>{c.pet_name || "Untitled"}</h2>
                    <StatusBadge status={c.status} />
                    {c.status !== "draft" && <RiskBadge risk={c.risk_level} />}
                  </div>
                  <p className="muted small" style={{ marginBottom: "0.4rem" }}>
                    {[c.species, c.breed, c.pet_age].filter(Boolean).join(" · ") || "No pet details yet"}
                  </p>
                  <div className="queue-facts">
                    <span>
                      {copy.goal}: <strong>{formatRM(c.goal_rm)}</strong>
                    </span>
                    <span>
                      {copy.bill}: <strong>{formatRM(c.bill_total_rm)}</strong>
                    </span>
                    <span>
                      {copy.findings}:{" "}
                      <strong>
                        {highCount} high / {medCount} medium
                      </strong>
                    </span>
                    <span>Updated {formatDate(c.updated_at)}</span>
                  </div>
                </div>
                <div>
                  <Link href={href} className="btn btn-secondary btn-small">
                    {c.status === "approved"
                      ? copy.viewPublic
                      : editable
                        ? copy.continueBill
                        : copy.viewSubmission}
                  </Link>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
