"use client";

import { useState } from "react";
import { siteConfig } from "@/config/site";

export function ShareButton({ title }: { title: string }) {
  const [message, setMessage] = useState("");

  async function handleShare() {
    const url = typeof window !== "undefined" ? window.location.href : "";
    try {
      if (typeof navigator !== "undefined" && navigator.share) {
        await navigator.share({ title, text: `${siteConfig.name}: ${title}`, url });
        setMessage("Shared");
        return;
      }
      await navigator.clipboard.writeText(url);
      setMessage(siteConfig.publicCampaign.shareCopied);
    } catch {
      setMessage("Could not share — copy the address bar link.");
    }
  }

  return (
    <span className="share-wrap">
      <button type="button" className="btn btn-secondary btn-small" onClick={handleShare}>
        {siteConfig.publicCampaign.share}
      </button>
      <span className="sr-only" role="status" aria-live="polite">
        {message}
      </span>
      {message && (
        <span className="share-toast" role="status">
          {message}
        </span>
      )}
    </span>
  );
}
