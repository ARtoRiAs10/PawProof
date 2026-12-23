"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatRM, statusLabel } from "@/lib/format";
import type { ReviewDetail } from "@/lib/types";
import { FindingsList } from "@/components/FindingsList";
import { RiskBadge, StatusBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/States";

export default function ReviewerDetailPage() {
  const params = useParams<{ id: string }>();
  const { user, loading: authLoading } = useAuth();
  const copy = siteConfig.reviewer;
  const [detail, setDetail] = useState<ReviewDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<"approve" | "request_info" | "reject">("approve");
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const isStaff = user?.role === "reviewer" || user?.role === "admin";

  const load = useCallback(async () => {
    setError(null);
    try {
      setDetail(await apiFetch<ReviewDetail>(`/api/review/campaigns/${params.id}`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the campaign.");
    }
  }, [params.id]);

  useEffect(() => {
    if (!authLoading && isStaff) void load();
  }, [authLoading, isStaff, load]);

  async function submitDecision() {
    if ((action === "reject" || action === "request_info") && reason.trim().length < 3) {
      setError("Please give a reason for this action.");
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<ReviewDetail>(`/api/review/campaigns/${params.id}/decision`, {
        method: "POST",
        body: { action, reason: reason.trim() },
      });
      setDetail(updated);
      setReason("");
      setMessage(copy.decisionSaved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not record the decision.");
    } finally {
      setBusy(false);
    }
  }

  if (authLoading) return <LoadingState label={siteConfig.common.loading} />;
  if (!isStaff) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <div className="state-card">
          <h1>{copy.detailTitle}</h1>
          <p>{copy.accessDenied}</p>
          <Link href="/login" className="btn btn-primary">
            {siteConfig.nav.login}
          </Link>
        </div>
      </div>
    );
  }
  if (error && !detail) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <ErrorState message={error} onRetry={load} />
      </div>
    );
  }
  if (!detail) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <LoadingState label={siteConfig.common.loading} />
      </div>
    );
  }

  const bill = detail.bill;
  const items = bill ? (bill.corrected_items !== null ? bill.corrected_items : bill.ocr_items) : [];
  const canDecide = detail.status === "submitted";

  return (
    <div className="container">
      <div className="page-head">
        <p className="small muted" style={{ marginBottom: "0.35rem" }}>
          <Link href="/reviewer/queue">← {copy.backQueue}</Link>
        </p>
        <div className="public-title-row">
          <div>
            <h1>
              {copy.detailTitle}: {detail.pet_name}
            </h1>
            <p className="muted">
              {[detail.species, detail.breed, detail.pet_age].filter(Boolean).join(" · ")} · By{" "}
              {detail.rescuer_name ?? "Unknown rescuer"} · Submitted {formatDate(detail.submitted_at)}
            </p>
          </div>
          <div className="queue-meta" style={{ margin: 0 }}>
            <StatusBadge status={detail.status} />
            <RiskBadge risk={detail.risk_level} />
          </div>
        </div>
      </div>

      {message && (
        <div className="alert alert-success" role="status">
          {message}
        </div>
      )}
      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="detail-grid">
        <div>
          <section className="card detail-card">
            <h2>{copy.story}</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>{detail.story}</p>
            <p className="muted small" style={{ marginBottom: 0 }}>
              {detail.vet_clinic || "No clinic provided"} · Goal {formatRM(detail.goal_rm)} · Bill{" "}
              {formatRM(detail.bill_total_rm)}
            </p>
          </section>

          <section className="card detail-card">
            <h2>{copy.photos}</h2>
            {detail.images.length === 0 ? (
              <p className="muted">No pet photos.</p>
            ) : (
              <div className="photo-grid">
                {detail.images.map((img) => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img key={img.id} src={img.url} alt={`${detail.pet_name} demo photo ${img.id}`} />
                ))}
              </div>
            )}
          </section>

          <section className="card detail-card">
            <h2>{copy.billHeading}</h2>
            {bill ? (
              <>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Description</th>
                        <th className="num">Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((item, i) => (
                        <tr key={i}>
                          <td>{item.description}</td>
                          <td className="num">{formatRM(item.amount)}</td>
                        </tr>
                      ))}
                      <tr>
                        <th>Total</th>
                        <th className="num">
                          {formatRM(bill.corrected_total_rm ?? bill.ocr_total_rm)}
                        </th>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="muted small" style={{ marginTop: "0.75rem" }}>
                  {bill.confirmed ? "Rescuer confirmed these details." : "Rescuer has not confirmed these details."}{" "}
                  OCR confidence: {bill.ocr_confidence !== null ? `${bill.ocr_confidence}%` : "n/a"}
                </p>
                <h3 style={{ marginTop: "1rem" }}>{copy.billImage}</h3>
                <p className="muted small">
                  Personal details redacted. Original stored privately and never displayed.
                </p>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={bill.redacted_image_url}
                  alt={`Redacted vet bill for ${detail.pet_name}`}
                  style={{ borderRadius: "8px", border: "1px solid var(--color-border)" }}
                />
              </>
            ) : (
              <p className="muted">No bill uploaded.</p>
            )}
          </section>
        </div>

        <div className="sticky-side">
          <section className="card detail-card">
            <h2>{copy.findingsHeading}</h2>
            <p className="muted small">{copy.findingsNote}</p>
            {detail.findings.length === 0 ? (
              <p className="muted">{copy.noFindings}</p>
            ) : (
              <FindingsList findings={detail.findings} />
            )}
          </section>

          <section className="card detail-card">
            <h2>{copy.decisionHeading}</h2>
            {canDecide ? (
              <>
                <div className="decision-actions" role="group" aria-label="Review decision">
                  {(
                    [
                      ["approve", copy.approve],
                      ["request_info", copy.requestInfo],
                      ["reject", copy.reject],
                    ] as const
                  ).map(([value, label]) => (
                    <label key={value} className="demo-account-row" style={{ borderTop: 0 }}>
                      <span>
                        <input
                          type="radio"
                          name="decision"
                          value={value}
                          checked={action === value}
                          onChange={() => setAction(value)}
                        />{" "}
                        {label}
                      </span>
                    </label>
                  ))}
                </div>
                <div className="field">
                  <label htmlFor="decision-reason">{copy.reasonLabel}</label>
                  <textarea
                    id="decision-reason"
                    value={reason}
                    placeholder={copy.reasonPlaceholder}
                    onChange={(e) => setReason(e.target.value)}
                  />
                </div>
                <div className="form-actions">
                  <button
                    type="button"
                    className={action === "reject" ? "btn btn-danger" : "btn btn-primary"}
                    disabled={busy}
                    onClick={() => void submitDecision()}
                  >
                    {copy.submitDecision}
                  </button>
                </div>
              </>
            ) : (
              <p className="alert alert-info" style={{ marginBottom: 0 }}>
                {copy.alreadyDecided} Status: <strong>{statusLabel(detail.status)}</strong>
              </p>
            )}
          </section>

          <section className="card detail-card">
            <h2>{copy.historyHeading}</h2>
            {detail.review_actions.length === 0 && detail.audit_logs.length === 0 ? (
              <p className="muted">{copy.noHistory}</p>
            ) : (
              <ul className="history-list">
                {detail.review_actions.map((a) => (
                  <li key={`r-${a.id}`}>
                    <strong>{a.reviewer_name}</strong> — {a.action.replace("_", " ")} ·{" "}
                    {formatDate(a.created_at)}
                    {a.reason && <div className="muted">“{a.reason}”</div>}
                  </li>
                ))}
                {detail.audit_logs.map((log) => (
                  <li key={`a-${log.id}`}>
                    <span className="muted">
                      {formatDate(log.created_at)} · {log.action.replaceAll("_", " ")}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
