"use client";

import { staticApiFetch } from "./staticDemo";

const IS_STATIC_DEMO = process.env.NEXT_PUBLIC_STATIC_DEMO === "1";

let csrfToken: string | null = null;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function ensureCsrf(force = false): Promise<string> {
  if (IS_STATIC_DEMO) return "static-demo";
  if (!csrfToken || force) {
    const res = await fetch("/api/auth/csrf", { credentials: "include", cache: "no-store" });
    if (!res.ok) throw new ApiError(res.status, "Could not initialise session security token");
    const data = (await res.json()) as { csrf_token: string };
    csrfToken = data.csrf_token;
  }
  return csrfToken;
}

type Options = {
  method?: string;
  body?: unknown;
  formData?: FormData;
};

export async function apiFetch<T = unknown>(path: string, options: Options = {}): Promise<T> {
  if (IS_STATIC_DEMO) {
    return staticApiFetch<T>(path, options);
  }
  const method = (options.method || "GET").toUpperCase();
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;

  if (method !== "GET" && method !== "HEAD") {
    headers["X-CSRF-Token"] = await ensureCsrf();
  }
  if (options.formData) {
    body = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  const res = await fetch(path, {
    method,
    headers,
    body,
    credentials: "include",
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") detail = data.detail;
      else if (Array.isArray(data.detail)) {
        detail = data.detail.map((d: { msg?: string }) => d.msg || "Invalid input").join("; ");
      }
    } catch {
      /* keep default */
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  if (!text) return undefined as T;
  return JSON.parse(text) as T;
}
