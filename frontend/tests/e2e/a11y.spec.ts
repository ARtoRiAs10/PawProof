import { test, expect, Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

async function expectNoSeriousViolations(page: Page, label: string) {
  // @axe-core/playwright can resolve a different playwright-core type version;
  // cast the fixture to its constructor type at this boundary only.
  const results = await new AxeBuilder({
    page: page as unknown as ConstructorParameters<typeof AxeBuilder>[0]["page"],
  })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  const serious = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  const summary = serious.map((v) => ({
    id: v.id,
    impact: v.impact,
    help: v.help,
    nodes: v.nodes.slice(0, 3).map((n) => n.target.join(" ")),
  }));
  expect(summary, `${label} accessibility violations`).toEqual([]);
}

test("public pages pass axe accessibility checks", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Help more pets/i })).toBeVisible();
  await expectNoSeriousViolations(page, "home");

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await expectNoSeriousViolations(page, "login");

  await page.goto("/campaigns/nibble-the-playful-kitten");
  await expect(page.getByRole("heading", { name: "Help Nibble" })).toBeVisible();
  await expectNoSeriousViolations(page, "public campaign");
});

test("logged-in pages pass axe accessibility checks", async ({ page }) => {
  // Log in as demo rescuer via the UI quick-fill button.
  await page.goto("/login");
  await page.getByRole("button", { name: "Use this account" }).first().click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expectNoSeriousViolations(page, "dashboard");

  await page.goto("/campaigns/new?demo=1");
  await expect(page.locator("#pet-name")).toHaveValue("Mocha");
  await expectNoSeriousViolations(page, "campaign form");

  const draftId = await page.evaluate(async () => {
    const campaigns = await (await fetch("/api/campaigns", { credentials: "include" })).json();
    const draftWithBill = campaigns.find(
      (c: { status: string; bill: unknown }) => c.status === "draft" && c.bill,
    );
    return draftWithBill?.id as number;
  });
  await page.goto(`/campaigns/manage/${draftId}/bill-review`);
  await expect(page.getByRole("heading", { name: "OCR result" })).toBeVisible();
  await expectNoSeriousViolations(page, "bill review");

  await page.getByRole("button", { name: "Log out" }).click();
  await page.goto("/login");
  await page.getByRole("button", { name: "Use this account" }).nth(1).click();
  await expect(page).toHaveURL(/\/reviewer\/queue$/);
  await expect(page.getByRole("heading", { name: "Baobob" })).toBeVisible();
  await expectNoSeriousViolations(page, "reviewer queue");
});
