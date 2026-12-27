"use client";
import { useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { api } from "@/lib/api";
import { day, dayShort, hours, money, moneyShort, month, number, percent } from "@/lib/format";
import { useApi, useMe, useSave } from "@/lib/hooks";
import type { Evaluations, ProjectDetail, Ranking, Row, Task } from "@/lib/types";
import { ColumnChart } from "./charts";
import { DecisionActions } from "./decisions";
import { EvaluateDialog, OverrideDialog } from "./evaluation";
import { RecordDialog, RecordManager } from "./records";
import { DataTable } from "./table";
import { TaskSheet, TaskTable } from "./tasks";
import { Button } from "./ui/controls";
import { Badge, Empty, Facts, Figures, Load, Notice, Progress, Recommendation, Section, SeverityIcon, Status } from "./ui/layout";

export function OverviewTab({ p }: { p: ProjectDetail }) {
  const e = p.completion_estimate;
  const link = (x: { id: number; name: string; status: string }) => <li key={x.id}><Link className="hover:underline" href={`/projects/${x.id}`}>{x.name}</Link> <span className="text-muted">({x.status.toLowerCase()})</span></li>;
  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="space-y-6">
        {p.flags.length > 0 && <Section title="Needs attention"><ul className="space-y-2">{p.flags.map((f) => <li key={f.key} className="flex gap-2"><SeverityIcon severity={f.severity} className="mt-0.5" />{f.text}</li>)}</ul></Section>}
        <Section title="Purpose"><Facts columns={1} main={["Business objective", "Expected impact"]} items={[["Business objective", p.business_objective], ["Strategic objective", p.objective], ["Expected impact", p.expected_impact], ["How success is measured", p.success_metrics], ["Description", p.description]]} /></Section>
      </div>
      <div className="space-y-6">
        <Section title="Delivery"><Facts main={["Owner", "Target", "Progress", "Next action", "Blockers"]} items={[
          ["Owner", p.owner ?? <span className="text-critical">No owner</span>], ["Sponsor", p.sponsor], ["Start", day(p.start_date)], ["Target", day(p.target_date)],
          ["Progress", <Progress key="p" value={p.progress} planned={p.status === "Active" ? p.planned_progress : null} />], ["Remaining work", hours(p.remaining_hours)],
          ["Next action", p.next_action ? <>{p.next_action}{p.next_action_date && <span className="text-muted">, by {day(p.next_action_date)}</span>}</> : null], ["Last update", day(p.last_update)], ["Blockers", p.blockers || "None"],
          ["Estimated finish", e?.available ? <>{day(e.date)}{e.days_from_target !== undefined && e.days_from_target > 0 && <span className="block text-[13px] text-critical">{e.days_from_target} days after target</span>}</> : "Not available"],
        ]} />{e && <p className="mt-4 text-xs text-muted">{e.note ?? e.reason}</p>}</Section>
        <Section title="Dependencies">{!p.depends_on?.length && !p.required_by.length ? <p className="text-muted">No links to other projects.</p> : <div className="space-y-3">{!!p.depends_on?.length && <div><p className="text-[13px] text-muted">Depends on</p><ul>{p.depends_on.map(link)}</ul></div>}{p.required_by.length > 0 && <div><p className="text-[13px] text-muted">Needed by</p><ul>{p.required_by.map(link)}</ul></div>}</div>}</Section>
      </div>
    </div>
  );
}

export function TasksTab({ p, open, setOpen }: { p: ProjectDetail; open: number | null; setOpen: (id: number | null) => void }) {
  const q = useApi<{ items: Task[] }>("/tasks", { project_id: p.id, limit: 1000 });
  const [draft, setDraft] = useState<any>(null);
  return (
    <div className="space-y-6">
      <Section flush title="Tasks" note={`${p.tasks_done} of ${p.tasks} complete`} actions={p.can_edit_tasks && <Button size="sm" variant="outline" onClick={() => setDraft({ project_id: p.id })}><Plus />Add task</Button>}><Load q={q}>{(d) => <TaskTable hideProject rows={d.items} onOpen={setOpen} empty="No tasks yet" />}</Load></Section>
      <RecordManager resource="milestones" title="Milestones" fixed={{ project_id: p.id }} columns={["name", "due_date", "completed_date", "is_critical", "weight"]} canEdit={p.can_edit_tasks} />
      <RecordManager resource="project_dependencies" title="Project dependencies" note="Projects that must finish before this one" fixed={{ project_id: p.id }} canEdit={!!p.can_edit} />
      <TaskSheet openId={open} draft={draft} onDraft={setDraft} onOpen={setOpen} onClose={() => setOpen(null)} />
    </div>
  );
}

