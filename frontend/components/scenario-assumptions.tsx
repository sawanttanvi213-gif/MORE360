"use client";
import { Trash2 } from "lucide-react";
import { addDays, day, hours, money, number } from "@/lib/format";
import { useApi, useLookup, useMe } from "@/lib/hooks";
import type { Assumption, Ranking } from "@/lib/types";
import { LookupSelect } from "./records";
import { Button, Checkbox, Field, Input, Select, Slider } from "./ui/controls";

export const KINDS: Record<string, string> = {
  add_project: "Add a project", add_employee: "Add an employee or contractor", postpone_project: "Postpone a project", pause_project: "Pause a project", reallocate_staff: "Reallocate staff", availability_change: "Change weekly availability",
  deadline_change: "Change a deadline", budget_change: "Change the available budget", cost_change: "Change expected cost", priority_change: "Change a priority score",
};

export function newAssumption(kind: string, today: string): Assumption {
  const params: Record<string, any> = {
    add_project: { name: "", department_id: null, start_date: addDays(today, 7), target_date: addDays(today, 49), estimated_hours: 200, cost: 5000, skills: {}, scores: {} }, add_employee: { name: "New part-time hire", title: "", employment_type: "Contractor", weekly_hours: 16, hourly_cost: 35, skills: [], start_date: addDays(today, 7), department_id: null },
    postpone_project: { project_id: null, weeks: 4 }, pause_project: { project_id: null }, reallocate_staff: { employee_id: null, from_project_id: null, to_project_id: null, weekly_hours: 6 }, availability_change: { employee_id: null, weekly_hours: 30 },
    deadline_change: { project_id: null, target_date: addDays(today, 60) }, budget_change: { amount: 10000 }, cost_change: { project_id: null, percent: 10 }, priority_change: { project_id: null, score: 70 },
  }[kind]!;
  return { kind, params };
}

/** True when every field the server needs has a value, so half-filled forms do not raise errors while typing. */
export function complete({ kind, params: p }: Assumption): boolean {
  const need: Record<string, string[]> = { add_project: p.project_id ? [] : ["name", "department_id", "start_date", "target_date", "estimated_hours", "cost"], add_employee: ["weekly_hours", "skills"], postpone_project: ["project_id", "weeks"], pause_project: ["project_id"], reallocate_staff: ["employee_id", "from_project_id", "to_project_id", "weekly_hours"], availability_change: ["employee_id", "weekly_hours"], deadline_change: ["project_id", "target_date"], budget_change: ["amount"], cost_change: ["project_id", "percent"], priority_change: ["project_id", "score"] };
  return need[kind].every((k) => p[k] !== null && p[k] !== undefined && p[k] !== "" && !(Array.isArray(p[k]) && p[k].length === 0)) && !(kind === "add_project" && p.existing && !p.project_id);
}

export function useDescribe() {
  const projects = useLookup("projects"), people = useLookup("employees");
  const name = (list: typeof projects, id: number) => list.data?.find((x) => x.id === id)?.label ?? "a project";
  return ({ kind, params: p }: Assumption): string => {
    const project = p.project_id ? name(projects, p.project_id) : p.name;
    switch (kind) {
      case "add_project": return p.project_id ? `Start ${project}` : `Add ${p.name || "a new project"}: ${day(p.start_date)} to ${day(p.target_date)}, ${number(p.estimated_hours)} hours, ${money(p.cost)}`;
      case "add_employee": return `Add ${p.name || "a person"}: ${p.weekly_hours} hours a week at ${money(p.hourly_cost)} an hour from ${day(p.start_date)}`;
      case "postpone_project": return `Postpone ${project} by ${p.weeks} weeks`;
      case "pause_project": return `Pause ${project}`;
      case "reallocate_staff": return `Move ${p.weekly_hours} hours a week of ${name(people, p.employee_id)} from ${name(projects, p.from_project_id)} to ${name(projects, p.to_project_id)}`;
      case "availability_change": return `Set ${name(people, p.employee_id)} to ${p.weekly_hours} hours a week`;
      case "deadline_change": return `Move the target date of ${project} to ${day(p.target_date)}`;
      case "budget_change": return `${p.amount < 0 ? "Reduce" : "Increase"} the available budget by ${money(Math.abs(p.amount))}`;
      case "cost_change": return `Change the further cost of ${project} by ${p.percent}%`;
      default: return `Set the priority score of ${project} to ${p.score}`;
    }
  };
}

