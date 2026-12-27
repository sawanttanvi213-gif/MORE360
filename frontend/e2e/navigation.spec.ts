import { expect, test } from "@playwright/test";
import { open, PAGES, signIn, watchErrors } from "./helpers";

test("sign-in form protects the application", async ({ page }) => {
  await page.goto("/finance");
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel("Email").fill("executive@demo.more360");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "incorrect" })).toBeVisible();
});

test("every sidebar item opens its page without errors", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, "executive");
  await open(page, "/");
  const nav = page.getByRole("navigation").first();
  const links = await nav.getByRole("link").allInnerTexts();
  expect(links).toHaveLength(PAGES.length);
  for (const [i, [path, title]] of PAGES.entries()) {
    await nav.getByRole("link", { name: links[i].trim() }).click();
    await expect(page).toHaveURL(new RegExp(`${path === "/" ? "/" : path}$`));
    await expect(page.locator("main h1").first()).toHaveText(title);
    await expect(page.locator("main [role=status]")).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});

test("the sidebar collapses and keeps its links named", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("button", { name: "Collapse" }).click();
  await expect(page.getByRole("link", { name: "Project Portfolio" })).toBeVisible();
  await page.getByRole("button", { name: "Expand" }).click();
});

test("overview figures open the records behind them", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  const card = page.getByRole("link", { name: /^Active projects/ });
  const count = Number((await card.innerText()).match(/\n(\d+)/)![1]);
  await card.click();
  await expect(page).toHaveURL(/status=Active/);
  await expect(page.getByText(new RegExp(`^${count} projects? shown of`))).toBeVisible();
});

test("overview filters change the figures and stay in the address", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("combobox", { name: "Department" }).selectOption({ label: "Marketing & MOREtv" });
  await expect(page).toHaveURL(/department_id=\d+/);
  await expect(page.getByRole("link", { name: /^Active projects/ })).toContainText("4");
  await page.reload();
  await expect(page.getByRole("link", { name: /^Active projects/ })).toContainText("4");
});

test("portfolio search, filters and views work together", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/projects");
  await page.getByPlaceholder("Search name, code, owner").fill("riverside");
  await expect(page.getByRole("link", { name: "Riverside Duplex Renovation" })).toBeVisible();
  await expect(page.getByText(/^1 project shown/)).toBeVisible();
  for (const view of ["Board", "Timeline"]) {
    await page.getByRole("tab", { name: view }).click();
    await expect(page.getByText("Riverside Duplex Renovation").first()).toBeVisible();
  }
  await page.getByRole("tab", { name: "Calendar" }).click();
  await page.getByRole("button", { name: "Next month" }).click(); // its target date is next month
  await expect(page.getByText("Riverside Duplex Renovation").first()).toBeVisible();
});

for (const [role, hidden] of [["viewer", ["Financial Analytics", "Scenario Planner", "Data Management", "My Workspace"]], ["employee", ["Financial Analytics", "Scenario Planner"]], ["coordinator", ["Financial Analytics", "Scenario Planner"]]] as const) {
  test(`${role} sees only permitted sections`, async ({ page }) => {
    await signIn(page, role);
    await open(page, "/");
    for (const name of hidden) await expect(page.getByRole("link", { name, exact: true })).toHaveCount(0);
    expect((await page.request.get("/api/finance")).status()).toBe(403);
  });
}

test("a viewer is offered no way to change a project", async ({ page }) => {
  await signIn(page, "viewer");
  await open(page, "/projects");
  await expect(page.getByRole("button", { name: "Propose project" })).toHaveCount(0);
  await page.getByRole("link", { name: "Riverside Duplex Renovation" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Riverside Duplex Renovation" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Edit" })).toHaveCount(0);
});

for (const width of [1440, 1024, 768, 390]) {
  test(`no page scrolls sideways at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page, "executive");
    for (const [path] of PAGES) {
      await open(page, path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), path).toBeLessThanOrEqual(0);
    }
  });
}

test("the phone menu opens, navigates and closes", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await signIn(page, "executive");
  await open(page, "/");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Scenario Planner" }).click();
  await expect(page.locator("main h1").first()).toHaveText("Scenario Planner");
});

test("a manager opens other departments without seeing their property finances", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, "manager");
  for (const code of ["realestate", "youth", "community", "marketing", "energy", "digital", "admin"]) {
    await open(page, `/departments/${code}?tab=work`);
    if (code === "realestate") await expect(page.getByText("This information is restricted for your role")).toBeVisible();
  }
  expect(errors).toEqual([]);
});