interface Money { measures: Record<string, any>; categories: { category: string; budget: number; actual: number; committed: number }[]; monthly: { month: string; amount: number }[]; financial_id: number | null; can_edit: boolean }
export function BudgetTab({ p }: { p: ProjectDetail }) {
  const q = useApi<Money>(p.finance_visible ? `/projects/${p.id}/money` : null);
  const forecast = useApi<{ items: Row[] }>(q.data?.can_edit ? "/records/project_financials" : null, { project_id: p.id });
  const [editing, setEditing] = useState(false);
  if (!p.finance_visible) return <Section><Empty title="Financial information is restricted">Your role cannot see budgets and expenses for this project.</Empty></Section>;
  return (
    <Load q={q}>{(d) => { const m = d.measures; return (
      <div className="space-y-6">
        {m.forecast_overrun > 0 && <Notice tone="critical" title={`Forecast to finish ${money(m.forecast_overrun)} over the approved budget`}>Spent {money(m.actual_cost)} of {money(m.approved_budget)}, with {money(m.remaining_cost)} still expected.</Notice>}
        <Figures items={[
          { label: "Approved budget", value: money(m.approved_budget), note: m.requested_budget !== m.approved_budget ? `Requested ${money(m.requested_budget)}` : undefined }, { label: "Spent", value: money(m.actual_cost), note: `${percent(m.budget_utilization)} of budget` },
          { label: "Remaining", value: money(m.remaining_budget), note: `${money(m.committed_cost)} committed`, tone: m.remaining_budget < 0 ? "critical" : undefined }, { label: "Forecast at completion", value: money(m.estimate_at_completion), note: m.variance === null ? undefined : m.variance < 0 ? `${money(-m.variance)} over budget` : `${money(m.variance)} under budget`, tone: m.variance < 0 ? "critical" : undefined },
        ]} />
        <div className="grid gap-6 xl:grid-cols-2">
          <Section flush title="By category"><DataTable caption="Budget by category" rows={d.categories} rowKey={(r) => r.category} empty="No budget lines or expenses yet" columns={[{ key: "category", label: "Category" }, { key: "budget", label: "Budget", numeric: true, render: (r) => money(r.budget) }, { key: "actual", label: "Spent", numeric: true, render: (r) => <span className={r.actual > r.budget && r.budget > 0 ? "text-critical" : ""}>{money(r.actual)}</span> }, { key: "committed", label: "Committed", numeric: true, render: (r) => money(r.committed) }]} /></Section>
          <Section title="Spending by month">{d.monthly.length ? <ColumnChart label="Spending by month" data={d.monthly} x="month" tick={month} series={[{ key: "amount", label: "Spent" }]} format={moneyShort} height={230} /> : <Empty title="No recorded spending" />}</Section>
        </div>
        <Section title="Forecast and return" actions={d.can_edit && <Button size="sm" variant="outline" onClick={() => setEditing(true)}>Update forecast</Button>}>
          <Facts columns={4} items={[["Expected further cost", money(m.remaining_cost)], ["Revenue recorded", m.revenue === null ? "None recorded" : money(m.revenue)], ["Return on investment", m.roi_percent === null ? "Not available" : percent(m.roi_percent, 1)], ["Staff time at cost", m.labor_cost === null ? "Not shown" : money(m.labor_cost)]]} />
          <p className="mt-3 text-[13px] text-muted">{m.roi_note} Staff time is shown for information and is not part of spending.</p>
        </Section>
        <RecordManager resource="budgets" title="Budget lines" fixed={{ project_id: p.id }} columns={["category", "amount", "approved_on", "funding_source_id"]} canEdit={d.can_edit} />
        <RecordManager resource="expenses" title="Expenses" search fixed={{ project_id: p.id }} columns={["expense_date", "description", "category", "amount", "status", "reference"]} canEdit={d.can_edit} />
        <RecordManager resource="revenues" title="Revenue" fixed={{ project_id: p.id }} columns={["received_on", "description", "amount"]} canEdit={d.can_edit} />
        <RecordDialog resource="project_financials" title="Update forecast" record={forecast.data?.items[0] ?? null} fixed={{ project_id: p.id }} open={editing} onClose={() => setEditing(false)} />
      </div>); }}</Load>
  );
}

