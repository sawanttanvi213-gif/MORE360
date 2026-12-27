"use client";
import { useLookup } from "@/lib/hooks";
import { Button, Input } from "./ui/controls";
import { LookupSelect } from "./records";
import { Filters } from "./ui/simple";

export const STATUSES = ["Proposed", "Under Evaluation", "Approved", "Active", "On Hold", "Completed", "Cancelled", "Archived"];

export function GlobalFilters({ get, set }: { get: (k: string) => string; set: (c: Record<string, any>) => void }) {
  const projects = useLookup("projects");
  const id = (k: string) => (get(k) ? Number(get(k)) : null);
  const on = ["date_from", "date_to", "department_id", "project_id", "owner_id", "status"].some((k) => get(k));
  return (
    <Filters active={on}><div className="no-print mb-6 flex flex-wrap items-end gap-2" role="search" aria-label="Filters">
      <label className="flex flex-col text-xs text-muted">From<Input type="date" className="mt-1 h-8 w-36 text-[13px] text-ink" value={get("date_from")} onChange={(e) => set({ date_from: e.target.value })} /></label>
      <label className="flex flex-col text-xs text-muted">To<Input type="date" className="mt-1 h-8 w-36 text-[13px] text-ink" value={get("date_to")} onChange={(e) => set({ date_to: e.target.value })} /></label>
      <div className="w-44 [&_select]:h-8 [&_select]:text-[13px]"><LookupSelect aria-label="Department" table="departments" placeholder="All departments" value={id("department_id")} onChange={(v) => set({ department_id: v })} /></div>
      <select aria-label="Project" className="field h-8 w-44 pr-8 text-[13px]" value={get("project_id")} onChange={(e) => set({ project_id: e.target.value })}><option value="">All projects</option>{projects.data?.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}</select>
      <div className="w-40 [&_select]:h-8 [&_select]:text-[13px]"><LookupSelect aria-label="Owner" table="employees" placeholder="All owners" value={id("owner_id")} onChange={(v) => set({ owner_id: v })} /></div>
      <select aria-label="Status" className="field h-8 w-36 pr-8 text-[13px]" value={get("status")} onChange={(e) => set({ status: e.target.value })}><option value="">Any status</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
      {on && <Button size="sm" variant="ghost" onClick={() => set({ date_from: null, date_to: null, department_id: null, project_id: null, owner_id: null, status: null })}>Clear filters</Button>}
    </div></Filters>
  );
}
