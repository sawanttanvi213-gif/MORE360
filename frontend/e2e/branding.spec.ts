import { expect, type Page, test } from "@playwright/test";
import { open, signIn, watchErrors } from "./helpers";

const DEPARTMENTS: [string, string, string][] = [
  ["Real Estate", "real-estate", "realestate"], ["Youth Entrepreneurship", "youth", "youth"], ["Community Development", "community", "community"],
  ["Marketing & MOREtv", "marketing", "marketing"], ["Green Energy", "green-energy", "energy"], ["Website & Digital Management", "digital", "digital"],
  ["Administration & Business Operations", "administration", "admin"],
];

/** Every picture on screen has loaded and nothing spills sideways. */
async function sound(page: Page) {
  await expect.poll(() => page.evaluate(() => [...document.images].filter((i) => i.getClientRects().length && !(i.complete && i.naturalWidth)).length)).toBe(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
}

test("each department card has its own picture, count and link", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, "executive");
  await open(page, "/departments");
  const cards = page.locator("main li");
  await expect(cards).toHaveCount(7);
  const data: { name: string; active: number }[] = await (await page.request.get("/api/departments")).json();
  for (const [name, file, path] of DEPARTMENTS) {
    const card = cards.filter({ hasText: name });
    await card.scrollIntoViewIfNeeded();
    await expect(card.locator("img")).toHaveAttribute("src", new RegExp(`${file}\\.`));
    await expect(card).toContainText(`${data.find((d) => d.name === name)!.active} active project`);
    await expect(card.getByRole("link")).toHaveAttribute("href", `/departments/${path}`);
  }
  await sound(page);
  expect(errors).toEqual([]);
});

for (const width of [1440, 1024, 768, 390])
  test(`illustrated pages hold together at ${width} pixels`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/login");
    const hero = page.getByRole("img", { name: /joined by one path/ });
    if (width >= 768) expect((await hero.boundingBox())!.x).toBeGreaterThan((await page.getByLabel("Email").boundingBox())!.x);
    else await expect(hero).toBeHidden();
    await sound(page);
    await signIn(page, "executive");
    await open(page, "/");
    await expect(page.getByText(/^Good (morning|afternoon|evening), Eleanor$/)).toBeVisible();
    await expect(page.getByRole("link", { name: /^Active projects/ })).toBeInViewport({ ratio: 1 });
    await sound(page);
    await open(page, "/scenarios");
    await sound(page);
  });

test("the Scenario Planner introduction gives way to the comparison", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/scenarios");
  const picture = page.getByRole("img", { name: /three paths/ });
  await expect(page.getByRole("region", { name: "Scenario comparison" })).toBeVisible();
  await expect(picture).toHaveCount(0);
  const boxes = page.getByRole("checkbox", { name: /^Compare/ });
  for (const box of await boxes.all()) if (await box.isChecked()) await box.uncheck();
  await expect(picture).toBeVisible();
  await boxes.first().check();
  await expect(picture).toHaveCount(0);
});