interface Team { members: { id: number; employee_id: number; name: string; title: string; role: string; weekly_hours: number; start_date: string; end_date: string; logged_hours: number; utilization: number | null }[]; suggestions: { employee_id: number; name: string; title: string; department: string; matched_skills: Record<string, number>; coverage: number; free_hours_per_week: number; utilization: number | null }[]; skills: Record<string, number>; weekly_need: number | null; assigned_hours: number }
export function TeamTab({ p }: { p: ProjectDetail }) {
  const q = useApi<Team>(`/projects/${p.id}/team`);
  const [adding, setAdding] = useState<any>(null);
  return (
    <Load q={q}>{(d) => (
      <div className="space-y-6">
        {d.weekly_need !== null && d.weekly_need > d.assigned_hours * 1.1 && <Notice title={`About ${Math.round(d.weekly_need - d.assigned_hours)} more hours a week are needed to finish on time`}>The remaining work needs {number(d.weekly_need)} hours a week. {number(d.assigned_hours)} are assigned.</Notice>}
        <Section flush title="Team" note={`${number(d.assigned_hours)} hours a week assigned${d.weekly_need !== null ? `, about ${number(d.weekly_need)} needed` : ""}`}>
          <DataTable caption="Project team" rows={d.members} rowKey={(r) => r.id} empty="Nobody is assigned yet" columns={[
            { key: "name", label: "Person", render: (r) => <><Link className="font-medium hover:underline" href={`/resources?employee=${r.employee_id}`}>{r.name}</Link><span className="block text-xs text-muted">{r.title}</span></> }, { key: "role", label: "Role" }, { key: "weekly_hours", label: "Hours a week", numeric: true },
            { key: "end_date", label: "Period", render: (r) => <span className="num">{dayShort(r.start_date)} to {day(r.end_date)}</span> }, { key: "logged_hours", label: "Recorded", numeric: true, render: (r) => hours(r.logged_hours) },
            { key: "utilization", label: "Total workload, next 6 weeks", numeric: true, render: (r) => <span className={(r.utilization ?? 0) > 100 ? "font-medium text-critical" : ""}>{percent(r.utilization)}</span> },
          ]} />
        </Section>
        {p.status !== "Completed" && <Section flush title="Suggested people" note="Matched on the skills this project needs and free time in the next 6 weeks. Nobody is assigned automatically.">
          <DataTable caption="Suggested people" rows={d.suggestions} rowKey={(r) => r.employee_id} empty={Object.keys(d.skills).length ? "Nobody else has the needed skills and free time" : "Add skill needs below to get suggestions"} columns={[
            { key: "name", label: "Person", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.title}, {r.department}</span></> }, { key: "matched_skills", label: "Matching skills", sortable: false, render: (r) => Object.entries(r.matched_skills).map(([k, v]) => `${k} (${v} of 5)`).join(", ") },
            { key: "free_hours_per_week", label: "Free a week", numeric: true, render: (r) => hours(r.free_hours_per_week) }, { key: "_", label: "", sortable: false, className: "text-right", render: (r) => p.can_edit && <Button size="sm" variant="outline" onClick={() => setAdding({ employee_id: r.employee_id, weekly_hours: Math.min(8, Math.floor(r.free_hours_per_week)), start_date: p.start_date, end_date: p.target_date, role: "Contributor" })}>Assign</Button> },
          ]} />
        </Section>}
        <div className="grid gap-6 xl:grid-cols-2">
          <RecordManager resource="project_assignments" title="Assignments" fixed={{ project_id: p.id }} columns={["employee_id", "role", "weekly_hours", "start_date", "end_date"]} canEdit={!!p.can_edit} />
          <RecordManager resource="project_skill_needs" title="Skills needed" note="Share of the project's effort, from 0 to 1" fixed={{ project_id: p.id }} canEdit={!!p.can_edit} />
        </div>
        <AssignDialog preset={adding} projectId={p.id} onClose={() => setAdding(null)} />
      </div>
    )}</Load>
  );
}
const AssignDialog = ({ preset, projectId, onClose }: { preset: any; projectId: number; onClose: () => void }) => <RecordDialog resource="project_assignments" title="Assign to project" fixed={{ project_id: projectId }} preset={preset} open={!!preset} onClose={onClose} />;

export function IndicatorsTab({ p }: { p: ProjectDetail }) {
  return (
    <div className="space-y-6">
      <Section title="How success is measured"><p>{p.success_metrics || <span className="text-muted">No success metrics recorded. Edit the project to add them.</span>}</p></Section>
      <RecordManager resource="impact_records" title="Results chain" note="Inputs, activities, outputs, outcomes and long-term impact. Outcomes are observations and do not prove that the project caused them." fixed={{ project_id: p.id }} columns={["level", "name", "target", "actual", "unit", "evidence_type"]} canEdit={!!p.can_edit_tasks} />
      <RecordManager resource="kpis" title="KPIs linked to this project" fixed={{ project_id: p.id }} columns={["name", "unit", "baseline", "target", "direction", "frequency"]} canEdit={!!p.can_edit_tasks} />
    </div>
  );
}