function SkillShares({ value, onChange }: { value: Record<string, number>; onChange: (v: Record<string, number>) => void }) {
  const skills = useLookup("skills"), rows = Object.entries(value), total = Math.round(rows.reduce((s, [, v]) => s + v, 0) * 100);
  return (
    <fieldset><legend className="mb-1 text-[13px] font-medium">Skills needed</legend>
      <div className="space-y-2">{rows.map(([skill, v]) => <div key={skill} className="flex items-center gap-2 text-[13px]"><span className="flex-1">{skill}</span><Input type="number" aria-label={`Share of ${skill}, percent`} className="h-8 w-20" min={0} max={100} value={Math.round(v * 100)} onChange={(e) => onChange({ ...value, [skill]: Number(e.target.value) / 100 })} />%<Button size="iconSm" variant="ghost" aria-label={`Remove ${skill}`} onClick={() => onChange(Object.fromEntries(rows.filter(([k]) => k !== skill)))}><Trash2 /></Button></div>)}
        <Select aria-label="Add a skill" className="h-8 text-[13px]" value="" onChange={(e) => e.target.value && onChange({ ...value, [e.target.value]: Math.max(0, 100 - total) / 100 })}><option value="">Add a skill</option>{skills.data?.filter((s) => !(s.label in value)).map((s) => <option key={s.id}>{s.label}</option>)}</Select>
      </div>
      {rows.length > 0 && total !== 100 && <p className="mt-1 text-xs text-critical">Shares add up to {total}%. They should total 100%.</p>}
    </fieldset>
  );
}

