import { expect, test } from "@playwright/test";
import { open, PASSWORD, watchErrors } from "./helpers";

/** The fourteen-step executive story, driven only through the interface. */
test("an executive goes from a capacity problem to an approved plan and a report", async ({ page }) => {
  test.setTimeout(180_000);
  const errors = watchErrors(page), name = "Youth Entrepreneurship Program, Cohort 7";
  const step = (n: number, title: string, body: () => Promise<void>) => test.step(`${n}. ${title}`, body);
  const date = (days: number) => { const d = new Date(`${today}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };
  let today = "";

  await step(1, "sign in as the executive", async () => {
    await page.goto("/login");
    await page.getByRole("button", { name: /^Executive Director/ }).click();
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator("main h1")).toHaveText("Executive Overview");
    today = (await (await page.request.get("/api/auth/me")).json()).today;
  });
  await step(2, "see the capacity problem", async () => {
    await page.getByRole("button", { name: /Marketing & MOREtv is planned at \d+% of its available hours/ }).click();
    await expect(page.getByText(/hours a week planned against/)).toBeVisible();
  });
  await step(3, "investigate the people and projects behind it", async () => {
    await open(page, "/resources");
    await expect(page.getByRole("heading", { name: "Allocation conflicts" })).toBeVisible();
    await expect(page.getByRole("row", { name: /Omar Haddad.*Quarterly Print Magazine/ })).toBeVisible();
  });
  await step(4, "review budgets", async () => {
    await page.getByRole("link", { name: "Financial Analytics" }).click();
    await expect(page.getByText(/projects? forecast to finish over budget/)).toBeVisible();
  });
  await step(5, "propose a six-week youth program", async () => {
    await page.getByRole("link", { name: "Project Portfolio" }).click();
    await page.getByRole("button", { name: "Propose project" }).click();
    const form = page.getByRole("dialog");
    await form.getByLabel("Project name").fill(name);
    await form.getByLabel("Business objective").fill("Give 30 more young people practical business skills this winter");
    await form.getByLabel("Department").selectOption({ label: "Youth Entrepreneurship" });
    await form.getByLabel("Start date").fill(date(4));
    await form.getByLabel("Target date").fill(date(43));
    await form.getByLabel("Estimated hours").fill("340");
    await form.getByLabel("Requested budget (USD)").fill("21500");
    for (const [i, [skill, share]] of ([["Program Facilitation", 75], ["Event Coordination", 15], ["Project Management", 10]] as const).entries()) {
      if (i) await form.getByRole("button", { name: "Add a skill" }).click();
      await form.getByLabel(`Skill ${i + 1}`, { exact: true }).selectOption({ label: skill });
      await form.getByLabel(`Share of effort for skill ${i + 1}, percent`).fill(String(share));
    }
    await form.getByRole("button", { name: "Submit proposal" }).click();
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    await expect(page.getByText("Proposed", { exact: true }).first()).toBeVisible();
  });
  await step(6, "evaluate it against the criteria", async () => {
    await page.getByRole("button", { name: /^Evaluate/ }).first().click();
    const form = page.getByRole("dialog");
    for (const [criterion, score] of [["Strategic Alignment", 5], ["Expected Business or Community Impact", 5], ["Financial Feasibility", 4], ["Resource Availability", 2], ["Implementation Feasibility", 4], ["Time Sensitivity", 4]] as const)
      await form.getByRole("radiogroup", { name: criterion }).getByRole("radio", { name: new RegExp(`^${score}:`) }).click();
    await form.getByLabel("Evidence for Resource Availability").fill("Facilitators are committed to Cohort 5");
    await form.getByRole("button", { name: "Save evaluation" }).click();
    await expect(page.getByText(/Evaluated: \d+ of 100/)).toBeVisible();
  });
  await step(7, "compare it with an active project", async () => {
    await open(page, "/prioritization");
    await page.getByRole("checkbox", { name: new RegExp(name) }).check();
    await page.getByRole("checkbox", { name: /Quarterly Print Magazine/ }).check();
    await page.getByRole("button", { name: "Compare selected" }).click();
    await expect(page.getByText(/ranks higher|scores higher|ranks above/i).first()).toBeVisible();
  });
  await step(8, "run the portfolio optimizer", async () => {
    await open(page, "/prioritization?tab=optimizer");
    await expect(page.getByRole("heading", { name: "Recommended portfolio against current commitments" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Deferred", exact: true })).toBeVisible();
  });
  await step(9, "simulate launching with a part-time facilitator", async () => {
    await open(page, "/scenarios");
    await page.getByRole("button", { name: "New scenario" }).click();
    await page.getByLabel("Scenario name").fill("Scenario D: Cohort 7 with a part-time hire");
    await page.getByLabel("Add a change").selectOption({ label: "Add a project" });
    await page.getByLabel("Type of project").selectOption({ label: "A project already proposed" });
    await page.getByLabel("Proposed project").selectOption({ label: name });
    await expect(page.getByText(/This plan (does not fit|fits)/)).toBeVisible();
    await expect(page.getByText(/This plan does not fit/)).toBeVisible();
    await page.getByLabel("Add a change").selectOption({ label: "Add an employee or contractor" });
    await page.getByLabel("Name or role").fill("Part-time facilitator");
    const hours = page.getByRole("slider", { name: "Hours a week" });
    await hours.focus();
    for (let i = 0; i < 4; i++) await page.keyboard.press("ArrowRight");
    await page.getByLabel("Start", { exact: true }).fill(date(4));
    await page.getByRole("checkbox", { name: "Program Facilitation" }).check();
    await page.getByRole("checkbox", { name: "Event Coordination" }).check();
    await expect(page.getByText(/This plan fits/)).toBeVisible();
    await page.getByRole("button", { name: "Save scenario" }).click();
    await expect(page.getByText("Scenario saved")).toBeVisible();
  });
  await step(10, "compare the baseline with three alternatives", async () => {
    await page.getByRole("button", { name: "Back to comparison" }).click();
    await page.getByRole("checkbox", { name: /Compare Scenario C/ }).uncheck();
    await page.getByRole("checkbox", { name: /Compare Scenario D/ }).check();
    const table = page.getByRole("region", { name: "Scenario comparison" });
    await expect(table.getByRole("columnheader")).toHaveCount(5);
  });
  await step(11, "review the trade-offs", async () => {
    const tradeoffs = page.getByRole("row", { name: /^Trade-off/ });
    await expect(tradeoffs).toContainText("School Partnership Outreach would wait");
    await expect(tradeoffs).toContainText("more for new capacity");
  });
  await step(12, "ask the assistant to explain the recommendation", async () => {
    await open(page, "/assistant");
    await page.getByLabel("Your question").fill("What would happen if MORE launched a new six-week youth entrepreneurship program while maintaining its existing real estate and marketing commitments?");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    const reply = page.getByRole("article").first();
    for (const part of ["Recommended action", "Source records", "Limitations"]) await expect(reply.getByRole("heading", { name: new RegExp(part) })).toBeVisible();
    await expect(reply.getByText("Calculated finding").first()).toBeVisible();
  });
  await step(13, "approve the preferred scenario", async () => {
    await open(page, "/scenarios");
    await page.getByRole("button", { name: /^Scenario D/ }).last().click();
    await page.getByRole("button", { name: "Approve and apply" }).click();
    const form = page.getByRole("dialog");
    await expect(form.getByRole("button", { name: "Approve and apply" })).toBeDisabled();
    await form.getByLabel("Rationale").fill("Meets demand without postponing school partnerships");
    await form.getByRole("checkbox").check();
    await form.getByRole("button", { name: "Approve and apply" }).click();
    await expect(page.getByRole("dialog", { name: "Changes applied" })).toBeVisible();
    const projects: { name: string; status: string }[] = await (await page.request.get("/api/projects")).json();
    expect(projects.find((p) => p.name === name)?.status).toBe("Approved");
  });
  await step(14, "produce the executive decision report", async () => {
    await page.getByRole("link", { name: "Open the decision report" }).click();
    await expect(page.getByRole("heading", { name: "Decision taken" })).toBeVisible();
    await expect(page.getByText(/Meets demand without postponing school partnerships/).first()).toBeVisible();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "PDF" }).or(page.getByRole("link", { name: "PDF" })).click();
    expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
  });
  expect(errors).toEqual([]);
});