export const DocumentsTab = ({ p }: { p: ProjectDetail }) => <RecordManager resource="documents" title="Documents" note="Links to files in your document system. MORE360 stores the link, not the file." fixed={{ project_id: p.id }} columns={["title", "category", "access", "url"]} canEdit={p.can_edit_tasks} extra={[{ key: "added_on", label: "Added", render: (r) => <span className="num">{day(r.added_on)}</span> }]} />;

export function MeetingsTab({ p }: { p: ProjectDetail }) {
  const q = useApi<{ items: Row[] }>("/records/meeting_notes", { project_id: p.id }), tasks = useApi<{ items: Task[] }>("/tasks", { project_id: p.id, limit: 1000 });
  const [editing, setEditing] = useState<Row | null>(null), [adding, setAdding] = useState(false), [draft, setDraft] = useState<any>(null), [open, setOpen] = useState<number | null>(null);
  return (
    <Section flush title="Meeting notes" note="Turn agreed actions into tasks so they are followed up." actions={p.can_edit_tasks && <Button size="sm" variant="outline" onClick={() => setAdding(true)}><Plus />Add meeting note</Button>}>
      <Load q={q}>{(d) => d.items.length ? <ul className="divide-y border-t">{d.items.map((n) => { const actions = tasks.data?.items.filter((t) => t.meeting_id === n.id) ?? []; return (
        <li key={n.id} className="px-5 py-4">
          <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-medium">{n.title}</h3><p className="text-[13px] text-muted">{day(n.held_on)}{n.attendees && `, ${n.attendees}`}</p></div>{p.can_edit_tasks && <div className="flex gap-1"><Button size="sm" variant="ghost" onClick={() => setEditing(n)}>Edit</Button><Button size="sm" variant="outline" onClick={() => setDraft({ project_id: p.id, meeting_id: n.id })}>Add action item</Button></div>}</div>
          <p className="mt-2 max-w-3xl whitespace-pre-wrap">{n.notes}</p>
          {actions.length > 0 && <ul className="mt-3 divide-y border-y text-[13px]">{actions.map((t) => <li key={t.id} className="flex items-center justify-between gap-4 py-1.5"><button type="button" className="text-left hover:underline" onClick={() => setOpen(t.id)}>{t.title}</button><span className="flex shrink-0 items-center gap-3 text-muted">{t.assignee ?? "Not assigned"}<span className={t.overdue ? "num text-critical" : "num"}>{dayShort(t.due_date)}</span><Status value={t.status} /></span></li>)}</ul>}
        </li>); })}</ul> : <Empty title="No meeting notes yet" />}</Load>
      <RecordDialog resource="meeting_notes" record={editing} fixed={{ project_id: p.id }} open={adding || !!editing} onClose={() => { setAdding(false); setEditing(null); }} />
      <TaskSheet openId={open} draft={draft} onDraft={setDraft} onOpen={setOpen} onClose={() => setOpen(null)} />
    </Section>
  );
}

export function ActivityTab({ p }: { p: ProjectDetail }) {
  const q = useApi<{ id: number; user: string; summary: string; date: string }[]>(`/projects/${p.id}/activity`);
  return <Section flush title="Activity history" note="Written automatically with every change and cannot be edited."><Load q={q}>{(d) => <DataTable caption="Activity" rows={d} rowKey={(r) => r.id} empty="No recorded activity" pageSize={30} columns={[{ key: "date", label: "Date", render: (r) => <span className="num whitespace-nowrap">{day(r.date)}</span> }, { key: "summary", label: "Change" }, { key: "user", label: "By" }]} />}</Load></Section>;
}

