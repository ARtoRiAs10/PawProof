"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { formatDate, formatRM } from "@/lib/format";
import type { PublicCampaign } from "@/lib/types";
import { ProgressBar } from "@/components/ProgressBar";
import { ShareButton } from "@/components/ShareButton";
import { ErrorState, LoadingState } from "@/components/States";

export default function PublicCampaignPage() {
  const params = useParams<{ slug: string }>();
  const copy = siteConfig.publicCampaign;
  const [campaign, setCampaign] = useState<PublicCampaign | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [amount, setAmount] = useState("50");
  const [donorName, setDonorName] = useState("");
  const [busy, setBusy] = useState(false);
  const [donateError, setDonateError] = useState<string | null>(null);
  const [donateSuccess, setDonateSuccess] = useState<{
    reference: string;
    amount: number;
    message: string;
  } | null>(null);

  const load = useCallback(async () => {
    setLoadError(null);
    setNotFound(false);
    try {
      setCampaign(await apiFetch<PublicCampaign>(`/api/public/campaigns/${params.slug}`));
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setNotFound(true);
        return;
      }
      setLoadError(err instanceof ApiError ? err.message : "Could not load the campaign.");
    }
  }, [params.slug]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onDonate(e: FormEvent) {
    e.preventDefault();
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) {
      setDonateError("Enter an amount greater than RM 0.");
      return;
    }
    setBusy(true);
    setDonateError(null);
    setDonateSuccess(null);
    try {
      const res = await apiFetch<{
        reference: string;
        amount_rm: number;
        message: string;
      }>(`/api/public/campaigns/${params.slug}/donate`, {
        method: "POST",
        body: { amount_rm: value, donor_name: donorName.trim() || "Anonymous" },
      });
      setDonateSuccess({
        reference: res.reference,
        amount: res.amount_rm,
        message: res.message,
      });
      setAmount("50");
      setDonorName("");
      await load();
    } catch (err) {
      setDonateError(err instanceof ApiError ? err.message : copy.errorGeneric);
    } finally {
      setBusy(false);
    }
  }

  if (notFound) {
    return (
      <div className="container" style={{ paddingTop: "3rem" }}>
        <div className="state-card">
          <h1>{copy.notFoundTitle}</h1>
          <p>{copy.notFoundBody}</p>
          <Link href="/" className="btn btn-primary">
            {copy.backHome}
          </Link>
        </div>
      </div>
    );
  }
  if (loadError) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <ErrorState message={loadError} onRetry={load} />
      </div>
    );
  }
  if (!campaign) {
    return (
      <div className="container" style={{ paddingTop: "2rem" }}>
        <LoadingState label={copy.loading} />
      </div>
    );
  }

  const raised = campaign.raised_rm;
  const goal = campaign.goal_rm ?? 0;
  const pct = campaign.progress_pct;
  const goalReached = goal > 0 && raised >= goal;
  const shareTitle = `Help ${campaign.pet_name} with vet bills`;

  return (
    <div className="container">
      <div className="public-hero">
        <div>
          <div className="public-photo">
            {campaign.image_urls[0] ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={campaign.image_urls[0]} alt={`Demo photo of ${campaign.pet_name}`} />
            ) : (
              <div className="media-placeholder">No photo yet</div>
            )}
          </div>
          {campaign.image_urls.length > 1 && (
            <div className="thumb-row">
              {campaign.image_urls.slice(1).map((url) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img key={url} src={url} alt={`More demo photos of ${campaign.pet_name}`} />
              ))}
            </div>
          )}
        </div>

        <div>
          <div className="public-title-row">
            <div>
              <p className="eyebrow">Demo campaign</p>
              <h1>Help {campaign.pet_name}</h1>
            </div>
            <ShareButton title={shareTitle} />
          </div>
          <p className="muted">
            {[campaign.species, campaign.breed, campaign.pet_age].filter(Boolean).join(" · ")}
          </p>
          <p className="muted small">
            {copy.rescuerLabel}: {campaign.rescuer_name}
            {campaign.vet_clinic ? ` · ${copy.vetLabel}: ${campaign.vet_clinic}` : ""}
          </p>

          <div className="card panel" style={{ marginTop: "1rem" }}>
            <p className="raised-line" style={{ fontSize: "1.15rem" }}>
              <strong>{formatRM(raised)}</strong> {copy.raisedOf} <strong>{formatRM(goal)}</strong>
            </p>
            <ProgressBar percent={pct} label={`${campaign.pet_name} funding progress`} />
            <div className="card-footer">
              <span className="muted small">{pct}% funded</span>
              {goalReached && <span className="badge status-approved">{copy.goalReached}</span>}
            </div>
          </div>

          <section aria-labelledby="story-heading" style={{ marginTop: "1.5rem" }}>
            <h2 id="story-heading">{copy.storyHeading}</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>{campaign.story}</p>
          </section>
        </div>
      </div>

      <div className="public-layout">
        <div className="stack">
          <section className="card panel" aria-labelledby="breakdown-heading">
            <h2 id="breakdown-heading">{copy.breakdownHeading}</h2>
            <p className="muted small">{copy.breakdownNote}</p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Description</th>
                    <th className="num">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {campaign.cost_breakdown.map((item, i) => (
                    <tr key={i}>
                      <td>{item.description}</td>
                      <td className="num">{formatRM(item.amount_rm)}</td>
                    </tr>
                  ))}
                  <tr>
                    <th>{copy.totalLabel}</th>
                    <th className="num">
                      {formatRM(
                        campaign.bill_total_rm ??
                          campaign.cost_breakdown.reduce((a, b) => a + b.amount_rm, 0),
                      )}
                    </th>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          {campaign.bill_image_url && (
            <section className="card panel" aria-labelledby="bill-heading">
              <h2 id="bill-heading">{copy.billHeading}</h2>
              <p className="muted small">{copy.billNote}</p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={campaign.bill_image_url}
                alt={`Redacted demo vet bill for ${campaign.pet_name}`}
                style={{ borderRadius: "8px", border: "1px solid var(--color-border)", maxWidth: "440px" }}
              />
            </section>
          )}

          <section className="card panel" aria-labelledby="updates-heading">
            <h2 id="updates-heading">{copy.updatesHeading}</h2>
            {campaign.updates.length === 0 ? (
              <p className="muted">{copy.noUpdates}</p>
            ) : (
              <ul className="update-list">
                {campaign.updates.map((u) => (
                  <li key={u.id}>
                    <p style={{ marginBottom: "0.15rem" }}>{u.body}</p>
                    <span className="update-meta">
                      {u.author_name} · {formatDate(u.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <aside className="stack">
          <section className="card donate-card" aria-labelledby="donate-heading">
            <h2 id="donate-heading">
              {copy.donateHeading}: {campaign.pet_name}
            </h2>
            <div className="sandbox-banner" role="note">
              <strong>{copy.sandboxTitle}</strong>
              {copy.sandboxBody}
            </div>
            {donateSuccess && (
              <div className="alert alert-success" role="status">
                {donateSuccess.message}
                <br />
                <strong>{copy.reference}:</strong> {donateSuccess.reference} ·{" "}
                {formatRM(donateSuccess.amount)}
              </div>
            )}
            {donateError && (
              <div className="alert alert-error" role="alert">
                {donateError}
              </div>
            )}
            <form onSubmit={onDonate} noValidate>
              <div className="field">
                <label htmlFor="donate-amount">{copy.amountLabel}</label>
                <input
                  id="donate-amount"
                  type="number"
                  min="1"
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </div>
              <div className="field" style={{ marginTop: "0.75rem" }}>
                <label htmlFor="donate-name">{copy.donorLabel}</label>
                <input
                  id="donate-name"
                  value={donorName}
                  placeholder={copy.donorPlaceholder}
                  maxLength={120}
                  onChange={(e) => setDonorName(e.target.value)}
                />
              </div>
              <div className="form-actions">
                <button type="submit" className="btn btn-primary" disabled={busy}>
                  {busy ? copy.donating : `${copy.donateButton} ${formatRM(Number(amount) || 0)}`}
                </button>
              </div>
            </form>
            <p className="hint">
              All donations in this demo are sandbox records. No payment provider is connected.
            </p>
          </section>
        </aside>
      </div>
    </div>
  );
}
