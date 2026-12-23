/**
 * Captures the five key PawProof screens at mobile (390px) and desktop (1440px)
 * using seeded demo data only. Outputs to <repo>/screenshots.
 *
 * Run (from frontend/):
 *   PLAYWRIGHT_BASE_URL=http://127.0.0.1:3100 npx playwright test --config=playwright.screenshots.config.ts
 */
import { test, expect, Browser, BrowserContext, Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:3000";
const OUT_DIR = path.resolve(__dirname, "../../screenshots");
const DEMO_PASSWORD = "DemoPass123!";

const VIEWPORTS = [
  { name: "mobile", width: 390, height: 844 },
  { name: "desktop", width: 1440, height: 900 },
] as const;

async function newContext(browser: Browser, width: number, height: number): Promise<BrowserContext> {
  return browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 1,
    baseURL: BASE,
  });
}

async function login(page: Page, email: string): Promise<void> {
  await page.goto(`${BASE}/`);
  await page.evaluate(
    async ({ email, password }) => {
      const csrfRes = await fetch("/api/auth/csrf", { credentials: "include" });
      const { csrf_token } = await csrfRes.json();
      const res = await fetch("/api/auth/login", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf_token },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) throw new Error(`Demo login failed for ${email}`);
    },
    { email, password: DEMO_PASSWORD },
  );
}

async function waitForImages(page: Page): Promise<void> {
  await page.waitForFunction(() =>
    Array.from(document.images).every((img) => img.complete && img.naturalWidth > 0),
  );
}

async function capture(page: Page, name: string, viewport: string): Promise<void> {
  await page.waitForLoadState("networkidle");
  await waitForImages(page);
  // Every page must carry the Demo label.
  await expect(page.locator(".demo-bar")).toContainText("Demo");
  await page.screenshot({
    path: path.join(OUT_DIR, `${name}-${viewport}.png`),
    fullPage: true,
  });
}

fs.mkdirSync(OUT_DIR, { recursive: true });

for (const vp of VIEWPORTS) {
  test(`capture screens at ${vp.name} (${vp.width}px)`, async ({ browser }) => {
    // 1. Home page (logged out).
    const publicCtx = await newContext(browser, vp.width, vp.height);
    const publicPage = await publicCtx.newPage();
    await publicPage.goto(`${BASE}/`);
    await expect(publicPage.getByRole("heading", { name: /Help more pets/i })).toBeVisible();
    await expect(publicPage.getByRole("heading", { name: "Nibble" })).toBeVisible();
    await capture(publicPage, "home", vp.name);

    // 2. Campaign form (demo rescuer, prefilled demo data + demo files selected).
    const rescuerCtx = await newContext(browser, vp.width, vp.height);
    const rescuerPage = await rescuerCtx.newPage();
    await login(rescuerPage, "rescuer@demo.pawproof.my");
    await rescuerPage.goto(`${BASE}/campaigns/new?demo=1`);
    await expect(rescuerPage.locator("#pet-name")).toHaveValue("Mocha");
    await rescuerPage.setInputFiles("#photos", path.resolve(__dirname, "../public/demo/pet-demo.jpg"));
    await rescuerPage.setInputFiles("#bill", path.resolve(__dirname, "../public/demo/bill-demo.jpg"));
    await capture(rescuerPage, "campaign-form", vp.name);

    // 3. Bill review (rescuer, seeded draft campaign with unconfirmed OCR bill).
    const draftId = await rescuerPage.evaluate(async () => {
      const campaigns = await (await fetch("/api/campaigns", { credentials: "include" })).json();
      const draftWithBill = campaigns.find(
        (c: { status: string; bill: unknown }) => c.status === "draft" && c.bill,
      );
      if (!draftWithBill) throw new Error("No seeded draft campaign with a bill");
      return draftWithBill.id as number;
    });
    await rescuerPage.goto(`${BASE}/campaigns/manage/${draftId}/bill-review`);
    await expect(rescuerPage.getByRole("heading", { name: /OCR result/i })).toBeVisible();
    await expect(rescuerPage.locator("#bill-total")).not.toHaveValue("");
    await capture(rescuerPage, "bill-review", vp.name);

    // 4. Public campaign page (logged out).
    await publicPage.goto(`${BASE}/campaigns/nibble-the-playful-kitten`);
    await expect(publicPage.getByRole("heading", { name: "Help Nibble" })).toBeVisible();
    await expect(publicPage.locator(".sandbox-banner")).toContainText("SANDBOX PAYMENT");
    await capture(publicPage, "campaign-page", vp.name);

    // 5. Reviewer queue (demo reviewer).
    const reviewerCtx = await newContext(browser, vp.width, vp.height);
    const reviewerPage = await reviewerCtx.newPage();
    await login(reviewerPage, "reviewer@demo.pawproof.my");
    await reviewerPage.goto(`${BASE}/reviewer/queue`);
    await expect(reviewerPage.getByRole("heading", { name: "Baobob" })).toBeVisible();
    await capture(reviewerPage, "reviewer-queue", vp.name);

    await publicCtx.close();
    await rescuerCtx.close();
    await reviewerCtx.close();
  });
}
