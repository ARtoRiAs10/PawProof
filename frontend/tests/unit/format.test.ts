import { describe, expect, it } from "vitest";
import { formatDate, formatRM, progressPercent, statusLabel, truncate } from "@/lib/format";
import { siteConfig } from "@/config/site";

describe("format helpers", () => {
  it("formats RM amounts with two decimals", () => {
    expect(formatRM(348)).toBe("RM 348.00");
    expect(formatRM(1234.5)).toBe("RM 1,234.50");
  });

  it("handles missing amounts safely", () => {
    expect(formatRM(null)).toBe("RM 0.00");
    expect(formatRM(undefined)).toBe("RM 0.00");
  });

  it("computes and clamps progress", () => {
    expect(progressPercent(100, 450)).toBe(22.2);
    expect(progressPercent(999, 260)).toBe(100);
    expect(progressPercent(50, 0)).toBe(0);
    expect(progressPercent(50, null)).toBe(0);
  });

  it("truncates long text", () => {
    expect(truncate("short", 10)).toBe("short");
    expect(truncate("0123456789abcdef", 10)).toBe("012345678…");
  });

  it("maps statuses and dates", () => {
    expect(statusLabel("needs_info")).toBe("Needs info");
    expect(statusLabel("approved")).toBe("Approved");
    expect(formatDate(null)).toBe("—");
    expect(formatDate("2026-01-05T09:00:00Z")).not.toBe("—");
  });

  it("demo config contains only synthetic demo accounts", () => {
    expect(siteConfig.demoAccounts.length).toBeGreaterThanOrEqual(3);
    for (const account of siteConfig.demoAccounts) {
      expect(account.email.endsWith("@demo.pawproof.my")).toBe(true);
    }
  });
});
