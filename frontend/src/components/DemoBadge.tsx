import { siteConfig } from "@/config/site";

export function DemoBadge() {
  return (
    <div className="demo-bar" role="note" aria-label="Demo notice">
      <span className="demo-pill">{siteConfig.demoLabel}</span>
      <span>{siteConfig.demoBanner}</span>
    </div>
  );
}
