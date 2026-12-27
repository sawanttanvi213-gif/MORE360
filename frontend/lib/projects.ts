import type { ProjectRow } from "./types";

export const FLAGS: Record<string, string> = {
  attention: "Requires attention", overdue: "Past target date", inactive: "No recent update", no_owner: "No owner", no_next_action: "No next action", blocked: "Blocked", behind: "Behind plan", missed_milestone: "Missed milestone", paused_late: "On hold with overdue tasks",
  over_budget: "Over budget", forecast_overrun: "Forecast over budget", near_budget: "Near budget limit", dependency: "Waiting on another project", no_metrics: "No success metrics",
};
export const RUNNING = ["Active", "Approved", "On Hold"];
/** Work that is moving or ready to start. A paused project is open, but not under way. */
export const UNDER_WAY = ["Active", "Approved"];

/** The one place that decides which rows match the filters in the address. */
export function filterProjects(rows: ProjectRow[], f: Record<string, string>): ProjectRow[] {
  const text = (f.search ?? "").trim().toLowerCase();
  const order = ["Active", "Approved", "On Hold", "Under Evaluation", "Proposed", "Completed", "Cancelled", "Archived"], health = ["At risk", "Needs attention"];
  // Running work first, then the ones that need attention.
  const rank = (r: ProjectRow) => order.indexOf(r.status) * 10 + (health.includes(r.health) ? health.indexOf(r.health) : 5);
  return rows.filter((r) =>
    (f.status === "all" || (f.status ? r.status === f.status : f.flag || f.health || r.status !== "Archived")) &&
    (!f.department || String(r.department_id) === f.department) && (!f.owner || String(r.owner_id) === f.owner) && (!f.health || r.health === f.health) &&
    (!f.from || (r.completed_date ?? "") >= f.from) && (!f.to || (r.completed_date !== null && r.completed_date <= f.to)) &&
    (!f.flag || (f.flag === "attention" ? RUNNING.includes(r.status) && ["At risk", "Needs attention"].includes(r.health) : r.flags.some((x) => x.key === f.flag))) &&
    (!text || [r.name, r.code, r.owner, r.department, r.objective].some((x) => x?.toLowerCase().includes(text)))).sort((a, b) => rank(a) - rank(b) || (a.target_date ?? "9").localeCompare(b.target_date ?? "9"));
}
