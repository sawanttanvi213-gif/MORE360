"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { day, hours, money, number, percent } from "@/lib/format";
import { useApi, useMe, useSave } from "@/lib/hooks";
import type { Brief } from "@/lib/types";
import { BarRows } from "./charts";
import { DataTable } from "./table";
import { Button, Checkbox, Field, Input, Slider } from "./ui/controls";
import { Dialog } from "./ui/overlays";
import { Badge, Empty, Loading, Load, Notice, Section, Status } from "./ui/layout";

interface Totals { projects: number; value: number; forward_cost: number; budget: number | null; budget_remaining: number | null; hours_needed: number; hours_available: number; hours_remaining: number; unmet_hours: number; utilization: number | null }
type Line = Brief & { basis: string; forward_cost: number; weekly_hours: number; needs: Record<string, number>; team: string[]; target: string | null; reason?: string };
interface Skill { skill: string; needed: number; available: number; people: number; load: number | null }
interface Result { weeks: string[]; rules: { budget: number | null }; skipped: { project_id: number; name: string; reason: string }[]; current: { feasible: boolean; shortages: string[]; totals: Totals; projects: Brief[]; project_ids: number[]; skills: Skill[] }; assumptions: string[]; message?: string; shortages?: string[]; status: string; selected: Line[]; deferred: Line[]; totals: Totals; binding: { kind: string; name: string; detail: string; price: number | null }[]; skills: Skill[]; people: { employee_id: number; name: string; department: string; used: number; available: number; remaining: number; utilization: number | null }[] }
interface Rules { budget: number | null; use_budget: boolean; keep_active: boolean; min_score: number; capacity_percent: number; horizon_weeks: number; mandatory: number[]; excluded: number[] }
interface Saved { id: number; name: string; status: string; created_by: string; created_at: string; decided_by: string | null; decided_on: string | null; totals: Totals; selected: string[]; deferred: string[] }

const Delta = ({ now, then, format, better }: { now: number | null; then: number | null; format: (v: number) => string; better?: "up" | "down" }) => {
  if (now === null || then === null) return <span className="text-muted">Not available</span>;
  const d = now - then;
  return Math.abs(d) < 0.5 ? <span className="text-muted">No change</span> : <span className={better && (better === "up") === d > 0 ? "text-good" : better ? "text-critical" : ""}>{d > 0 ? "+" : "-"}{format(Math.abs(d))}</span>;
};

