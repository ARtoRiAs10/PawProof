"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatRM } from "@/lib/format";
import type { Bill, Campaign, DonorUpdate } from "@/lib/types";
import { FindingsList } from "@/components/FindingsList";
import { StatusBadge, RiskBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/States";

type ItemRow = { description: string; amount: string };

export default function BillReviewPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const copy = siteConfig.billReview;

  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [items, setItems] = useState<ItemRow[]>([]);
  const [total, setTotal] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [updates, setUpdates] = useState<DonorUpdate[]>([]);
  const [updateText, setUpdateText] = useState("");

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const data = await apiFetch<Campaign>(`/api/campaigns/${params.id}`);
      setCampaign(data);
      const bill = data.bill;
      if (bill) {
        const source = bill.corrected_items !== null ? bill.corrected_items : bill.ocr_items;
        setItems(
          (source ?? []).map((i) => ({ description: i.description, amount: String(i.amount) })),
        );
        const t = bill.corrected_total_rm !== null ? bill.corrected_total_rm : bill.ocr_total_rm;
        setTotal(t !== null && t !== undefined ? String(t) : "");
      }
      const up = await apiFetch<DonorUpdate[]>(`/api/campaigns/${params.id}/updates`);
      setUpdates(up);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.push("/login");
        return;
      }
      setLoadError(err instanceof ApiError ? err.message : "Could not load this campaign.");
    }
  }, [params.id, router]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }
    if (user) void load();
  }, [user, authLoading, load, router]);

  if (authLoading || (!campaign && !loadError)) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <LoadingState label={siteConfig.common.loading} />
      </div>
    );
  }
  if (loadError || !campaign) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <ErrorState message={loadError ?? "Campaign not found."} onRetry={load} />
      </div>
    );
  }

  const editable = campaign.status === "draft" || campaign.status === "needs_info";
  const bill = campaign.bill;
  const parsedItems = items.map((i) => ({
    description: i.description.trim(),
    amount: Number(i.amount),
  }));
  const sum = parsedItems.reduce((acc, i) => acc + (Number.isFinite(i.amount) ? i.amount : 0), 0);
  const totalNum = Number(total);
  const mismatch =
    items.length > 0 && total !== "" && Number.isFinite(totalNum) && Math.abs(sum - totalNum) > 0.5;

  function updateItem(index: number, patch: Partial<ItemRow>) {
    setItems((prev) => prev.map((it, i) => (i === index ? { ...it, ...patch } : it)));
  }

  function buildPayload(confirmed: boolean) {
    return {
      corrected_items: parsedItems.filter((i) => i.description && Number.isFinite(i.amount)),
      corrected_total_rm: total === "" ? null : totalNum,
      confirmed,
    };
  }

  async function saveBill(confirmed: boolean) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Bill>(`/api/campaigns/${campaign!.id}/bill`, {
        method: "PATCH",
        body: buildPayload(confirmed),
      });
      setMessage(confirmed ? copy.confirmed : "Corrections saved.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the bill.");
    } finally {
      setBusy(false);
    }
  }

  async function uploadBill(file: File) {
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      await apiFetch(`/api/campaigns/${campaign!.id}/bill`, { method: "POST", formData: fd });
      setMessage("Bill uploaded, OCR complete.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not upload the bill.");
    } finally {
      setBusy(false);
    }
  }

  async function submitForReview() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<Campaign>(`/api/campaigns/${campaign!.id}/submit`, {
        method: "POST",
      });
      setCampaign(updated);
      setMessage(copy.submitted);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit the campaign.");
    } finally {
      setBusy(false);
    }
  }

  async function postUpdate() {
    if (!updateText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/api/campaigns/${campaign!.id}/updates`, {
        method: "POST",
        body: { body: updateText.trim() },
      });
      setUpdateText("");
      setUpdates(await apiFetch<DonorUpdate[]>(`/api/campaigns/${campaign!.id}/updates`));
      setMessage("Update posted.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not post the update.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container">
      <div className="page-head">
        <p className="small muted" style={{ marginBottom: "0.35rem" }}>
          <Link href="/dashboard">← {copy.backDashboard}</Link>
        </p>
        <div className="public-title-row">
          <div>
            <h1>
              {copy.title}: {campaign.pet_name || "Untitled"}
            </h1>
            <p className="muted">
              {[campaign.species, campaign.breed, campaign.pet_age].filter(Boolean).join(" · ")} ·{" "}
              {campaign.vet_clinic || "No clinic yet"}
            </p>
          </div>
          <div className="queue-meta" style={{ margin: 0 }}>
            <StatusBadge status={campaign.status} />
            {campaign.status !== "draft" && <RiskBadge risk={campaign.risk_level} />}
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
      {campaign.status === "needs_info" && (
        <div className="alert alert-warning" role="status">
          {copy.needsInfo}
        </div>
      )}
      {campaign.status === "submitted" && (
        <div className="alert alert-info" role="status">
          {copy.awaitingReview}
        </div>
      )}
      {campaign.status === "approved" && (
        <div className="alert alert-success" role="status">
          {copy.approved}{" "}
          <Link href={`/campaigns/${campaign.slug}`}>{copy.publicLink}</Link>
        </div>
      )}
      {campaign.status === "rejected" && (
        <div className="alert alert-error" role="status">
          {copy.rejected}
        </div>
      )}

      <div className="review-grid">
        <div className="stack">
          <div className="card bill-preview">
            <h2>{copy.title}</h2>
            <p className="muted small">{copy.redactedNote}</p>
            {bill ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={bill.redacted_image_url}
                alt={`Redacted vet bill for ${campaign.pet_name}`}
              />
            ) : (
              <div className="alert alert-info">{copy.noBill}</div>
            )}
            {bill && bill.redacted_fields.length > 0 && (
              <p className="hint" style={{ marginTop: "0.5rem" }}>
                Redacted: {bill.redacted_fields.join(", ")}
              </p>
            )}
            {editable && (
              <div className="field" style={{ marginTop: "0.75rem" }}>
                <label htmlFor="bill-upload">
                  {bill ? "Replace bill photo" : copy.uploadBill}
                </label>
                <input
                  id="bill-upload"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  disabled={busy}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void uploadBill(f);
                  }}
                />
              </div>
            )}
          </div>

          <div className="card panel">
            <h2>{copy.findingsHeading}</h2>
            <p className="muted small">{copy.findingsNote}</p>
            {campaign.findings.length > 0 ? (
              <FindingsList findings={campaign.findings} />
            ) : (
              <p className="muted">
                {campaign.status === "draft" ? copy.checksNotRun : copy.noFindings}
              </p>
            )}
          </div>
        </div>

        <div className="stack">
          {bill ? (
            <div className="card panel">
              <h2>{copy.ocrHeading}</h2>
              <p className="muted small">
                {bill.ocr_confidence !== null
                  ? `${copy.ocrConfidence}: ${bill.ocr_confidence}%`
                  : copy.ocrUnavailable}
              </p>
              {bill.ocr_text && (
                <details style={{ marginBottom: "0.75rem" }}>
                  <summary className="small">View raw OCR text</summary>
                  <pre className="small" style={{ whiteSpace: "pre-wrap" }}>
                    {bill.ocr_text}
                  </pre>
                </details>
              )}
              <h3>{copy.itemsHeading}</h3>
              {editable ? (
                <div className="item-rows">
                  {items.map((item, index) => (
                    <div className="item-row" key={index}>
                      <label className="sr-only" htmlFor={`item-desc-${index}`}>
                        {copy.description}
                      </label>
                      <input
                        id={`item-desc-${index}`}
                        value={item.description}
                        placeholder={copy.description}
                        onChange={(e) => updateItem(index, { description: e.target.value })}
                      />
                      <label className="sr-only" htmlFor={`item-amt-${index}`}>
                        {copy.amount}
                      </label>
                      <input
                        id={`item-amt-${index}`}
                        type="number"
                        min="0"
                        step="0.01"
                        value={item.amount}
                        placeholder={copy.amount}
                        onChange={(e) => updateItem(index, { amount: e.target.value })}
                      />
                      <button
                        type="button"
                        className="btn btn-quiet btn-small"
                        onClick={() => setItems((prev) => prev.filter((_, i) => i !== index))}
                      >
                        {copy.removeItem}
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>{copy.description}</th>
                        <th className="num">{copy.amount}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {parsedItems.map((item, i) => (
                        <tr key={i}>
                          <td>{item.description}</td>
                          <td className="num">{formatRM(item.amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {editable && (
                <button
                  type="button"
                  className="btn btn-secondary btn-small"
                  style={{ marginTop: "0.75rem" }}
                  onClick={() => setItems((prev) => [...prev, { description: "", amount: "" }])}
                >
                  + {copy.addItem}
                </button>
              )}

              <div className="totals-row">
                <div>
                  <span className="muted small">{copy.itemsSum} </span>
                  <strong>{formatRM(sum)}</strong>
                  {mismatch && (
                    <p className="field-error" role="alert" style={{ marginTop: "0.35rem" }}>
                      {copy.mismatchHint}
                    </p>
                  )}
                </div>
                <div className="field" style={{ maxWidth: "180px" }}>
                  <label htmlFor="bill-total">{copy.totalLabel}</label>
                  <input
                    id="bill-total"
                    type="number"
                    min="0"
                    step="0.01"
                    value={total}
                    disabled={!editable}
                    onChange={(e) => setTotal(e.target.value)}
                  />
                </div>
              </div>
              <p className="muted small" style={{ marginTop: "0.5rem" }}>
                {bill.confirmed ? copy.confirmed : copy.notConfirmed}
              </p>
              {editable && (
                <div className="form-actions">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={busy}
                    onClick={() => void saveBill(true)}
                  >
                    {copy.confirmBill}
                  </button>
                  <button
                    type="button"
                    className="btn btn-quiet"
                    disabled={busy}
                    onClick={() => void saveBill(false)}
                  >
                    {copy.saveDraft}
                  </button>
                </div>
              )}
            </div>
          ) : (
            editable && (
              <div className="card panel">
                <h2>{copy.uploadBill}</h2>
                <div className="field">
                  <label htmlFor="bill-upload-main">{siteConfig.form.billLabel}</label>
                  <input
                    id="bill-upload-main"
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={busy}
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void uploadBill(f);
                    }}
                  />
                </div>
              </div>
            )
          )}

          {editable && (
            <div className="card panel">
              <h2>Ready for review?</h2>
              <p className="muted small">
                Submitting sends the campaign to the reviewer queue and runs the automatic checks.
                Nothing is public until a reviewer approves it.
              </p>
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !bill || !bill.confirmed}
                onClick={() => void submitForReview()}
              >
                {busy ? copy.submitting : copy.submitCampaign}
              </button>
              {!bill?.confirmed && (
                <p className="hint" style={{ marginTop: "0.5rem" }}>
                  Confirm the bill details first.
                </p>
              )}
            </div>
          )}

          {campaign.rescuer_id === user?.id && (
            <div className="card panel">
              <h2>{copy.postUpdate}</h2>
              <div className="field">
                <label htmlFor="update-body" className="sr-only">
                  {copy.postUpdate}
                </label>
                <textarea
                  id="update-body"
                  value={updateText}
                  placeholder={copy.updatePlaceholder}
                  onChange={(e) => setUpdateText(e.target.value)}
                />
              </div>
              <div className="form-actions" style={{ marginTop: "0.75rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-small"
                  disabled={busy || !updateText.trim()}
                  onClick={() => void postUpdate()}
                >
                  {copy.updateButton}
                </button>
              </div>
              <h3 style={{ marginTop: "1rem" }}>{copy.updatesHeading}</h3>
              {updates.length === 0 ? (
                <p className="muted small">{copy.noUpdates}</p>
              ) : (
                <ul className="update-list">
                  {updates.map((u) => (
                    <li key={u.id}>
                      <p style={{ marginBottom: "0.15rem" }}>{u.body}</p>
                      <span className="update-meta">
                        {u.author_name} · {formatDate(u.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
