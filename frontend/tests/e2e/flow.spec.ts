import { test, expect } from "@playwright/test";
import path from "node:path";

const petFile = path.resolve(__dirname, "../../public/demo/pet-demo.jpg");
const billFile = path.resolve(__dirname, "../../public/demo/bill-demo.jpg");

test("full journey: signup -> campaign -> OCR review -> reviewer approve -> public sandbox donation", async ({
  page,
}) => {
  const stamp = Date.now();
  const email = `rescuer+${stamp}@example.com`;
  const password = "Password123!";
  const petName = `Pixel${stamp.toString().slice(-5)}`;

  // 1. Sign up as a new rescuer.
  await page.goto("/signup");
  await expect(page.locator(".demo-bar")).toContainText("Demo");
  await page.fill("#signup-name", "Test Rescuer");
  await page.fill("#signup-email", email);
  await page.fill("#signup-password", password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { name: "Your campaigns" })).toBeVisible();

  // 2. Create a campaign with demo images.
  await page.getByRole("link", { name: "Start a new campaign" }).first().click();
  await expect(page).toHaveURL(/\/campaigns\/new$/);
  await page.fill("#pet-name", petName);
  await page.selectOption("#species", "Dog");
  await page.fill("#breed", "Mixed Breed");
  await page.fill("#pet-age", "3 years");
  await page.fill("#vet-clinic", "Demo Vet Clinic");
  await page.fill("#goal-rm", "300");
  await page.fill(
    "#story",
    "Pixel was found wandering near a bus stop with a injured paw. The vet needs to run an X-ray and prescribe antibiotics. Demo story for end-to-end testing.",
  );
  await page.setInputFiles("#photos", petFile);
  await page.setInputFiles("#bill", billFile);
  await page.getByRole("button", { name: "Save draft & review bill" }).click();

  // 3. Bill review: OCR has read the bill; confirm and submit.
  await expect(page).toHaveURL(/\/campaigns\/manage\/\d+\/bill-review$/);
  await expect(page.getByRole("heading", { name: "OCR result" })).toBeVisible();
  await expect(page.locator("#bill-total")).toHaveValue("348");
  await page.getByRole("button", { name: "Confirm bill details" }).click();
  await expect(page.locator(".alert-success")).toContainText("Bill details confirmed.");
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(page.locator(".alert-success")).toContainText("Submitted for review");
  await expect(page.getByRole("heading", { name: "Automatic checks" })).toBeVisible();
  await page.getByRole("link", { name: "Back to dashboard" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/(login)?$/);

  // 4. Log in as demo reviewer and approve the campaign.
  await page.goto("/login");
  await page.getByRole("button", { name: "Use this account" }).nth(1).click(); // demo reviewer
  await expect(page).toHaveURL(/\/reviewer\/queue$/);
  const card = page.locator("article", { hasText: petName });
  await expect(card).toBeVisible();
  await card.getByRole("link", { name: "Review campaign" }).click();
  await expect(page.getByRole("heading", { name: `Review campaign: ${petName}` })).toBeVisible();

  // Reason is required for reject/request_info.
  await page.getByRole("radio", { name: "Reject" }).check();
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.locator(".alert-error")).toContainText("Please give a reason");
  await page.getByRole("radio", { name: "Approve" }).check();
  await page.fill("#decision-reason", "Bill and story verified in demo test.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.locator(".alert-success")).toContainText("Decision recorded.");
  await expect(page.locator(".badge.status-approved")).toBeVisible();
  await expect(page.locator(".history-list")).toContainText("approve");
  await page.getByRole("button", { name: "Log out" }).click();

  // 5. Rescuer sees the public campaign page and makes a sandbox donation.
  await page.goto("/login");
  await page.fill("#login-email", email);
  await page.fill("#login-password", password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  const myCard = page.locator("article", { hasText: petName });
  await myCard.getByRole("link", { name: "View public page" }).click();
  await expect(page.getByRole("heading", { name: `Help ${petName}` })).toBeVisible();
  await expect(page.locator(".sandbox-banner")).toContainText("SANDBOX PAYMENT");
  await expect(page.getByText("RM 0.00").first()).toBeVisible();

  await page.fill("#donate-amount", "25");
  await page.fill("#donate-name", "Test Donor");
  await page.getByRole("button", { name: /Give \(sandbox\)/ }).click();
  await expect(page.locator(".alert-success")).toContainText("Sandbox payment recorded");
  await expect(page.getByText(/SBX-/)).toBeVisible();
  await expect(page.getByText("RM 25.00").first()).toBeVisible();

  // Share button gives feedback without errors.
  await page.getByRole("button", { name: "Share" }).click();
  await expect(page.locator(".share-wrap")).toContainText(/Shared|Link copied|Could not share/);
});

test("auth errors, role guard and unknown campaign show useful states", async ({ page }) => {
  await page.goto("/reviewer/queue");
  await expect(page.getByText("You need a reviewer or admin account")).toBeVisible();

  await page.goto("/login");
  await page.fill("#login-email", "nobody@example.com");
  await page.fill("#login-password", "wrong-password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.locator(".alert-error")).toContainText("Invalid email or password");

  await page.goto("/campaigns/does-not-exist");
  await expect(page.getByRole("heading", { name: "Campaign not found" })).toBeVisible();

  await page.goto("/campaigns/new");
  await expect(page).toHaveURL(/\/login$/);
});
