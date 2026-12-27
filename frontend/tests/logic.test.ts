import { describe, expect, it } from "vitest";
import { change, METRICS } from "@/components/scenario-results";
import { complete, newAssumption } from "@/components/scenario-assumptions";
import { addDays, day, daysBetween, money, moneyShort, percent, plural } from "@/lib/format";
import { filterProjects } from "@/lib/projects";
import type { ProjectRow } from "@/lib/types";

const project = (id: number, x: Partial<ProjectRow> = {}) => ({ id, code: `P${id}`, name: `Project ${id}`, status: "Active", health: "On track", department_id: 1, department: "Marketing", owner_id: 1, owner: "Ana", objective: "", target_date: "2026-07-01", completed_date: null, flags: [], ...x }) as unknown as ProjectRow;

describe("formatting", () => {
  it("never shows a missing number as zero", () => {
    expect([money(null), percent(undefined), moneyShort(NaN)]).toEqual(["Not available", "Not available", "Not available"]);
    expect(money(0)).toBe("$0");
  });
  it("keeps calendar days fixed in any time zone", () => {
    expect(day("2026-01-01")).toBe("1 Jan 2026");
    expect(addDays("2026-02-27", 3)).toBe("2026-03-02");
    expect(daysBetween("2026-03-01", "2026-03-15")).toBe(14);
  });
  it("uses the singular for one", () => expect([plural(1, "person", "people"), plural(2, "person", "people")]).toEqual(["1 person", "2 people"]));
});

describe("project filters", () => {
  const rows = [project(1, { status: "Archived" }), project(2, { status: "Completed", completed_date: "2026-05-10" }), project(3), project(4, { health: "At risk", flags: [{ key: "no_owner", text: "", severity: "warning" }] as never }), project(5, { status: "Proposed", health: "At risk" })];
  const ids = (f: Record<string, string>) => filterProjects(rows, f).map((r) => r.id);
  it("hides archived projects until asked and puts running work at risk first", () => {
    expect(ids({})).toEqual([4, 3, 5, 2]);
    expect(ids({ status: "Archived" })).toEqual([1]);
  });
  it("counts only running projects as requiring attention", () => expect(ids({ flag: "attention" })).toEqual([4]));
  it("combines search, flag and completion dates", () => {
    expect(ids({ search: "project 4", flag: "no_owner" })).toEqual([4]);
    expect(ids({ status: "Completed", from: "2026-05-01", to: "2026-05-31" })).toEqual([2]);
    expect(ids({ status: "Completed", from: "2026-06-01" })).toEqual([]);
  });
});

describe("scenario assumptions", () => {
  it("does not calculate until the needed fields are filled in", () => {
    const hire = newAssumption("add_employee", "2026-06-15");
    expect(complete(hire)).toBe(false);
    expect(complete({ ...hire, params: { ...hire.params, skills: ["Program Facilitation"] } })).toBe(true);
    expect(complete({ kind: "add_project", params: { existing: true, project_id: null } })).toBe(false);
  });
  it("describes changes by whether they help", () => {
    const metric = METRICS.find((m) => m.key === "budget_remaining")!;
    const c = change(metric, { budget_remaining: 5000 } as never, { budget_remaining: 9000 } as never)!;
    expect(c.text).toBe("-$4,000");
    expect(c.tone).toContain("critical");
  });
});