export function DecisionsTab({ p }: { p: ProjectDetail }) {
  const me = useMe().data!;
  const q = useApi<Evaluations>(`/projects/${p.id}/evaluations`), decisions = useApi<{ items: Row[] }>("/records/decisions", { project_id: p.id }), ranking = useApi<Ranking>("/prioritization");
  const [evaluating, setEvaluating] = useState(false), [overriding, setOverriding] = useState(false), [asking, setAsking] = useState(false);
  const clear = useSave(() => api.delete(`/prioritization/projects/${p.id}/override`), { success: "Override removed" });
  const rated = ["Proposed", "Under Evaluation", "Approved", "Active", "On Hold"].includes(p.status);
  const names = Object.fromEntries(ranking.data?.criteria.map((c) => [c.key, c.name]) ?? []), row = ranking.data?.projects.find((x) => x.project_id === p.id);
  return (
    <div className="space-y-6">
      <Section title="Priority" actions={<>{rated && p.can_edit && me.permissions.includes("evaluation.write") && <Button size="sm" onClick={() => setEvaluating(true)}>{p.score === null ? "Evaluate" : "Evaluate again"}</Button>}{rated && p.score !== null && me.permissions.includes("override.write") && (p.override ? <Button size="sm" variant="outline" disabled={clear.isPending} onClick={() => clear.mutate(undefined)}>Remove override</Button> : <Button size="sm" variant="outline" onClick={() => setOverriding(true)}>Override</Button>)}</>}>
        {p.score === null ? <p className="text-muted">Not evaluated yet. A project needs a score for every criterion before it can be approved.</p> : (
          <div className="grid gap-8 md:grid-cols-[220px_1fr]">
            <div><p className="num text-4xl font-semibold tracking-tight">{number(p.score)}<span className="text-base font-normal text-muted"> of 100</span></p><div className="mt-2"><Recommendation value={p.recommendation} /></div>{p.override && <p className="mt-2 text-[13px] text-muted">Set by leadership. The score alone suggests {row?.calculated}.</p>}{row && <p className="mt-2 text-[13px] text-muted">Rank {row.rank} of {ranking.data!.projects.length}</p>}<p className="mt-3 text-xs text-muted">A low score is a reason to review, never an automatic reason to stop.</p></div>
            {row && <ul className="space-y-2.5">{row.breakdown.map((b) => <li key={b.key} className="text-[13px]"><span className="flex justify-between"><span>{names[b.key]}</span><span className="num text-muted">{b.score} of 5, {number(b.points, 1)} of {number(b.max_points)} points</span></span><span aria-hidden className="mt-1 block h-2 rounded-[3px] bg-[#e6ebf2]"><span className="block h-full rounded-[3px] bg-series-1" style={{ width: `${((b.points ?? 0) / b.max_points) * 100}%` }} /></span></li>)}</ul>}
          </div>)}
      </Section>
      <Section flush title="Decisions" actions={p.can_edit && <Button size="sm" variant="outline" onClick={() => setAsking(true)}><Plus />Request a decision</Button>}>
        <Load q={decisions}>{(d) => d.items.length ? <ul className="divide-y border-t">{d.items.map((x) => <li key={x.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-3"><div className="max-w-2xl min-w-0 flex-1"><p className="flex flex-wrap items-center gap-2 font-medium">{x.title}<Status value={x.status} /></p>{x.context && <p className="mt-0.5 text-[13px] text-muted">{x.context}</p>}{x.recommendation && <p className="mt-1 text-[13px]">Recommended: {x.recommendation}</p>}{x.outcome && <p className="mt-1 text-[13px]">Outcome: {x.outcome}</p>}<p className="mt-1 text-xs text-muted">Raised {day(x.raised_on)}{x.decided_by && `, decided by ${x.decided_by} on ${day(x.decided_on)}`}</p></div>{["Pending", "Deferred"].includes(x.status) && <DecisionActions decision={x as any} />}</li>)}</ul> : <Empty title="No decisions recorded" />}</Load>
      </Section>
      <Section flush title="Evaluation history"><Load q={q}>{(d) => <><DataTable caption="Evaluation history" rows={[...d.history].reverse()} rowKey={(r) => r.id} empty="No evaluations yet" columns={[{ key: "date", label: "Date", render: (r) => <span className="num">{day(r.date)}</span> }, { key: "score", label: "Score", numeric: true, render: (r) => r.score === null ? "Incomplete" : number(r.score) }, { key: "evaluator", label: "By" }, { key: "note", label: "Note" }, { key: "is_current", label: "", render: (r) => r.is_current && <Badge tone="brand">Current</Badge> }]} />
        {d.overrides.length > 0 && <ul className="divide-y border-t">{d.overrides.map((o) => <li key={o.id} className="px-5 py-3 text-[13px]"><span className="font-medium">Override to {o.recommendation}</span>{!o.is_active && <span className="text-muted"> (removed)</span>}: {o.justification}<span className="block text-xs text-muted">{o.by}, {day(o.date)}</span></li>)}</ul>}</>}</Load></Section>
      <EvaluateDialog projectId={p.id} name={p.name} open={evaluating} onClose={() => setEvaluating(false)} />
      <OverrideDialog projectId={p.id} name={p.name} open={overriding} onClose={() => setOverriding(false)} />
      <RecordDialog resource="decisions" title="Request a decision" fixed={{ project_id: p.id, raised_on: me.today }} open={asking} onClose={() => setAsking(false)} />
    </div>
  );
}