function ProjectPick({ label, value, onChange, statuses }: { label: string; value: number | null; onChange: (v: number | null) => void; statuses?: string[] }) {
  const q = useApi<{ id: number; name: string; status: string }[]>("/projects");
  const list = (q.data ?? []).filter((p) => (statuses ?? ["Active", "Approved"]).includes(p.status)).sort((a, b) => a.name.localeCompare(b.name));
  return <Field label={label}><Select value={value ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}><option value="">Choose</option>{list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>;
}

export function AssumptionForm({ item, onChange, readOnly }: { item: Assumption; onChange: (p: Record<string, any>) => void; readOnly?: boolean }) {
  const p = item.params, me = useMe().data, departments = useLookup("departments"), skills = useLookup("skills"), ranking = useApi<Ranking>(item.kind === "add_project" ? "/prioritization" : null);
  const set = (c: Record<string, any>) => onChange({ ...p, ...c });
  const num = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => set({ [k]: e.target.value === "" ? null : Number(e.target.value) });
  const dept = <Field label="Department"><Select value={p.department_id ?? ""} onChange={(e) => { const id = Number(e.target.value) || null; set({ department_id: id, department: departments.data?.find((d) => d.id === id)?.label ?? "" }); }}><option value="">Choose</option>{departments.data?.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select></Field>;
  const body = (() => {
    switch (item.kind) {
      case "add_project": return <>
        <Select aria-label="Type of project" value={p.existing || p.project_id ? "existing" : "new"} onChange={(e) => onChange(e.target.value === "existing" ? { existing: true, project_id: null } : newAssumption("add_project", me?.today ?? "2026-01-01").params)}><option value="new">A new idea</option><option value="existing">A project already proposed</option></Select>
        {p.existing || p.project_id ? <ProjectPick label="Proposed project" statuses={["Proposed", "Under Evaluation", "On Hold"]} value={p.project_id} onChange={(v) => set({ project_id: v })} /> : <>
          <Field label="Name"><Input value={p.name} onChange={(e) => set({ name: e.target.value })} /></Field>{dept}
          <div className="grid grid-cols-2 gap-3"><Field label="Start"><Input type="date" min={me?.today} value={p.start_date ?? ""} onChange={(e) => set({ start_date: e.target.value })} /></Field><Field label="End"><Input type="date" min={p.start_date} value={p.target_date ?? ""} onChange={(e) => set({ target_date: e.target.value })} /></Field></div>
          <Slider label="Total effort" min={20} max={1200} step={10} value={p.estimated_hours ?? 0} format={(v) => hours(v)} onChange={(v) => set({ estimated_hours: v })} />
          <Slider label="Cost" min={0} max={100000} step={500} value={p.cost ?? 0} format={(v) => money(v)} onChange={(v) => set({ cost: v })} />
          <SkillShares value={p.skills ?? {}} onChange={(v) => set({ skills: v })} />
          <details><summary className="cursor-pointer text-[13px] font-medium">Priority scores</summary><div className="mt-2 space-y-2">{ranking.data?.criteria.map((c) => <div key={c.key} className="flex items-center justify-between gap-3 text-[13px]"><span title={p.scores?.[c.key] ? c.rubric[p.scores[c.key]] : undefined}>{c.name}</span><select aria-label={c.name} className="field h-7 w-20 text-xs" value={p.scores?.[c.key] ?? ""} onChange={(e) => set({ scores: { ...p.scores, [c.key]: e.target.value ? Number(e.target.value) : null } })}><option value="">Not set</option>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></div>)}<p className="text-xs text-muted">Without every score, the project adds no priority value to the comparison.</p></div></details>
        </>}</>;
      case "add_employee": return <>
        <div className="grid grid-cols-2 gap-3"><Field label="Name or role"><Input value={p.name ?? ""} onChange={(e) => set({ name: e.target.value })} /></Field><Field label="Type"><Select value={p.employment_type} onChange={(e) => set({ employment_type: e.target.value })}>{["Contractor", "Employee", "Intern"].map((x) => <option key={x}>{x}</option>)}</Select></Field></div>
        <Slider label="Hours a week" min={2} max={40} value={p.weekly_hours} format={(v) => hours(v)} onChange={(v) => set({ weekly_hours: v })} />
        <Slider label="Cost an hour" min={0} max={150} value={p.hourly_cost ?? 0} format={(v) => money(v)} onChange={(v) => set({ hourly_cost: v })} />
        <Field label="Start"><Input type="date" value={p.start_date ?? ""} onChange={(e) => set({ start_date: e.target.value })} /></Field>{dept}
        <fieldset><legend className="mb-1 text-[13px] font-medium">Skills</legend><div className="grid max-h-40 gap-1 overflow-y-auto rounded-[5px] border p-2.5 sm:grid-cols-2">{skills.data?.map((s) => <Checkbox key={s.id} label={s.label} className="text-[13px]" checked={(p.skills ?? []).includes(s.label)} onCheckedChange={(c) => set({ skills: c ? [...(p.skills ?? []), s.label] : p.skills.filter((x: string) => x !== s.label) })} />)}</div></fieldset></>;
      case "postpone_project": return <><ProjectPick label="Project" value={p.project_id} onChange={(v) => set({ project_id: v })} /><Slider label="Delay" min={1} max={26} value={p.weeks} format={(v) => `${v} weeks`} onChange={(v) => set({ weeks: v })} /></>;
      case "pause_project": return <ProjectPick label="Project" value={p.project_id} onChange={(v) => set({ project_id: v })} />;
      case "deadline_change": return <><ProjectPick label="Project" value={p.project_id} onChange={(v) => set({ project_id: v })} /><Field label="New target date"><Input type="date" value={p.target_date ?? ""} onChange={(e) => set({ target_date: e.target.value })} /></Field></>;
      case "reallocate_staff": return <><Field label="Person"><LookupSelect table="employees" value={p.employee_id} onChange={(v) => set({ employee_id: v })} /></Field><ProjectPick label="From" value={p.from_project_id} onChange={(v) => set({ from_project_id: v })} /><ProjectPick label="To" value={p.to_project_id} onChange={(v) => set({ to_project_id: v })} /><Slider label="Hours a week to move" min={1} max={40} value={p.weekly_hours} format={(v) => hours(v)} onChange={(v) => set({ weekly_hours: v })} /></>;
      case "availability_change": return <><Field label="Person"><LookupSelect table="employees" value={p.employee_id} onChange={(v) => set({ employee_id: v })} /></Field><Slider label="Hours a week" min={0} max={45} value={p.weekly_hours} format={(v) => hours(v)} onChange={(v) => set({ weekly_hours: v })} /></>;
      case "budget_change": return <Field label="Change (USD)" hint="Use a minus sign for a reduction"><Input type="number" step={500} value={p.amount ?? ""} onChange={num("amount")} /></Field>;
      case "cost_change": return <><ProjectPick label="Project" value={p.project_id} onChange={(v) => set({ project_id: v })} /><Slider label="Change in further cost" min={-50} max={100} step={5} value={p.percent} format={(v) => `${v}%`} onChange={(v) => set({ percent: v })} /></>;
      default: return <><ProjectPick label="Project" value={p.project_id} onChange={(v) => set({ project_id: v })} /><Slider label="Priority score" min={0} max={100} value={p.score} onChange={(v) => set({ score: v })} /></>;
    }
  })();
  return <fieldset disabled={readOnly} className="min-w-0 space-y-3">{body}</fieldset>;
}
