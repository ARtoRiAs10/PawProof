"use client";

import { siteConfig } from "@/config/site";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="container" style={{ paddingTop: "3rem" }}>
      <div className="state-card state-error" role="alert">
        <h1>{siteConfig.common.errorTitle}</h1>
        <p>An unexpected error occurred while loading this page.</p>
        <button type="button" className="btn btn-primary" onClick={reset}>
          {siteConfig.common.retry}
        </button>
      </div>
    </div>
  );
}
