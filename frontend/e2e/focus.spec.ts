import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { open, PAGES, type Role, signIn, watchErrors } from "./helpers";

// The stored choice is the full view, so this also covers someone who used it before.
const OTHERS = /green energy|real estate|community development|website & digital|administration & business|solar|renovation|property|properties|duplex|garden|donat/i;

for (const role of ["executive", "manager", "coordinator", "employee"] as Role[])
  test(`the ${role} finds only Marketing, MOREtv and Youth on every page`, async ({ page }) => {
    test.setTimeout(120_000);
    const errors = watchErrors(page);
    await signIn(page, role);
    const me = await (await page.request.get("/api/auth/me")).json(), projects = await (await page.request.get("/api/projects")).json();
    const paths = [...PAGES.map(([p]) => p).filter((p) => !(p === "/my-workspace" && !me.employee_id)), "/departments/marketing", "/departments/youth", "/departments/marketing?tab=work", "/departments/youth?tab=work", ...projects.slice(0, 3).map((p: { id: number }) => `/projects/${p.id}`)];
    for (const path of paths) {
      await page.goto(path);
      await expect(page.locator("main")).toContainText(/\w/); // A page the role may not open has no heading.
      await expect(page.locator("main [role=status]")).toHaveCount(0);
      if (path !== "/" && path !== "/departments") expect(await page.locator("body").innerText(), path).not.toMatch(OTHERS); // Those two name them as coming soon.
      for (const list of await page.locator("main select").all()) expect(await list.innerText(), path).not.toMatch(OTHERS);
      await expect(page.getByRole("group", { name: "How much to show" })).toHaveCount(0);
    }
    expect(errors.filter((e) => !/403/.test(e))).toEqual([]);
  });

test("the team is four people, on the sign-in page and in the app", async ({ page }) => {
  await page.goto("/login");
  await expect(page.locator("main li button")).toHaveText([/^Executive Director/, /^Marketing Manager/, /^Youth Coordinator/, /^Media Intern/]);
  await signIn(page, "executive");
  const people: { name: string }[] = await (await page.request.get("/api/resources/people")).json();
  expect(people).toHaveLength(4);
  await open(page, "/resources?tab=people");
  for (const p of people) await expect(page.locator("main")).toContainText(p.name);
});

test("the other departments are named as coming soon, with nothing behind them", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  await expect(page.locator("main section[aria-label]").getByRole("heading")).toHaveText(["Marketing", "MOREtv", "Youth"]);
  await expect(page.locator("main section").filter({ has: page.getByRole("heading", { name: "Coming soon" }) }).getByRole("listitem")).toHaveCount(5);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await open(page, "/departments");
  const soon = page.locator("main li").filter({ hasText: "Coming soon" });
  await expect(soon).toHaveCount(5);
  await expect(soon.getByRole("link")).toHaveCount(0);
  await expect(page.locator("main li").getByRole("link")).toHaveCount(2);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect((await page.request.get("/api/departments/energy")).status()).toBe(404);
});

const VIEWS: [Role, { nav: string[]; areas: string[]; sees: string[]; hides: string[] }][] = [
  ["executive", { nav: ["Overview", "My work", "Projects", "Tasks", "People", "Money", "Try a decision", "Teams", "Ask a question", "Reports"], areas: ["Marketing", "MOREtv", "Youth"], sees: ["Money spent, all areas", "Waiting for your answer", "Coming soon"], hides: ["How the trips were rated"] }],
  ["manager", { nav: ["Overview", "My work", "Projects", "Tasks", "People", "Money", "My team", "Ask a question", "Reports"], areas: ["Marketing", "MOREtv"], sees: ["Your team's money spent"], hides: ["Waiting for your answer", "Coming soon", "How the trips were rated", "Youth Entrepreneurship"] }],
  ["coordinator", { nav: ["Overview", "My work", "Projects", "Tasks", "People", "My team", "Ask a question", "Reports"], areas: ["Youth"], sees: ["How the trips were rated", "Sample data"], hides: ["money spent", "Coming soon", "MOREtv"] }],
  ["employee", { nav: ["My work", "Projects", "Tasks", "Ask a question"], areas: [], sees: ["Open tasks", "Here is your own work"], hides: ["money", "Coming soon", "Youth"] }],
];
for (const [role, want] of VIEWS)
  test(`the ${role} opens on their own view`, async ({ page }) => {
    await signIn(page, role);
    await open(page, "/");
    const main = page.locator("main"), nav = page.getByRole("navigation", { name: "Main" });
    await expect(nav.getByRole("link")).toHaveText(want.nav);
    await expect(main.locator("section[aria-label]").getByRole("heading")).toHaveText(want.areas);
    for (const t of want.sees) await expect(main).toContainText(t);
    await expect(main).not.toContainText("Loading");
    for (const t of want.hides) await expect(main).not.toContainText(t);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    const me = await (await page.request.get("/api/auth/me")).json(), all: { name: string; department_id: number }[] = await (await page.request.get("/api/projects")).json();
    await open(page, "/projects");
    const outside = role === "executive" ? [] : all.filter((p) => p.department_id !== me.department_id).map((p) => p.name);
    await expect(main.locator("tbody tr").first()).toBeVisible();
    for (const n of outside) await expect(main).not.toContainText(n);
    if (role === "employee") {
      const mine: { projects: { name: string }[] } = await (await page.request.get("/api/my-workspace")).json();
      for (const n of (await main.locator("tbody tr a").allInnerTexts())) expect(mine.projects.map((p) => p.name)).toContain(n);
    }
  });

test("the Executive Director and the Marketing Manager see different money", async ({ page }) => {
  const approved: number[] = [];
  for (const role of ["executive", "manager"] as Role[]) {
    await signIn(page, role);
    const f = await (await page.request.get("/api/finance")).json();
    approved.push(f.totals.approved_budget);
    await open(page, "/finance");
    await expect(page.locator("main")).toContainText(`$${(f.totals.approved_budget / 1000).toFixed(1)}K`);
    await expect(page.getByRole("group", { name: "Team", exact: true })).toHaveCount(role === "executive" ? 1 : 0);
  }
  expect(approved[0]).toBeGreaterThan(approved[1]);
});

test("a paused project with overdue tasks is never called on track", async ({ page }) => {
  await signIn(page, "executive");
  await open(page, "/");
  const card = page.getByRole("region", { name: "Marketing" }), podcast = card.getByRole("listitem").filter({ hasText: "Community Podcast" });
  await expect(card).toContainText("1 on hold");
  await expect(podcast).toContainText("Needs attention");
  await expect(podcast).toContainText("On hold. Planned for");
  await expect(page.locator("main")).toContainText("1 paused project still has overdue tasks");
  await open(page, "/projects?flag=paused_late");
  await expect(page.locator("main tbody tr")).toHaveCount(1);
});
