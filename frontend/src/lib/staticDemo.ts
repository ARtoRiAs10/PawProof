"use client";

/**
 * Browser-only API shim for the GitHub Pages static showcase build.
 *
 * The real app talks to FastAPI. GitHub Pages can only host static files, so
 * when NEXT_PUBLIC_STATIC_DEMO=1 every apiFetch call is served from this
 * in-memory/localStorage demo backend seeded with the same demo campaigns.
 * No real payments, uploads or remote requests happen.
 */

import rawDemo from "@/data/staticDemo.json";
import { ApiError } from "./api";

type Options = {
  method?: string;
  body?: unknown;
  formData?: FormData;
};

type Finding = {
  id: number;
  check_type: string;
  severity: string;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
};

type Item = { description: string; amount: number };

type DemoUser = {
  id: number;
  email: string;
  name: string;
  role: "rescuer" | "reviewer" | "admin";
  created_at: string;
};

type DemoBill = {
  id: number;
  ocr_text: string;
  ocr_items: Item[];
  ocr_total_rm: number | null;
  ocr_confidence: number | null;
  corrected_items: Item[] | null;
  corrected_total_rm: number | null;
  confirmed: boolean;
  redacted_fields: string[];
  redacted_image_url: string;
};

type DemoCampaign = {
  id: number;
  rescuer_id: number;
  rescuer_name: string | null;
  slug: string;
  pet_name: string;
  species: string;
  breed: string;
  pet_age: string;
  story: string;
  vet_clinic: string;
  goal_rm: number | null;
  bill_total_rm: number | null;
  status: string;
  risk_level: string;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  decided_at: string | null;
  public_at: string | null;
  images: { id: number; kind: string; width: number; height: number; mime: string; url: string }[];
  bill: DemoBill | null;
  findings: Finding[];
  raised_rm: number;
  review_actions: {
    id: number;
    campaign_id: number;
    reviewer_id: number;
    reviewer_name: string | null;
    action: string;
    reason: string;
    created_at: string;
  }[];
  audit_logs: { id: number; actor_id: number | null; action: string; details: Record<string, unknown>; created_at: string }[];
  updates: { id: number; body: string; author_name: string; author_id: number; created_at: string }[];
  payments: { id: number; donor_name: string; amount_rm: number; reference: string; status: string; created_at: string }[];
};

type DemoData = {
  users: DemoUser[];
  campaigns: DemoCampaign[];
  nextIds: { campaign: number; image: number; bill: number; finding: number; review: number; audit: number; update: number; payment: number };
};

type DemoState = DemoData & {
  sessionUserId: number | null;
  credentials: Record<string, string>;
};

const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";
const STORAGE_KEY = "pawproof-static-showcase-v1";
let cache: DemoState | null = null;

function withBase(url: string): string {
  if (url.startsWith("/static-demo/")) return `${BASE}${url}`;
  return url;
}

function withAssetUrls<T>(value: T): T {
  return JSON.parse(JSON.stringify(value), (_key, val) =>
    typeof val === "string" && val.startsWith("/static-demo/") ? withBase(val) : val,
  ) as T;
}

function freshState(): DemoState {
  const demo = rawDemo as unknown as DemoData;
  const credentials: Record<string, string> = {};
  for (const u of demo.users) credentials[u.email] = "DemoPass123!";
  return {
    ...JSON.parse(JSON.stringify(demo)),
    sessionUserId: null,
    credentials,
  };
}

function getState(): DemoState {
  if (cache) return cache;
  if (typeof window !== "undefined") {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved) {
        cache = JSON.parse(saved) as DemoState;
        return cache;
      }
    } catch {
      /* ignore corrupt storage */
    }
  }
  cache = freshState();
  return cache;
}

function persist() {
  if (typeof window === "undefined" || !cache) return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(cache));
  } catch {
    /* storage may be disabled; in-memory state still works */
  }
}

function nowIso() {
  return new Date().toISOString();
}

