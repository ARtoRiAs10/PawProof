import { defineConfig } from "@playwright/test";

const baseURL = process.env.SHOWCASE_BASE_URL || "https://artorias10.github.io/PawProof";

export default defineConfig({
  testDir: "./scripts",
  testMatch: "showcase.spec.ts",
  timeout: 180_000,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL },
});
