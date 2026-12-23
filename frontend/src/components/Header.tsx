"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { siteConfig } from "@/config/site";
import { useAuth } from "@/lib/auth";

export function Header() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const nav = siteConfig.nav;

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  const isStaff = user?.role === "reviewer" || user?.role === "admin";

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link href="/" className="brand" aria-label={`${siteConfig.name} home`}>
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor">
              <circle cx="7" cy="8" r="2.2" />
              <circle cx="12" cy="5.5" r="2.2" />
              <circle cx="17" cy="8" r="2.2" />
              <path d="M12 11c-3.2 0-5.8 2.5-5.8 5.2 0 1.7 1.4 2.8 3.1 2.8 1.1 0 1.9-.5 2.7-.5s1.6.5 2.7.5c1.7 0 3.1-1.1 3.1-2.8C17.8 13.5 15.2 11 12 11z" />
            </svg>
          </span>
          <span>{siteConfig.name}</span>
        </Link>
        <nav className="site-nav" aria-label="Main navigation">
          <Link href="/">{nav.home}</Link>
          {user && <Link href="/dashboard">{nav.dashboard}</Link>}
          {user && !isStaff && <Link href="/campaigns/new">{nav.newCampaign}</Link>}
          {isStaff && <Link href="/reviewer/queue">{nav.reviewerQueue}</Link>}
          {!user && (
            <>
              <Link href="/login">{nav.login}</Link>
              <Link href="/signup" className="nav-cta">
                {nav.signup}
              </Link>
            </>
          )}
          {user && (
            <span className="nav-user">
              <span className="nav-user-name">
                {user.name} <span className="role-chip">{user.role}</span>
              </span>
              <button type="button" className="btn btn-quiet btn-small" onClick={handleLogout}>
                {nav.logout}
              </button>
            </span>
          )}
        </nav>
      </div>
    </header>
  );
}