function currentUser(): DemoUser | null {
  const s = getState();
  return s.users.find((u) => u.id === s.sessionUserId) ?? null;
}

function requireUser(): DemoUser {
  const u = currentUser();
  if (!u) throw new ApiError(401, "Not authenticated");
  return u;
}

function isStaff(u: DemoUser) {
  return u.role === "reviewer" || u.role === "admin";
}

function findCampaign(id: number): DemoCampaign {
  const c = getState().campaigns.find((x) => x.id === id);
  if (!c) throw new ApiError(404, "Campaign not found");
  return c;
}

function visibleCampaign(id: number, user: DemoUser, editable = false): DemoCampaign {
  const c = findCampaign(id);
  const owner = c.rescuer_id === user.id;
  if (editable) {
    if (!owner) throw new ApiError(403, "Only the campaign owner can edit this");
    if (c.status !== "draft" && c.status !== "needs_info") {
      throw new ApiError(409, "Campaign can no longer be edited");
    }
  } else if (!owner && !isStaff(user)) {
    throw new ApiError(404, "Campaign not found");
  }
  return c;
}

function raisedOf(c: DemoCampaign): number {
  return Math.round(c.payments.reduce((sum, p) => sum + p.amount_rm, 0) * 100) / 100;
}

function campaignView(c: DemoCampaign, includeFindings = true, includeRescuer = false, includeBill = true) {
  const { review_actions, audit_logs, updates, payments, ...rest } = c;
  const view = {
    ...rest,
    rescuer_name: includeRescuer ? c.rescuer_name : null,
    images: c.images.filter((i) => i.kind === "pet").map((i) => ({ ...i, url: withBase(i.url) })),
    bill: includeBill && c.bill ? { ...c.bill, redacted_image_url: withBase(c.bill.redacted_image_url) } : null,
    findings: includeFindings ? c.findings : [],
    raised_rm: raisedOf(c),
  };
  return withAssetUrls(view);
}

function reviewDetail(c: DemoCampaign) {
  const view = campaignView(c, true, true, true);
  return withAssetUrls({
    ...view,
    review_actions: c.review_actions,
    audit_logs: c.audit_logs,
  });
}

function publicDetail(c: DemoCampaign) {
  const raised = raisedOf(c);
  const goal = c.goal_rm ?? 0;
  const items = c.bill ? (c.bill.corrected_items ?? c.bill.ocr_items) : [];
  const pets = c.images.filter((i) => i.kind === "pet");
  return withAssetUrls({
    slug: c.slug,
    pet_name: c.pet_name,
    species: c.species,
    breed: c.breed,
    pet_age: c.pet_age,
    story: c.story,
    vet_clinic: c.vet_clinic,
    rescuer_name: (c.rescuer_name || "Rescuer").split(" ")[0],
    goal_rm: c.goal_rm,
    bill_total_rm: c.bill_total_rm,
    raised_rm: raised,
    progress_pct: goal > 0 ? Math.round(Math.min(100, (raised / goal) * 100) * 10) / 10 : 0,
    cost_breakdown: items.map((i) => ({ description: i.description, amount_rm: i.amount })),
    image_urls: pets.map((i) => i.url),
    bill_image_url: c.bill ? c.bill.redacted_image_url : null,
    updates: c.updates.map(({ id, body, author_name, created_at }) => ({ id, body, author_name, created_at })),
    public_at: c.public_at,
    sandbox_payments: true,
  });
}

function publicCards() {
  return getState()
    .campaigns.filter((c) => c.status === "approved")
    .sort((a, b) => b.id - a.id)
    .map((c) => {
      const pet = c.images.find((i) => i.kind === "pet");
      return withAssetUrls({
        slug: c.slug,
        pet_name: c.pet_name,
        species: c.species,
        breed: c.breed,
        goal_rm: c.goal_rm,
        bill_total_rm: c.bill_total_rm,
        raised_rm: raisedOf(c),
        cover_image_url: pet ? pet.url : null,
        created_at: c.created_at,
      });
    });
}

