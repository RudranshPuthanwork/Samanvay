import AxeBuilder from "@axe-core/playwright";
import { type Page, expect, test } from "@playwright/test";

const BOOT_MS = 90_000;
const figure = (page: Page, name: RegExp) => page.getByRole("figure", { name });

test("all eight figures open, and the page is accessible", async ({ page }) => {
  await page.goto("/case-study/");
  await expect(page.getByRole("figure")).toHaveCount(8);
  for (const theme of ["dark", "light"] as const) {
    await page.emulateMedia({ colorScheme: theme });
    await page.reload();
    await expect(page.getByRole("figure")).toHaveCount(8);
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
  }
});

test("the figures run the planner's own code", async ({ page }) => {
  await page.goto("/case-study/");
  const search = figure(page, /What a look is worth/);
  await search.getByRole("button", { name: /column 5, row 3/ }).click();
  await expect(search.getByText(/something seen/)).toBeVisible({ timeout: BOOT_MS });
  await expect(search.getByRole("status")).toContainText("Computed in this browser");

  const auction = figure(page, /Who takes which rescue/);
  await auction.getByRole("button", { name: "Another set" }).click();
  await expect(auction.getByRole("status")).toContainText("Computed in this browser");

  const verdict = figure(page, /Fact or value/);
  await verdict.getByRole("button", { name: /One point of risk/ }).click();
  await expect(verdict.getByText(/by the commander's standing policy/).first()).toBeVisible({ timeout: 30_000 });

  const lease = figure(page, /A promise with an end time/);
  await lease.getByRole("slider", { name: /^For/ }).fill("40");
  await expect(lease.getByText(/the lease still running/)).toBeVisible();

  const log = figure(page, /Rewrite the record/);
  await log.getByRole("button", { name: "Change one number" }).click();
  await expect(log.getByText("Record 4 was changed after it was written")).toBeVisible({ timeout: 60_000 });
  await log.getByRole("checkbox").check();
  await expect(log.getByText(/every link intact/)).toBeVisible();
  await expect(log.getByText(/Someone without the key/)).toBeVisible();

  const futures = figure(page, /Two plans, the same luck/);
  await futures.getByRole("button", { name: "Draw other futures" }).click();
  await expect(futures.getByRole("status")).toContainText("Computed in this browser", { timeout: 60_000 });

  const mission = figure(page, /every decision/);
  const before = await mission.getByRole("img").textContent();
  await mission.getByRole("button", { name: "Run this mission again" }).click();
  await expect(mission.getByRole("status")).toContainText("Computed in this browser", { timeout: 60_000 });
  expect(await mission.getByRole("img").textContent()).toBe(before);
});

test("the page fits a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/case-study/");
  await expect(page.getByRole("figure")).toHaveCount(8);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
