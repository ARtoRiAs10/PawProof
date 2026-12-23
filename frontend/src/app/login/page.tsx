"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { siteConfig } from "@/config/site";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";

export default function LoginPage() {
  const { login, user, loading } = useAuth();
  const router = useRouter();
  const copy = siteConfig.auth;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function signIn(emailValue: string, passwordValue: string) {
    setBusy(true);
    setError(null);
    try {
      const me = await login(emailValue, passwordValue);
      const staff = me.role === "reviewer" || me.role === "admin";
      router.push(staff ? "/reviewer/queue" : "/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not log in.");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void signIn(email, password);
  }

  return (
    <div className="container">
      <div className="auth-wrap">
        <section className="card auth-card" aria-labelledby="login-heading">
          <h1 id="login-heading">{copy.loginTitle}</h1>
          <p className="muted">{copy.loginSubtitle}</p>
          {user && !loading && (
            <div className="alert alert-info">
              You are logged in as {user.name}.{" "}
              <Link href={user.role === "rescuer" ? "/dashboard" : "/reviewer/queue"}>
                Continue to your dashboard
              </Link>
            </div>
          )}
          {error && (
            <div className="alert alert-error" role="alert">
              {error}
            </div>
          )}
          <form onSubmit={onSubmit} noValidate>
            <div className="field">
              <label htmlFor="login-email">{copy.email}</label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="field" style={{ marginTop: "1rem" }}>
              <label htmlFor="login-password">{copy.password}</label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? copy.loggingIn : copy.loginButton}
              </button>
              <span className="muted small">
                {copy.noAccount} <Link href="/signup">{copy.goSignup}</Link>
              </span>
            </div>
          </form>

          <div className="demo-accounts" aria-labelledby="demo-accounts-heading">
            <h2 id="demo-accounts-heading" style={{ fontSize: "1.05rem" }}>
              {copy.demoPanelTitle}
            </h2>
            <p className="muted small">{copy.demoPanelBody}</p>
            {siteConfig.demoAccounts.map((account) => (
              <div className="demo-account-row" key={account.role}>
                <div>
                  <strong>{account.label}</strong>
                  <br />
                  <span className="muted small">
                    {account.email} · {account.password}
                  </span>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-small"
                  disabled={busy}
                  onClick={() => {
                    setEmail(account.email);
                    setPassword(account.password);
                    void signIn(account.email, account.password);
                  }}
                >
                  {copy.useAccount}
                </button>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
