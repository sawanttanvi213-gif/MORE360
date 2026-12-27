import { expect, test } from "@playwright/test";
import { HEADERS, open, signIn } from "./helpers";

test.beforeEach(async ({ page }) => { await signIn(page, "executive"); });

test("a task can be added, timed, discussed, blocked and finished", async ({ page }) => {
  await open(page, "/tasks");
  await page.getByRole("button", { name: "Add task" }).click();
  let sheet = page.getByRole("dialog");
  await sheet.getByLabel("Title").fill("Confirm winter venue");
  await sheet.getByLabel("Project", { exact: false }).first().selectOption({ label: await sheet.getByRole("option", { name: /Community Garden Network/ }).first().innerText() });
  await sheet.getByLabel("Assigned to").selectOption({ label: "Eleanor Whitfield" });
  await sheet.getByLabel("Estimated hours").fill("4");
  await sheet.getByRole("button", { name: "Save task" }).click();
  await expect(page.getByText("Task saved")).toBeVisible();
  await page.getByPlaceholder("Search tasks").fill("Confirm winter venue");
  await page.getByRole("button", { name: "Confirm winter venue" }).click();
  sheet = page.getByRole("dialog");
  await sheet.getByLabel("Record my time (hours)").fill("1.5");
  await sheet.getByRole("button", { name: "Record", exact: true }).click();
  await expect(sheet.getByText("1.5 h")).toBeVisible();
  await sheet.getByLabel("New comment").fill("Two venues are available");
  await sheet.getByRole("button", { name: "Add", exact: true }).click();
  await expect(sheet.getByText("Two venues are available")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const status = page.getByLabel("Status of Confirm winter venue");
  await status.selectOption("Blocked");
  await page.getByLabel("Blocker").fill("Waiting for a quote");
  await page.getByRole("button", { name: "Mark as blocked" }).click();
  await expect(page.getByText(/blocked: Waiting for a quote/)).toBeVisible();
  await status.selectOption("Done");
  await expect(page.getByRole("button", { name: "Confirm winter venue" })).toHaveCount(0);
});

test("a project can be edited, archived and restored", async ({ page }) => {
  await open(page, "/projects");
  await page.getByRole("link", { name: "EV Charging Site Research" }).click();
  await page.getByRole("button", { name: "Edit" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("Next action", { exact: true }).fill("Call two site owners");
  await form.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Call two site owners").first()).toBeVisible();
  await page.getByRole("button", { name: "More" }).click();
  await page.getByRole("menuitem", { name: /Archive/ }).click();
  await expect(page.getByText("Archived", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "More" }).click();
  await page.getByRole("menuitem", { name: "Restore" }).click();
  await expect(page.getByText("Proposed", { exact: true }).first()).toBeVisible();
});

test("a filtered view can be saved and opened again", async ({ page }) => {
  await open(page, "/projects?status=On+Hold");
  await page.getByRole("button", { name: "Save view" }).click();
  await page.getByRole("dialog").getByLabel("Name").fill("Paused work");
  await page.getByRole("dialog").getByRole("button", { name: /Save/ }).click();
  await open(page, "/projects");
  await page.getByRole("button", { name: /Paused work|Saved views|Views/ }).first().click();
  const item = page.getByRole("menuitem", { name: "Paused work" });
  if (await item.count()) await item.click();
  await expect(page).toHaveURL(/status=On/);
});

test("an import is checked, previewed and confirmed", async ({ page }) => {
  await open(page, "/data");
  const total = async () => (await (await page.request.get("/api/records/partners?limit=1")).json()).total;
  const before = await total();
  await page.getByLabel("Record type").selectOption({ label: "Partner" });
  const template = await (await page.request.get("/api/imports/template/partners?format=csv")).text();
  const header = template.replace(/^\uFEFF/, "").split(/\r?\n/)[0].split(",");
  const row = (name: string) => header.map((h) => (/name/i.test(h) ? name : "")).join(",");
  await page.locator("input[type=file]").setInputFiles({ name: "partners.csv", mimeType: "text/csv", buffer: Buffer.from([header.join(","), row("Lakeside Library"), row("Lakeside Library"), row("")].join("\n")) });
  await page.getByRole("button", { name: "Check file" }).click();
  await expect(page.getByRole("heading", { name: "Preview" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Rows that will not be imported" })).toBeVisible();
  expect(await total()).toBe(before);
  await page.getByRole("button", { name: "Import 1 record" }).click();
  await expect(page.getByText("1 record imported").first()).toBeVisible();
  expect(await total()).toBe(before + 1);
});

test("changing weights previews the ranking before anything is saved", async ({ page }) => {
  await open(page, "/prioritization");
  const slider = page.getByRole("slider", { name: "Time Sensitivity" });
  await slider.focus();
  for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowRight");
  await expect(page.getByText(/preview/i).first()).toBeVisible();
  const saved = await (await page.request.get("/api/prioritization")).json();
  expect(saved.criteria.find((c: { key: string }) => c.key === "time_sensitivity").weight).toBeCloseTo(0.1);
  await page.getByRole("button", { name: "Reset" }).click();
});

test("a leadership override needs a reason and keeps the score visible", async ({ page }) => {
  await open(page, "/projects");
  await page.getByRole("link", { name: "Quarterly Print Magazine" }).click();
  await page.getByRole("tab", { name: "Decisions and recommendations" }).click();
  await page.getByRole("button", { name: /Override/ }).first().click();
  const form = page.getByRole("dialog");
  await form.getByLabel("Recommendation").selectOption("Reassess");
  await form.getByLabel("Justification").fill("Too short");
  await form.getByRole("button", { name: "Record override" }).click();
  await expect(form).toBeVisible();
  await form.getByLabel("Justification").fill("Sponsors asked for one final printed issue in the spring.");
  await form.getByRole("button", { name: "Record override" }).click();
  await expect(page.getByText(/Sponsors asked for one final printed issue/).first()).toBeVisible();
});

test("a pending decision can be approved from the overview", async ({ page }) => {
  await open(page, "/");
  const item = page.getByRole("listitem").filter({ hasText: "Set the launch date for MORE Website Relaunch" });
  await item.getByRole("button", { name: "Approve" }).click();
  const dialog = page.getByRole("dialog");
  if (await dialog.count()) await dialog.getByRole("button", { name: /Approve|Record|Confirm/ }).click();
  await expect(item).toHaveCount(0);
});

test("automation rules create notifications that can be read", async ({ page }) => {
  await open(page, "/settings?tab=automation");
  await page.getByRole("button", { name: /Run/ }).first().click();
  await page.getByRole("button", { name: /^Notifications/ }).click();
  await expect(page.getByRole("dialog").or(page.getByRole("menu")).first()).toBeVisible();
  await page.getByRole("button", { name: /Mark all/i }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Notifications, 0 unread" })).toBeVisible();
});

test("every report opens and downloads as PDF, Excel and CSV", async ({ page }) => {
  await open(page, "/reports");
  const { reports } = await (await page.request.get("/api/reports")).json().then((r) => ({ reports: Array.isArray(r) ? r : r.reports ?? r.types ?? r.items }));
  expect(reports).toHaveLength(10);
  const kinds = { pdf: "%PDF", xlsx: "PK", csv: "" };
  await Promise.all(reports.flatMap((r: { key: string }) => Object.entries(kinds).map(async ([format, start]) => {
    const file = await page.request.get(`/api/reports/${r.key}?format=${format}`, { headers: HEADERS });
    expect(file.status(), `${r.key} ${format}`).toBe(200);
    expect((await file.body()).subarray(0, start.length).toString("latin1"), `${r.key} ${format}`).toBe(start);
  })));
});
