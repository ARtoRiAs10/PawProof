"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch } from "@/lib/api";
import type { PublicCampaignCard as CardData } from "@/lib/types";
import { PublicCampaignCard } from "@/components/PublicCampaignCard";
import { ErrorState, LoadingState } from "@/components/States";

export default function HomePage() {
  const [campaigns, setCampaigns] = useState<CardData[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const copy = siteConfig.home;

  async function load() {
    setError(null);
    try {
      const data = await apiFetch<CardData[]>("/api/public/campaigns");
      setCampaigns(data);
    } catch {
      setError("Could not load campaigns right now.");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  return (
    <>
      <section className="hero">
        <div className="container hero-grid">
          <div>
            <p className="eyebrow">{copy.eyebrow}</p>
            <h1>{copy.title}</h1>
            <p className="muted">{copy.subtitle}</p>
            <div className="hero-actions">
              <Link href="/campaigns/new" className="btn btn-primary">
                {copy.primaryCta}
              </Link>
              <a href="#campaigns" className="btn btn-secondary">
                {copy.secondaryCta}
              </a>
            </div>
          </div>
          <aside className="hero-card" aria-label="Why PawProof">
            <h2>Built for trust</h2>
            <ul className="hero-card-list">
              {copy.trustPoints.map((point) => (
                <li key={point.title}>
                  <span className="check-dot" aria-hidden="true">
                    ✓
                  </span>
                  <span>
                    <strong>{point.title}</strong>
                    <br />
                    <span className="muted small">{point.body}</span>
                  </span>
                </li>
              ))}
            </ul>
          </aside>
        </div>
      </section>

      <section className="section" aria-labelledby="how-heading">
        <div className="container">
          <div className="section-head">
            <h2 id="how-heading">{copy.howTitle}</h2>
          </div>
          <div className="steps-grid">
            {copy.steps.map((step) => (
              <article key={step.title} className="card step-card">
                <h3>{step.title}</h3>
                <p className="muted small">{step.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="section" id="campaigns" aria-labelledby="campaigns-heading">
        <div className="container">
          <div className="section-head">
            <div>
              <h2 id="campaigns-heading">{copy.campaignsTitle}</h2>
              <p className="muted small">Every campaign is human-reviewed before it appears here.</p>
            </div>
          </div>
          {error ? (
            <ErrorState message={error} onRetry={load} />
          ) : campaigns === null ? (
            <LoadingState label={copy.loading} />
          ) : campaigns.length === 0 ? (
            <div className="state-card">
              <h3>{copy.campaignsEmpty}</h3>
              <Link href="/campaigns/new" className="btn btn-primary">
                {copy.primaryCta}
              </Link>
            </div>
          ) : (
            <div className="campaign-grid">
              {campaigns.map((c) => (
                <PublicCampaignCard key={c.slug} campaign={c} />
              ))}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