export function Optimizer({ candidates }: { candidates: { project_id: number; name: string; status: string }[] }) {
  const me = useMe().data!;
  const [r, setR] = useState<Rules | null>(null), [naming, setNaming] = useState(false), [name, setName] = useState("");
  const run = useMutation<Result, Error, Partial<Rules>>({ mutationFn: (v) => api.post("/prioritization/optimize", v) });
  const saved = useApi<Saved[]>("/prioritization/recommendations");
  const settings = useApi<{ analysis: Record<string, number> }>("/settings");
  useEffect(() => { if (!r && settings.data) { const a = settings.data.analysis, first = { budget: a.forward_budget, use_budget: true, keep_active: true, min_score: a.threshold_reassess, capacity_percent: a.planning_percent, horizon_weeks: a.horizon_weeks, mandatory: [], excluded: [] }; setR(first); run.mutate(first); } }, [settings.data]);
  const save = useSave(() => api.post("/prioritization/recommendations", { name, settings: r }), { success: "Saved for approval", done: () => { setNaming(false); setName(""); } });
  const decide = useSave((v: { id: number; approve: boolean }) => api.post(`/prioritization/recommendations/${v.id}/decide`, { approve: v.approve }), { success: "Decision recorded" });
  if (!r) return <Loading />;
  const d = run.data, set = (c: Partial<Rules>) => setR({ ...r, ...c });
  const cycle = (id: number, v: string) => set({ mandatory: v === "must" ? [...r.mandatory.filter((x) => x !== id), id] : r.mandatory.filter((x) => x !== id), excluded: v === "out" ? [...r.excluded.filter((x) => x !== id), id] : r.excluded.filter((x) => x !== id) });
  const now = new Set(d?.current.project_ids ?? []), picked = new Set(d?.selected?.map((x) => x.project_id));
  return (
    <div className="grid items-start gap-6 xl:grid-cols-[300px_minmax(0,1fr)]">
      <Section title="Constraints" className="xl:sticky xl:top-20">
        <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); run.mutate(r); }}>
          <div><Checkbox label="Limit the budget" checked={r.use_budget} onCheckedChange={(c) => set({ use_budget: c === true })} />{r.use_budget && <Field label="Available for further costs (USD)" className="mt-2"><Input type="number" min={0} step={1000} value={r.budget ?? ""} onChange={(e) => set({ budget: e.target.value === "" ? null : Number(e.target.value) })} /></Field>}</div>
          <Slider label="Share of hours open for planning" value={r.capacity_percent} min={50} max={100} step={5} format={(v) => `${v}%`} onChange={(v) => set({ capacity_percent: v })} />
          <Slider label="Lowest score for new projects" value={r.min_score} min={0} max={100} step={5} onChange={(v) => set({ min_score: v })} />
          <Slider label="Planning period" value={r.horizon_weeks} min={4} max={26} format={(v) => `${v} weeks`} onChange={(v) => set({ horizon_weeks: v })} />
          <Checkbox label="Keep all active projects" checked={r.keep_active} onCheckedChange={(c) => set({ keep_active: c === true })} />
          <details><summary className="cursor-pointer text-[13px] font-medium">Require or exclude projects{r.mandatory.length + r.excluded.length > 0 && ` (${r.mandatory.length + r.excluded.length})`}</summary><ul className="mt-2 max-h-64 space-y-1.5 overflow-y-auto pr-1">{candidates.map((c) => <li key={c.project_id} className="flex items-center gap-2 text-[13px]"><span className="min-w-0 flex-1 truncate" title={c.name}>{c.name}</span><select aria-label={`Rule for ${c.name}`} className="field h-7 w-24 text-xs" value={r.mandatory.includes(c.project_id) ? "must" : r.excluded.includes(c.project_id) ? "out" : ""} onChange={(e) => cycle(c.project_id, e.target.value)}><option value="">Optional</option><option value="must">Require</option><option value="out">Exclude</option></select></li>)}</ul></details>
          <Button type="submit" className="w-full" disabled={run.isPending}>{run.isPending ? "Calculating" : "Find the best portfolio"}</Button>
        </form>
      </Section>
      <div className="min-w-0 space-y-6">
        {run.error && <Notice tone="critical" title="The portfolio could not be calculated">{run.error.message}</Notice>}
        {!d && !run.error && <Loading label="Calculating the best portfolio" />}
        {d && d.status !== "optimal" && <Notice tone="critical" title={d.message ?? "No portfolio meets these constraints"}>{!!d.shortages?.length && <ul className="space-y-1">{d.shortages.map((s) => <li key={s}>{s}</li>)}</ul>}<p className="mt-1">Allow more hours, or stop keeping every active project, and calculate again.</p></Notice>}
        {d && d.status === "optimal" && <>
          <Section flush title="Recommended portfolio against current commitments" note={`${d.totals.projects} projects over ${d.weeks.length} weeks. The recommendation changes nothing until a person acts on it.`} actions={<Button size="sm" onClick={() => setNaming(true)}>Save for approval</Button>}>
            <DataTable caption="Portfolio comparison" rowKey={(x) => x.label} rows={[
              { label: "Projects", now: d.current.totals.projects, then: d.totals.projects, f: (v: number) => number(v), better: undefined }, { label: "Total priority value", now: d.current.totals.value, then: d.totals.value, f: (v: number) => number(v), better: "up" as const }, { label: "Further cost", now: d.current.totals.forward_cost, then: d.totals.forward_cost, f: (v: number) => money(v), better: undefined },
              { label: "Budget left", now: d.current.totals.budget_remaining, then: d.totals.budget_remaining, f: (v: number) => money(v), better: undefined }, { label: "Hours needed", now: d.current.totals.hours_needed, then: d.totals.hours_needed, f: (v: number) => number(v), better: undefined }, { label: "Hours left for planning", now: d.current.totals.hours_remaining, then: d.totals.hours_remaining, f: (v: number) => number(v), better: undefined },
            ]} columns={[{ key: "label", label: "Measure", sortable: false }, { key: "now", label: "Current", numeric: true, sortable: false, render: (x) => x.now === null ? "No limit" : x.f(x.now) }, { key: "then", label: "Recommended", numeric: true, sortable: false, render: (x) => x.then === null ? "No limit" : x.f(x.then) }, { key: "d", label: "Change", numeric: true, sortable: false, render: (x) => <Delta now={x.then} then={x.now} format={x.f} better={x.better} /> }]} />
          </Section>
          <Section flush title="Recommended" note={`${d.selected.filter((x) => !now.has(x.project_id)).length} not yet committed`}>
            <DataTable caption="Recommended projects" rows={d.selected} rowKey={(x) => x.project_id} pageSize={12} columns={[
              { key: "name", label: "Project", render: (x) => <><Link href={`/projects/${x.project_id}`} className="font-medium hover:underline">{x.name}</Link><span className="block text-xs text-muted">{x.department}</span></> }, { key: "status", label: "Status", render: (x) => <span className="flex gap-1"><Status value={x.status} />{!now.has(x.project_id) && <Badge tone="good">New</Badge>}</span> }, { key: "score", label: "Score", numeric: true, render: (x) => number(x.score) },
              { key: "forward_cost", label: "Further cost", numeric: true, render: (x) => money(x.forward_cost) }, { key: "weekly_hours", label: "Hours a week", numeric: true, render: (x) => number(x.weekly_hours) }, { key: "team", label: "Possible team", sortable: false, render: (x) => x.team.slice(0, 3).join(", ") + (x.team.length > 3 ? ` and ${x.team.length - 3} more` : "") },
            ]} />
          </Section>
          <Section flush title="Deferred" note="Deferring is a suggestion to wait. It does not stop a project."><DataTable caption="Deferred projects" rows={d.deferred} rowKey={(x) => x.project_id} empty="Every candidate fits" columns={[{ key: "name", label: "Project", render: (x) => <><Link href={`/projects/${x.project_id}`} className="font-medium hover:underline">{x.name}</Link><span className="block text-xs text-muted">{x.status}, score {number(x.score)}</span></> }, { key: "reason", label: "Why it does not fit", sortable: false }, { key: "forward_cost", label: "Cost", numeric: true, render: (x) => money(x.forward_cost) }]} /></Section>
          {d.current.project_ids.some((i) => !picked.has(i)) && <Notice title="Current commitments left out">{d.current.projects.filter((x) => !picked.has(x.project_id)).map((x) => x.name).join(", ")}. A person should review these before any change.</Notice>}
          <div className="grid gap-6 lg:grid-cols-2">
            <Section title="What limits the portfolio" note="Relaxing these would add the most value">{d.binding.length ? <ul className="space-y-3">{d.binding.slice(0, 6).map((b) => <li key={b.kind + b.name}><p className="font-medium">{b.name} <span className="text-[13px] font-normal text-muted">{b.kind}</span></p><p className="text-[13px] text-muted">{b.detail}</p></li>)}</ul> : <p className="text-muted">No constraint is limiting the result.</p>}</Section>
            <Section title="Skill load" note="Planned hours a week against hours of people with the skill. People with several skills count once for each."><BarRows label="Skill load" max={100} format={(v) => percent(v)} items={[...d.skills].sort((a, b) => (b.load ?? 0) - (a.load ?? 0)).slice(0, 8).map((s) => ({ name: s.skill, value: s.load ?? 0, note: `${number(s.needed)} of ${number(s.available)} h`, tone: (s.load ?? 0) > 95 ? "critical" as const : undefined }))} /></Section>
          </div>
          <Section flush title="Remaining capacity by person"><DataTable caption="Remaining capacity" rows={d.people} rowKey={(x) => x.employee_id} sort="" pageSize={10} columns={[{ key: "name", label: "Person" }, { key: "department", label: "Department" }, { key: "used", label: "Planned", numeric: true, render: (x) => hours(x.used) }, { key: "remaining", label: "Left", numeric: true, render: (x) => hours(x.remaining) }, { key: "utilization", label: "Used", numeric: true, render: (x) => percent(x.utilization) }]} /></Section>
          <Section title="Assumptions"><ul className="list-disc space-y-1 pl-5 text-[13px]">{d.assumptions.map((a) => <li key={a}>{a}</li>)}{d.skipped.map((s) => <li key={s.project_id}>{s.name} was not considered. {s.reason}</li>)}</ul></Section>
        </>}
        <Section flush title="Saved recommendations"><Load q={saved}>{(rows) => rows.length ? <ul className="divide-y border-t">{rows.map((s) => <li key={s.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-3"><div className="max-w-2xl"><p className="flex items-center gap-2 font-medium">{s.name}<Status value={s.status} /></p><p className="text-[13px] text-muted">{s.selected.length} recommended, {s.deferred.length} deferred{s.deferred.length > 0 && ` (${s.deferred.join(", ")})`}</p><p className="text-xs text-muted">Saved by {s.created_by}, {day(s.created_at)}{s.decided_by && `. ${s.status} by ${s.decided_by}, ${day(s.decided_on)}`}</p></div>{s.status === "Pending" && me.permissions.includes("decisions.approve") && <div className="flex gap-1.5"><Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ id: s.id, approve: true })}>Approve</Button><Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate({ id: s.id, approve: false })}>Reject</Button></div>}</li>)}</ul> : <Empty title="No saved recommendations">Save a result to put it in front of the Executive Director.</Empty>}</Load></Section>
      </div>
      <Dialog open={naming} onOpenChange={setNaming} title="Save for approval" description="The result is calculated again on the server and stored with its constraints."><form onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}><Field label="Name" required><Input required minLength={3} value={name} onChange={(e) => setName(e.target.value)} /></Field><div className="mt-5 flex justify-end"><Button type="submit" disabled={save.isPending}>Save</Button></div></form></Dialog>
    </div>
  );
}