function slugify(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "campaign";
}

function addAudit(c: DemoCampaign, actorId: number | null, action: string, details: Record<string, unknown> = {}) {
  const s = getState();
  c.audit_logs.push({ id: s.nextIds.audit++, actor_id: actorId, action, details, created_at: nowIso() });
}

export async function staticApiFetch<T = unknown>(path: string, options: Options = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const clean = path.split("?")[0];
  const body = (options.body ?? {}) as Record<string, unknown>;
  const state = getState();
  const result = route(clean, method, body, options);
  persist();
  return result as T;
}

function route(clean: string, method: string, body: Record<string, unknown>, _options: Options): unknown {
  const s = getState();
  const parts = clean.split("/").filter(Boolean); // ["api", ...]

  if (clean === "/api/auth/csrf") return { csrf_token: "static-demo" };
  if (clean === "/api/auth/me" && method === "GET") {
    const u = currentUser();
    if (!u) throw new ApiError(401, "Not authenticated");
    return u;
  }
  if (clean === "/api/auth/login" && method === "POST") {
    const email = String(body.email || "").toLowerCase().trim();
    const password = String(body.password || "");
    const user = s.users.find((u) => u.email.toLowerCase() === email);
    if (!user || s.credentials[email] !== password) {
      throw new ApiError(401, "Invalid email or password");
    }
    s.sessionUserId = user.id;
    return user;
  }
  if (clean === "/api/auth/register" && method === "POST") {
    const email = String(body.email || "").toLowerCase().trim();
    if (s.users.some((u) => u.email.toLowerCase() === email)) {
      throw new ApiError(409, "An account with this email already exists");
    }
    const user: DemoUser = {
      id: Math.max(0, ...s.users.map((u) => u.id)) + 1,
      email,
      name: String(body.name || "Demo Rescuer"),
      role: "rescuer",
      created_at: nowIso(),
    };
    s.users.push(user);
    s.credentials[email] = String(body.password || "");
    s.sessionUserId = user.id;
    return user;
  }
  if (clean === "/api/auth/logout" && method === "POST") {
    s.sessionUserId = null;
    return { ok: true };
  }

  // ---- Public ----
  if (clean === "/api/public/campaigns" && method === "GET") return publicCards();
  if (parts[1] === "public" && parts[2] === "campaigns" && parts[3]) {
    const slug = decodeURIComponent(parts[3]);
    const campaign = s.campaigns.find((c) => c.slug === slug && c.status === "approved");
    if (!campaign) throw new ApiError(404, "Campaign not found");
    if (parts[4] === "updates" && method === "GET") {
      return campaign.updates.map(({ id, body: text, author_name, created_at }) => ({
        id,
        body: text,
        author_name,
        created_at,
      }));
    }
    if (parts[4] === "donate" && method === "POST") {
      const amount = Number(body.amount_rm);
      if (!Number.isFinite(amount) || amount <= 0) throw new ApiError(422, "Amount must be greater than RM 0");
      if (amount > 50000) throw new ApiError(422, "Sandbox donations are capped at RM 50000");
      const payment = {
        id: s.nextIds.payment++,
        donor_name: String(body.donor_name || "Anonymous").trim().slice(0, 120) || "Anonymous",
        amount_rm: Math.round(amount * 100) / 100,
        reference: `SBX-${Math.random().toString(16).slice(2, 12).toUpperCase()}`,
        status: "sandbox_completed",
        created_at: nowIso(),
      };
      campaign.payments.push(payment);
      addAudit(campaign, null, "sandbox_payment_recorded", { amount_rm: payment.amount_rm, reference: payment.reference, sandbox: true });
      return {
        ...payment,
        sandbox: true,
        message: "Sandbox payment recorded. No real money was transferred.",
        raised_rm: raisedOf(campaign),
      };
    }
    if (method === "GET") return publicDetail(campaign);
  }

  // ---- Campaigns (authenticated) ----
  const user = requireUser();
  if (clean === "/api/campaigns" && method === "GET") {
    const list = isStaff(user) ? s.campaigns : s.campaigns.filter((c) => c.rescuer_id === user.id);
    return [...list].sort((a, b) => b.id - a.id).map((c) => campaignView(c, false));
  }
  if (clean === "/api/campaigns" && method === "POST") {
    // The static export has fixed routes for campaign IDs 1-4. New demo drafts
    // reuse slot 4 and the Mocha demo slug so all navigation works on Pages.
    const existing = s.campaigns.find((c) => c.id === 4);
    const base = existing ?? s.campaigns[3];
    const now = nowIso();
    const draft: DemoCampaign = {
      ...JSON.parse(JSON.stringify(base)),
      id: 4,
      rescuer_id: user.id,
      rescuer_name: user.name,
      slug: "mocha-the-siamese",
      pet_name: String(body.pet_name || "").trim(),
      species: String(body.species || "").trim(),
      breed: String(body.breed || "").trim(),
      pet_age: String(body.pet_age || "").trim(),
      story: String(body.story || "").trim(),
      vet_clinic: String(body.vet_clinic || "").trim(),
      goal_rm: body.goal_rm === null || body.goal_rm === undefined ? null : Number(body.goal_rm),
      bill_total_rm: null,
      bill: null,
      status: "draft",
      risk_level: "none",
      created_at: now,
      updated_at: now,
      submitted_at: null,
      decided_at: null,
      public_at: null,
      findings: [],
      review_actions: [],
      audit_logs: [],
      updates: [],
      payments: [],
      images: [],
      nextIds: undefined,
    } as unknown as DemoCampaign;
    delete (draft as unknown as Record<string, unknown>).nextIds;
    if (existing) {
      const idx = s.campaigns.findIndex((c) => c.id === 4);
      s.campaigns[idx] = draft;
    } else {
      s.campaigns.push(draft);
    }
    addAudit(draft, user.id, "campaign_created");
    return campaignView(draft);
  }

  if (parts[1] === "campaigns" && parts[2]) {
    const cid = Number(parts[2]);
    const campaign = findCampaign(cid);

    if (parts[3] === "images" && method === "POST") {
      visibleCampaign(cid, user, true);
      const img = {
        id: s.nextIds.image++,
        kind: "pet",
        width: 900,
        height: 675,
        mime: "image/jpeg",
        url: "/static-demo/media/demo-pet.jpg",
      };
      campaign.images.push(img);
      addAudit(campaign, user.id, "pet_image_uploaded", { image_id: img.id });
      return withAssetUrls({ ...img, url: img.url });
    }
    if (parts[3] === "bill" && method === "POST") {
      visibleCampaign(cid, user, true);
      const bill: DemoBill = {
        id: 1,
        ocr_text: "Demo OCR result — static showcase bill.\nConsultation 45.00\nBlood test (CBC) 85.00\nMedication 38.00\nTOTAL RM 168.00",
        ocr_items: [
          { description: "Consultation", amount: 45 },
          { description: "Blood test (CBC)", amount: 85 },
          { description: "Medication", amount: 38 },
        ],
        ocr_total_rm: 168,
        ocr_confidence: 92.3,
        corrected_items: null,
        corrected_total_rm: null,
        confirmed: false,
        redacted_fields: ["address", "email", "owner_label", "phone", "postcode"],
        redacted_image_url: "/static-demo/media/demo-bill.jpg",
      };
      campaign.bill = bill;
      campaign.bill_total_rm = 168;
      addAudit(campaign, user.id, "bill_uploaded");
      return withAssetUrls({ ...bill, redacted_image_url: bill.redacted_image_url });
    }
    if (parts[3] === "bill" && method === "GET") {
      visibleCampaign(cid, user);
      if (!campaign.bill) throw new ApiError(404, "No bill uploaded yet");
      return withAssetUrls({ ...campaign.bill, redacted_image_url: campaign.bill.redacted_image_url });
    }
    if (parts[3] === "bill" && method === "PATCH") {
      visibleCampaign(cid, user, true);
      if (!campaign.bill) throw new ApiError(404, "Upload a bill before correcting it");
      const items = Array.isArray(body.corrected_items) ? (body.corrected_items as Item[]) : [];
      const confirmed = Boolean(body.confirmed);
      if (confirmed && items.length === 0 && (body.corrected_total_rm === null || body.corrected_total_rm === undefined)) {
        throw new ApiError(422, "Add the bill items and total before confirming");
      }
      let total = body.corrected_total_rm === null || body.corrected_total_rm === undefined ? null : Number(body.corrected_total_rm);
      if (total === null && items.length) total = Math.round(items.reduce((a, b) => a + Number(b.amount), 0) * 100) / 100;
      campaign.bill.corrected_items = items.map((i) => ({ description: String(i.description), amount: Number(i.amount) }));
      campaign.bill.corrected_total_rm = total;
      campaign.bill.confirmed = confirmed;
      campaign.bill_total_rm = total;
      campaign.updated_at = nowIso();
      addAudit(campaign, user.id, "bill_corrected", { confirmed, items: items.length, total_rm: total });
      return withAssetUrls({ ...campaign.bill, redacted_image_url: campaign.bill.redacted_image_url });
    }
    if (parts[3] === "submit" && method === "POST") {
      visibleCampaign(cid, user, true);
      const errors: string[] = [];
      if (campaign.pet_name.trim().length < 2) errors.push("Pet name is required");
      if (!campaign.species.trim()) errors.push("Species is required");
      if (campaign.story.trim().length < 40) errors.push("Story must be at least 40 characters");
      if (!campaign.goal_rm || campaign.goal_rm <= 0) errors.push("Goal must be greater than RM 0");
      if (!campaign.images.some((i) => i.kind === "pet")) errors.push("Add at least one pet photo");
      if (!campaign.bill) errors.push("Upload the vet bill");
      else if (!campaign.bill.confirmed) errors.push("Review and confirm the bill details before submitting");
      if (errors.length) throw new ApiError(422, errors.join("; "));
      campaign.status = "submitted";
      campaign.submitted_at = nowIso();
      campaign.decided_at = null;
      campaign.findings = [];
      if (campaign.bill) {
        const items = campaign.bill.corrected_items ?? campaign.bill.ocr_items;
        const sum = Math.round(items.reduce((a, b) => a + Number(b.amount), 0) * 100) / 100;
        const total = campaign.bill.corrected_total_rm ?? campaign.bill.ocr_total_rm;
        if (total !== null && Math.abs(sum - total) > 0.5) {
          campaign.findings.push({
            id: s.nextIds.finding++,
            check_type: "totals_mismatch",
            severity: "high",
            message: `Line items add up to RM ${sum.toFixed(2)} but the bill total is RM ${Number(total).toFixed(2)}.`,
            details: { item_sum_rm: sum, stated_total_rm: total },
            created_at: nowIso(),
          });
        }
      }
      campaign.risk_level = campaign.findings.some((f) => f.severity === "high") ? "high" : "none";
      addAudit(campaign, user.id, "integrity_checks_run", { findings: campaign.findings.length, risk_level: campaign.risk_level });
      addAudit(campaign, user.id, "campaign_submitted");
      return campaignView(campaign);
    }
    if (parts[3] === "updates" && method === "GET") {
      visibleCampaign(cid, user);
      return campaign.updates.map(({ id, body: text, author_name, created_at }) => ({
        id,
        body: text,
        author_name,
        created_at,
      }));
    }
    if (parts[3] === "updates" && method === "POST") {
      visibleCampaign(cid, user);
      if (campaign.rescuer_id !== user.id) throw new ApiError(403, "Only the rescuer can post updates");
      const update = {
        id: s.nextIds.update++,
        body: String(body.body || "").trim(),
        author_name: user.name,
        author_id: user.id,
        created_at: nowIso(),
      };
      campaign.updates.push(update);
      addAudit(campaign, user.id, "donor_update_posted", { update_id: update.id });
      return { id: update.id, body: update.body, author_name: update.author_name, created_at: update.created_at };
    }
    if (parts[3] === "findings" && method === "GET") {
      visibleCampaign(cid, user);
      return campaign.findings;
    }
    if (parts.length === 3 && method === "GET") {
      return campaignView(visibleCampaign(cid, user));
    }
    if (parts.length === 3 && method === "PATCH") {
      const campaign = visibleCampaign(cid, user, true);
      for (const key of ["pet_name", "species", "breed", "pet_age", "story", "vet_clinic"]) {
        if (body[key] !== undefined) (campaign as unknown as Record<string, unknown>)[key] = String(body[key]).trim();
      }
      if (body.goal_rm !== undefined) campaign.goal_rm = body.goal_rm === null ? null : Number(body.goal_rm);
      campaign.updated_at = nowIso();
      addAudit(campaign, user.id, "campaign_updated");
      return campaignView(campaign);
    }
  }

  // ---- Review ----
  if (clean === "/api/review/queue" && method === "GET") {
    if (!isStaff(user)) throw new ApiError(403, "Not allowed");
    const order: Record<string, number> = { high: 0, medium: 1, low: 2, none: 3 };
    return s.campaigns
      .filter((c) => c.status === "submitted")
      .sort((a, b) => (order[a.risk_level] ?? 3) - (order[b.risk_level] ?? 3))
      .map((c) => campaignView(c, true, true, true));
  }
  if (parts[1] === "review" && parts[2] === "campaigns" && parts[3]) {
    if (!isStaff(user)) throw new ApiError(403, "Not allowed");
    const campaign = findCampaign(Number(parts[3]));
    if (campaign.status === "draft") throw new ApiError(404, "Campaign not found");
    if (parts[4] === "decision" && method === "POST") {
      if (campaign.status !== "submitted") throw new ApiError(409, "Only submitted campaigns can be reviewed");
      const action = String(body.action || "");
      const reason = String(body.reason || "").trim();
      if ((action === "reject" || action === "request_info") && reason.length < 3) {
        throw new ApiError(422, "A reason is required for this action");
      }
      const statusMap: Record<string, string> = { approve: "approved", reject: "rejected", request_info: "needs_info" };
      if (!statusMap[action]) throw new ApiError(422, "Invalid action");
      campaign.status = statusMap[action];
      const now = nowIso();
      if (action === "approve") {
        campaign.decided_at = now;
        campaign.public_at = now;
      } else if (action === "reject") {
        campaign.decided_at = now;
      }
      campaign.review_actions.push({
        id: s.nextIds.review++,
        campaign_id: campaign.id,
        reviewer_id: user.id,
        reviewer_name: user.name,
        action,
        reason,
        created_at: now,
      });
      addAudit(campaign, user.id, `review_${action}`, { action, reason });
      return reviewDetail(campaign);
    }
    if (method === "GET") return reviewDetail(campaign);
  }

  // ---- Admin (minimal for showcase) ----
  if (clean === "/api/admin/users" && method === "GET") {
    if (user.role !== "admin") throw new ApiError(403, "Not allowed");
    return s.users;
  }
  if (clean === "/api/admin/audit" && method === "GET") {
    if (user.role !== "admin") throw new ApiError(403, "Not allowed");
    return s.campaigns.flatMap((c) =>
      c.audit_logs.map((log) => ({
        ...log,
        entity_type: "campaign",
        entity_id: c.id,
        action: log.action,
      })),
    );
  }

  throw new ApiError(404, `Static demo endpoint not available: ${method} ${clean}`);
}
