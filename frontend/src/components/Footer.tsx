import { siteConfig } from "@/config/site";

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-inner">
        <p>
          <strong>{siteConfig.name}</strong> — {siteConfig.tagline}
        </p>
        <p className="muted small">{siteConfig.common.footerNote}</p>
      </div>
    </footer>
  );
}
