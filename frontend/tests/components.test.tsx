import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ColumnChart, ChartSection } from "@/components/charts";
import { EvaluateDialog, OverrideDialog } from "@/components/evaluation";
import { IntakeDialog } from "@/components/project-form";
import { DataTable } from "@/components/table";
import { api, ME, navigation, show } from "./setup";

const CRITERIA = ["Strategic Alignment", "Expected Impact"].map((name, i) => ({ key: `c${i}`, name, weight: 0.5, rubric: { 1: "Low", 2: "Some", 3: "Fair", 4: "Good", 5: "Best" } }));

describe("DataTable", () => {
  const rows = [{ id: 1, name: "Beta", score: 10 }, { id: 2, name: "Alpha", score: null }, { id: 3, name: "Gamma", score: 9 }];
  const names = () => screen.getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell")[0].textContent);
  it("sorts numbers as numbers and keeps missing values last in both directions", async () => {
    show(<DataTable caption="Scores" rows={rows} rowKey={(r) => r.id} columns={[{ key: "name", label: "Name" }, { key: "score", label: "Score", numeric: true }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Score" }));
    expect(names()).toEqual(["Gamma", "Beta", "Alpha"]);
    await userEvent.click(screen.getByRole("button", { name: "Score" }));
    expect(names()).toEqual(["Beta", "Gamma", "Alpha"]);
    expect(screen.getByRole("columnheader", { name: "Score" })).toHaveAttribute("aria-sort", "descending");
  });
  it("shows a helpful message instead of an empty table", () => {
    show(<DataTable caption="Scores" rows={[]} rowKey={() => 0} columns={[]} empty="No tasks match" />);
    expect(screen.getByText("No tasks match")).toBeVisible();
    expect(screen.queryByRole("table")).toBeNull();
  });
});

describe("charts", () => {
  it("offer the same numbers as a table", async () => {
    show(<ChartSection title="Spend" table={{ head: ["Month", "Spent"], rows: [["May", "$10"]] }}><ColumnChart label="Spend by month" data={[{ m: "May", v: 10 }]} x="m" series={[{ key: "v", label: "Spent" }]} format={String} /></ChartSection>);
    expect(screen.getByRole("img", { name: "Spend by month" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show table" }));
    expect(screen.getByRole("cell", { name: "$10" })).toBeVisible();
  });
});

describe("evaluation", () => {
  it("previews the weighted score and sends exactly what was chosen", async () => {
    const calls = api({ "GET /prioritization": { criteria: CRITERIA, projects: [] }, "GET /projects/7/evaluations": { history: [] }, "POST /prioritization/projects/7/evaluate": { score: 87.5 } }), close = vi.fn();
    show(<EvaluateDialog projectId={7} name="Cohort 6" open onClose={close} />);
    expect(await screen.findByText("after all criteria are scored")).toBeVisible();
    await userEvent.click(within(screen.getByRole("radiogroup", { name: "Strategic Alignment" })).getByRole("radio", { name: "5: Best" }));
    await userEvent.click(within(screen.getByRole("radiogroup", { name: "Expected Impact" })).getByRole("radio", { name: "4: Good" }));
    expect(screen.getByText("88 of 100")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Save evaluation" }));
    await waitFor(() => expect(close).toHaveBeenCalled());
    expect(calls.find((c) => c.method === "POST")!.body.scores).toEqual({ c0: 5, c1: 4 });
  });
  it("keeps the override open and explains when the server refuses it", async () => {
    api({ "POST /prioritization/projects/7/override": new Error("Only the Executive Director can override.") });
    const close = vi.fn();
    show(<OverrideDialog projectId={7} name="Cohort 6" open onClose={close} />);
    await userEvent.selectOptions(screen.getByLabelText(/Recommendation/), "Defer");
    await userEvent.type(screen.getByLabelText(/Justification/), "Sponsors asked us to wait a season.");
    await userEvent.click(screen.getByRole("button", { name: "Record override" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only the Executive Director can override.");
    expect(close).not.toHaveBeenCalled();
  });
});

describe("project intake", () => {
  const routes = (me: object) => ({ "GET /auth/me": me, "GET /lookups/skills": [{ id: 1, label: "Program Facilitation" }], "GET /lookups/departments": [{ id: 4, label: "Youth" }], "GET /lookups/strategic_objectives": [], "GET /lookups/employees": [], "POST /projects": { id: 12 } });
  const fill = async () => {
    await userEvent.type(await screen.findByLabelText(/Project name/), "Cohort 6");
    await userEvent.type(screen.getByLabelText(/Business objective/), "Teach business skills");
    await userEvent.selectOptions(screen.getByLabelText(/Department/), await screen.findByRole("option", { name: "Youth" }));
    await userEvent.selectOptions(screen.getByLabelText("Skill 1"), await screen.findByRole("option", { name: "Program Facilitation" }));
  };
  it("does not submit until skill shares total 100%", async () => {
    const calls = api(routes(ME));
    show(<IntakeDialog open onClose={() => {}} />);
    await fill();
    const share = screen.getByLabelText("Share of effort for skill 1, percent");
    await userEvent.clear(share); await userEvent.type(share, "60");
    await userEvent.click(screen.getByRole("button", { name: "Submit proposal" }));
    expect(screen.getByRole("alert")).toHaveTextContent("60%");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    await userEvent.clear(share); await userEvent.type(share, "100");
    await userEvent.click(screen.getByRole("button", { name: "Submit proposal" }));
    await waitFor(() => expect(navigation.push).toHaveBeenCalledWith("/projects/12?tab=decisions"));
    expect(calls.find((c) => c.method === "POST")!.body.skills).toEqual({ "1": 1 });
  });
  it("asks for money only when the role may see it", async () => {
    api(routes({ ...ME, finance_scope: "none" }));
    show(<IntakeDialog open onClose={() => {}} />);
    await waitFor(() => expect(screen.queryByLabelText(/Requested budget/)).toBeNull());
  });
});

describe("Optimizer", () => {
  it("explains why no portfolio fits instead of failing", async () => {
    api({ "GET /auth/me": ME, "GET /prioritization/recommendations": [], "GET /settings": { analysis: { forward_budget: 1000, threshold_reassess: 40, planning_percent: 80, horizon_weeks: 13 } }, "POST /prioritization/optimize": { status: "infeasible", message: "No plan can keep every required project within the current limits.", shortages: ["Short by 4 hours a week of Graphic Design."], weeks: [], skipped: [], assumptions: [], issues: [], current: { projects: [], project_ids: [] } } });
    const { Optimizer } = await import("@/components/optimizer"), { useMe } = await import("@/lib/hooks");
    const Ready = () => (useMe().data ? <Optimizer candidates={[]} /> : null);
    show(<Ready />);
    expect(await screen.findByText(/No plan can keep every required project/)).toBeVisible();
    expect(screen.getByText("Short by 4 hours a week of Graphic Design.")).toBeVisible();
  });
});

describe("simple view", () => {
  it("leaves out detail columns and brings them back in the full view", async () => {
    const { setView } = await import("@/lib/view"), { act } = await import("react");
    act(() => setView("simple"));
    show(<DataTable caption="Scores" rows={[{ id: 1, name: "Beta", score: 10 }]} rowKey={(r) => r.id} columns={[{ key: "name", label: "Name" }, { key: "score", label: "Score", detail: true }]} />);
    expect(screen.queryByRole("columnheader", { name: "Score" })).toBeNull();
    act(() => setView("full"));
    expect(screen.getByRole("columnheader", { name: "Score" })).toBeVisible();
    act(() => setView("simple"));
  });
});
