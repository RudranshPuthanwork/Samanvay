import AxeBuilder from "@axe-core/playwright";
import { type Page, expect, test } from "@playwright/test";

const BOOT_MS = 90_000;
const startButton = (page: Page) => page.getByRole("button", { name: "Start this mission" });
const clock = (page: Page) => page.getByLabel("Mission clock");

async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
}

async function open(page: Page, hash: string) {
  await page.goto(`/#${hash}`);
  await expect(startButton(page)).toBeVisible({ timeout: BOOT_MS });
}

async function start(page: Page) {
  await startButton(page).click();
  await expect(clock(page)).toBeVisible();
}

test("the planner starts in the browser and the brief is accessible", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5");
  await expect(page.getByText("Running in this browser")).toBeVisible();
  await accessible(page);
  await page.getByRole("button", { name: "Scenario lab" }).click();
  await accessible(page);
  await page.getByRole("button", { name: "Dark" }).click();
  await accessible(page);
});

test("an order that is not understood in full comes back before anything starts", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5");
  await page.getByText("Orders, policy and rivals").click();
  const order = page.getByRole("textbox", { name: "Mission objective" });
  await order.fill("Search sector B, then paint the bridge.");
  await startButton(page).click();
  await expect(page.getByText(/Not understood, and ignored: .*bridge/)).toBeVisible();
  await expect(clock(page)).toBeHidden();
  await accessible(page);
  await page.getByRole("button", { name: "Start without that part" }).click();
  await expect(clock(page)).toBeVisible();
});

test("a question reaches the commander, and the answer is theirs", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5");
  await start(page);
  await page.getByRole("button", { name: "20×" }).click();
  const question = page.getByRole("dialog");
  await expect(question).toBeVisible({ timeout: 120_000 });
  await page.keyboard.press("Space");
  await accessible(page);
  await question.getByRole("listbox").focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(question).toBeHidden();
  await expect(page.getByText(/operator chose/i).first()).toBeVisible();
  await page.getByRole("button", { name: "End mission" }).click();
  await expect(page.getByText(/^Signature: Key/)).toBeVisible();
  await accessible(page);
});

test("a zone can be closed in the browser", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5");
  await start(page);
  await page.getByRole("button", { name: "Close a zone" }).click();
  await page.locator("div.map").focus();
  for (const key of ["ArrowRight", "Enter", "Shift+ArrowRight", "Enter", "Shift+ArrowDown", "Enter"]) {
    await page.keyboard.press(key);
  }
  await page.getByRole("button", { name: "Close it" }).click();
  await page.getByRole("button", { name: "End mission" }).click();
  await expect(page.getByText(/^Signature: Key/)).toBeVisible();
});

test("a link to a rival the browser cannot run says so and still loads", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5&rival=B3");
  await expect(page.getByRole("alert")).toContainText("OR-Tools");
});

test("a scenario from the lab can be started", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5");
  await page.getByRole("button", { name: "Scenario lab" }).click();
  await page.getByRole("button", { name: "One Cargo drone more" }).click();
  await page.getByRole("button", { name: "Load this scenario" }).click();
  await start(page);
  await expect(page.getByRole("button", { name: /Cargo-2/ })).toBeVisible();
});

test("the walkthrough runs live to its last step", async ({ page }) => {
  await page.goto("/#view=walkthrough");
  const next = page.locator("section[aria-labelledby=beat-title] button.is-primary");
  await expect(next).toBeEnabled({ timeout: BOOT_MS });
  for (let step = 2; step <= 10; step += 1) {
    await next.click();
    await expect(page.locator("#beat-title")).toContainText(`${step} of 10`);
    await expect(next).toBeEnabled({ timeout: 120_000 });
  }
  await expect(page.getByText(/Refused .*smoke/).first()).toBeVisible();
  await next.click();
  await expect(page.locator("#beat-title")).toBeHidden();
});

test("two planners run side by side", async ({ page }) => {
  await open(page, "family=F1&zone=vile_parle_west&seed=5&rival=B2&view=compare");
  await start(page);
  await page.keyboard.press("5");
  await expect(page.getByRole("region", { name: "Auction, no Foresight" })).toBeVisible();
  await expect(page.getByRole("img", { name: /Aid achieved so far/ })).toBeVisible();
  await expect(clock(page)).toContainText(/0[1-9]:/, { timeout: 60_000 });
  await page.keyboard.press("Space");
  await accessible(page);
});

test("the evaluation is readable without a mission", async ({ page }) => {
  await page.goto("/#view=results&run=browser");
  await expect(page.getByRole("heading", { name: /targets met/ })).toBeVisible();
  await accessible(page);
});

test("a phone gets a recorded mission", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByText(/at least 900 pixels wide/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();
  await expect(page.getByRole("list")).toContainText("takes the high pass");
  await accessible(page);
});
