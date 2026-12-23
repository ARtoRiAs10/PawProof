import type { Metadata } from "next";
import "@/config/theme.css";
import "./globals.css";
import { siteConfig } from "@/config/site";
import { AuthProvider } from "@/lib/auth";
import { DemoBadge } from "@/components/DemoBadge";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";

export const metadata: Metadata = {
  title: `${siteConfig.name} — ${siteConfig.tagline}`,
  description: siteConfig.home.subtitle,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <DemoBadge />
          <Header />
          <main id="main" className="site-main">
            {children}
          </main>
          <Footer />
        </AuthProvider>
      </body>
    </html>
  );
}
