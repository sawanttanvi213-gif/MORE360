import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { open, PAGES, signIn } from "./helpers";

const check = async (page: import("@playwright/test").Page) => (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`);
const EXTRA = ["/projects?view=board", "/projects?view=timeline", "/projects?view=calendar", "/resources?tab=people", "/prioritization?tab=matrix", "/prioritization?tab=optimizer", "/prioritization?tab=sensitivity", "/finance?tab=projects", "/departments/youth?tab=work", "/departments/marketing?tab=work", "/departments/realestate?tab=work", "/scenarios?new=1", "/settings?tab=automation"];

test("sign-in page has no detectable accessibility problems", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Demonstration accounts" })).toBeVisible();
  expect(await check(page)).toEqual([]);
});

for (const path of [...PAGES.map(([p]) => p), ...EXTRA]) {
  test(`no detectable accessibility problems on ${path}`, async ({ page }) => {
    await signIn(page, "executive");
    await open(page, path);
    expect(await check(page)).toEqual([]);
  });
}

test("a dialog traps focus, closes with Escape and returns focus", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/projects");
  const trigger = page.getByRole("button", { name: "Propose project" });
  await trigger.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(await check(page)).toEqual([]);
  for (let i = 0; i < 30; i++) await page.keyboard.press("Tab");
  expect(await page.evaluate(() => !!document.activeElement?.closest("[role=dialog]"))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(trigger).toBeFocused();
});

test("the first Tab stop skips to the content", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toHaveText(/skip/i);
});
