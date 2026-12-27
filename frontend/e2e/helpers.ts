import { expect, type Page } from "@playwright/test";

export type Role = "executive" | "analyst" | "manager" | "coordinator" | "employee" | "viewer" | "admin";
export const HEADERS = { "x-more360": "1" };
export const PASSWORD = process.env.DEMO_PASSWORD ?? "demo-more360";

export async function signIn(page: Page, role: Role) {
  const r = await page.request.post("/api/auth/login", { headers: HEADERS, data: { email: `${role}@demo.more360`, password: PASSWORD } });
  expect(r.ok()).toBeTruthy();
}

/** Open a page and wait until nothing on it is still loading. */
export async function open(page: Page, path: string) {
  await page.goto(path);
  await expect(page.locator("main h1").first()).toBeVisible();
  await expect(page.locator("main [role=status]")).toHaveCount(0);
}

export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  return errors;
}

export const PAGES = [
  ["/", "Executive Overview"], ["/my-workspace", "My Workspace"], ["/projects", "Project Portfolio"], ["/tasks", "Tasks & Milestones"], ["/resources", "Teams & Resources"], ["/prioritization", "Strategic Prioritization"], ["/finance", "Financial Analytics"],
  ["/performance", "Performance Analytics"], ["/scenarios", "Scenario Planner"], ["/departments", "Department Workspaces"], ["/assistant", "MORE Insights"], ["/reports", "Reports"], ["/settings", "Settings"], ["/data", "Data Management"],
] as const;
