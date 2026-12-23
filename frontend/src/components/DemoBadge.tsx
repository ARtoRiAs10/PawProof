import { siteConfig } from "@/config/site";

export function DemoBadge() {
  const staticDemo = process.env.NEXT_PUBLIC_STATIC_DEMO === "1";
  return (
    <div className="demo-bar" role="note" aria-label="Demo notice">
      <span className="demo-pill">{siteConfig.demoLabel}</span>
      <span>
        {siteConfig.demoBanner}
        {staticDemo ? " · GitHub Pages static showcase (actions simulated in your browser)" : ""}
      </span>
    </div>
  );
}
