import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { open, PAGES, type Role, signIn, watchErrors } from "./helpers";

test.use({ storageState: { cookies: [], origins: [] } });
const NAMES = ["Overview", "My work", "Projects", "Tasks", "People", "Money", "Try a decision", "Teams", "Ask a question", "Reports"];

test("the simple view opens first, on Marketing, MOREtv and Youth", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, "executive");
  await open(page, "/");
  await expect(page.getByRole("navigation").first().getByRole("link")).toHaveText(NAMES);
  await expect(page.locator("main section[aria-label]").getByRole("heading")).toHaveText(["Marketing", "MOREtv", "Youth"]);
  await expect(page.getByRole("region", { name: "MOREtv" })).toContainText("MOREtv Season 2");
  await expect(page.locator("main")).not.toContainText("Riverside Duplex");
  await page.getByRole("link", { name: "See all MOREtv projects" }).click();
  await expect(page.locator("main tbody tr")).toHaveCount(2);
  await page.getByRole("button", { name: "All three" }).click();
  await expect(page.locator("main tbody tr")).toHaveCount(10);
  await page.getByRole("button", { name: "Show more" }).click();
  expect((await page.locator("main tbody tr").allInnerTexts()).filter((t) => !/Marketing & MOREtv|Youth Entrepreneurship/.test(t))).toEqual([]);
  expect(errors).toEqual([]);
});

test("the full view brings everything back and the choice is kept", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("button", { name: "Full view", exact: true }).click();
  await expect(page.getByRole("link", { name: /^On-time delivery/ })).toBeVisible();
  await expect(page.getByRole("navigation").first().getByRole("link")).toHaveCount(PAGES.length);
  await page.reload();
  await expect(page.getByRole("link", { name: /^On-time delivery/ })).toBeVisible();
  await page.getByRole("button", { name: "Simple view" }).click();
  await expect(page.getByRole("region", { name: "MOREtv" })).toBeVisible();
});

test("money and people show the server's figures for one team at a time", async ({ page }) => {
  await signIn(page, "executive");
  const teams: { id: number; code: string; name: string }[] = await (await page.request.get("/api/departments")).json(), youth = teams.find((t) => t.code === "YOUTH")!;
  const finance = await (await page.request.get(`/api/finance?department_id=${youth.id}`)).json();
  await open(page, "/finance");
  await expect(page.getByRole("button", { name: "Marketing & MOREtv" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Youth Entrepreneurship" }).click();
  await expect(page.locator("main")).toContainText(`${Math.round(finance.totals.budget_utilization)}% of budget`);
  await open(page, "/resources");
  await expect(page.getByRole("heading", { name: "People with too much work" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Weekly workload" })).toHaveCount(0);
  await page.getByRole("button", { name: /^Show more detail/ }).click();
  await expect(page.getByRole("heading", { name: "Weekly workload" })).toBeVisible();
});

test("tasks of a cancelled project stay out of the simple list", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/tasks");
  await expect(page.locator("main tbody tr")).toHaveCount(10);
  await expect(page.locator("main tbody")).not.toContainText("Pop-up Merchandise Store");
});

test("less common tools and sections stay reachable", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("button", { name: "More tools" }).click();
  await page.getByRole("link", { name: "Project ranking" }).click();
  await expect(page.locator("main h1")).toHaveText("Project ranking");
  await page.getByRole("button", { name: "3 more" }).click();
  await page.getByRole("tab", { name: "Portfolio optimizer" }).click();
  await expect(page.getByRole("heading", { name: "Recommended portfolio against current commitments" })).toBeVisible();
});

for (const role of ["manager", "coordinator", "employee", "viewer", "analyst", "admin"] as Role[])
  test(`every simple page the ${role} can reach opens without errors`, async ({ page }) => {
    const errors = watchErrors(page);
    await signIn(page, role);
    await open(page, "/");
    await expect(page.getByRole("region", { name: "Youth" })).toBeVisible();
    await page.getByRole("button", { name: "More tools" }).click();
    const paths = await page.getByRole("navigation").first().getByRole("link").evaluateAll((l) => l.map((a) => a.getAttribute("href")!));
    for (const path of paths) await open(page, path);
    expect(errors).toEqual([]);
  });

for (const width of [1440, 768, 390])
  test(`simple pages are accessible and fit at ${width} pixels`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width, height: 900 });
    await signIn(page, "executive");
    for (const path of [...PAGES.map(([p]) => p), "/departments/marketing", "/departments/youth"]) {
      await open(page, path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
      const found = (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations.map((v) => `${v.id}: ${v.nodes[0].target.join(" ")}`);
      expect(found, path).toEqual([]);
    }
  });

test("Youth shows the field trip survey and MOREtv shows its ideas", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("link", { name: "See the MOREtv show ideas" }).click();
  await expect(page.getByRole("tab", { name: "MOREtv ideas" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("main li h3")).toHaveCount(8);
  await expect(page.locator("main")).toContainText("None has been approved or scheduled here.");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await open(page, "/");
  await page.getByRole("link", { name: "See the field trips and survey" }).click();
  await expect(page.getByRole("heading", { name: "What the survey asks" })).toBeVisible();
  await expect(page.locator("main")).toContainText("Team challenge course");
  await expect(page.locator("main").getByText("Sample data", { exact: true })).toHaveCount(2);
  await expect(page.locator("main")).toContainText("Every answer shown is invented");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect(errors).toEqual([]);
});
