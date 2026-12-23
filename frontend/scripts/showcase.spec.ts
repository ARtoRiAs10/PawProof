/**
 * Captures social/Reddit showcase screenshots from the live GitHub Pages static
 * showcase (or SHOWCASE_BASE_URL). Outputs viewport screenshots into /screenshots.
 *
 * Run (from frontend/):
 *   npx playwright test --config=playwright.showcase.config.ts
 */
import { test, expect, Browser, Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const BASE = (process.env.SHOWCASE_BASE_URL || "https://artorias10.github.io/PawProof").replace(/\/$/, "");
const OUT_DIR = path.resolve(__dirname, "../../screenshots");

const VIEWPORTS = [
  { name: "mobile", width: 390, height: 844 },
  { name: "desktop", width: 1440, height: 900 },
] as const;

async function waitForImages(page: Page): Promise<void> {
  await page.waitForFunction(() =>
    Array.from(document.images).every((img) => img.complete && img.naturalWidth > 0),
  );
}

async function capture(page: Page, name: string, viewport: string): Promise<void> {
  await page.waitForLoadState("networkidle");
  await waitForImages(page);
  await page.evaluate(() => {
    document.documentElement.style.scrollBehavior = "auto";
    window.scrollTo(0, 0);
  });
  await page.waitForTimeout(150);
  await expect(page.locator(".demo-bar")).toContainText("Demo");
  await page.screenshot({
    path: path.join(OUT_DIR, `${name}-${viewport}.png`),
    fullPage: false,
  });
}

async function demoLogin(browser: Browser, viewport: { width: number; height: number }, buttonIndex: number): Promise<{ page: Page; close: () => Promise<void> }> {
  const ctx = await browser.newContext({
    viewport: { width: viewport.width, height: viewport.height },
    deviceScaleFactor: 1,
  });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/login/`, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Use this account" }).nth(buttonIndex).click();
  await page.waitForURL(/\/(dashboard|reviewer\/queue)\/?$/);
  return { page, close: () => ctx.close() };
}

fs.mkdirSync(OUT_DIR, { recursive: true });

for (const vp of VIEWPORTS) {
  test(`showcase screenshots at ${vp.name} (${vp.width}px) from live Pages`, async ({ browser }) => {
    // Public home + campaign page.
    const publicCtx = await browser.newContext({
      viewport: { width: vp.width, height: vp.height },
      deviceScaleFactor: 1,
    });
    const publicPage = await publicCtx.newPage();
    await publicPage.goto(`${BASE}/`, { waitUntil: "networkidle" });
    await expect(publicPage.getByRole("heading", { name: /Help more pets/i })).toBeVisible();
    await expect(publicPage.getByRole("heading", { name: "Nibble" })).toBeVisible();
    await capture(publicPage, "showcase-home", vp.name);

    await publicPage.goto(`${BASE}/campaigns/nibble-the-playful-kitten/`, { waitUntil: "networkidle" });
    await expect(publicPage.getByRole("heading", { name: "Help Nibble" })).toBeVisible();
    await expect(publicPage.locator(".sandbox-banner")).toContainText("SANDBOX PAYMENT");
    await capture(publicPage, "showcase-campaign", vp.name);

    // Rescuer demo -> bill review.
    const rescuer = await demoLogin(browser, vp, 0);
    await rescuer.page.goto(`${BASE}/campaigns/manage/4/bill-review/`, { waitUntil: "networkidle" });
    await expect(rescuer.page.getByRole("heading", { name: /OCR result/i })).toBeVisible();
    await capture(rescuer.page, "showcase-bill-review", vp.name);
    await rescuer.close();

    // Reviewer demo -> queue + detail.
    const reviewer = await demoLogin(browser, vp, 1);
    await expect(reviewer.page.getByRole("heading", { name: "Reviewer queue" })).toBeVisible();
    await expect(reviewer.page.getByRole("heading", { name: "Baobob" })).toBeVisible();
    await capture(reviewer.page, "showcase-reviewer-queue", vp.name);

    await reviewer.page.goto(`${BASE}/reviewer/3/`, { waitUntil: "networkidle" });
    await expect(reviewer.page.getByRole("heading", { name: /Review campaign: Baobob/i })).toBeVisible();
    await capture(reviewer.page, "showcase-reviewer-detail", vp.name);
    await reviewer.close();

    await publicCtx.close();
  });
}
