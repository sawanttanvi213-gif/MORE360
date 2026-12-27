"use client";
import Link from "next/link";
import { ChartSection, TrendChart, BarRows } from "@/components/charts";
import { KpiTable } from "@/components/kpis";
import { RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Badge, Empty, Facts, Load, Notice, PageHeader, Progress, Section, SeverityIcon } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { Tabs } from "@/components/ui/overlays";
import { day, money, number, percent, plural } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useTitle, useUrlState } from "@/lib/hooks";
import type { Kpi } from "@/lib/types";

type R = Record<string, any>;
const LEVELS = ["Input", "Activity", "Output", "Outcome", "Long-term impact"];

function Impact() {
  const q = useApi<R[]>("/performance/impact");
  return <Load q={q}>{(d) => d.length === 0 ? <Section><Empty title="No results chains recorded">Add them on a project, under Performance indicators.</Empty></Section> : (
    <div className="space-y-6">{d.map((p) => (
      <Section key={p.project_id} title={<Link className="hover:underline" href={`/projects/${p.project_id}?tab=indicators`}>{p.project}</Link>} note={p.statement}>
        <ol className="grid gap-px overflow-hidden rounded-[5px] border bg-line lg:grid-cols-5">{LEVELS.map((level) => { const items = p.levels.find((l: R) => l.level === level)?.items ?? []; return (
          <li key={level} className="bg-paper p-4"><h3 className="text-[13px] font-medium text-brand">{level}</h3>
            {items.length === 0 ? <p className="mt-2 text-[13px] text-muted">Not recorded</p> : <ul className="mt-2 space-y-3">{items.map((i: R) => <li key={i.id}><p className="text-[13px]">{i.name}</p><p className="num text-lg font-semibold">{i.actual === null ? <span className="text-sm font-normal text-muted">Not yet measured</span> : i.unit === "USD" ? money(i.actual) : number(i.actual, 1)}{i.actual !== null && i.target !== null && <span className="text-[13px] font-normal text-muted"> of {i.unit === "USD" ? money(i.target) : number(i.target, 1)}</span>}</p><p className="text-xs text-muted">{i.evidence}</p></li>)}</ul>}
          </li>); })}</ol>
      </Section>))}</div>)}</Load>;
}

function Cohorts() {
  const q = useApi<R[]>("/performance/cohorts");
  return <Load q={q}>{(d) => { const done = d.filter((c) => !c.in_progress), series = [{ key: "attendance_rate", label: "Attendance" }, { key: "completion_rate", label: "Completion" }]; return d.length === 0 ? <Section><Empty title="No program cohorts yet" /></Section> : (
    <div className="space-y-6">
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection title="Attendance and completion by cohort" note="Finished cohorts only" legend={series} table={{ head: ["Cohort", "Attendance", "Completion"], rows: done.map((c) => [c.cohort, percent(c.attendance_rate), percent(c.completion_rate)]) }}><TrendChart label="Attendance and completion by cohort" data={done} x="cohort" format={(v) => percent(v)} domain={[0, 100]} series={series} /></ChartSection>
        <ChartSection title="Change in knowledge score" note="Average change for people who answered both surveys. There is no comparison group."><BarRows label="Knowledge gain" format={(v) => `${v.toFixed(1)} points`} items={done.filter((c) => c.knowledge_gain !== null).map((c) => ({ name: c.cohort, value: c.knowledge_gain, note: `${c.paired_surveys} paired surveys` }))} /></ChartSection>
      </div>
      <Section flush title="Cohort comparison"><DataTable caption="Cohorts" rows={d} rowKey={(r) => r.program_id} columns={[{ key: "cohort", label: "Cohort", render: (r) => <><span className="font-medium">{r.cohort}</span>{r.in_progress && <Badge tone="brand" className="ml-2">In progress</Badge>}<span className="block text-xs text-muted">{day(r.start_date)} to {day(r.end_date)}</span></> }, { key: "enrolled", label: "Enrolled", numeric: true, render: (r) => `${r.enrolled} of ${r.capacity}` }, { key: "attendance_rate", label: "Attendance", numeric: true, render: (r) => percent(r.attendance_rate) }, { key: "participation_rate", label: "Participation", numeric: true, render: (r) => percent(r.participation_rate) }, { key: "completion_rate", label: "Completion", numeric: true, render: (r) => r.completion_rate === null ? "In progress" : percent(r.completion_rate) }, { key: "knowledge_gain", label: "Knowledge change", numeric: true, render: (r) => r.knowledge_gain === null ? "Not yet" : `+${r.knowledge_gain.toFixed(1)}` }, { key: "satisfaction", label: "Satisfaction", numeric: true, render: (r) => r.satisfaction === null ? "Not yet" : `${r.satisfaction.toFixed(1)} of 5` }]} /></Section>
    </div>); }}</Load>;
}

function Warnings() {
  const q = useApi<{ projects: R[]; factors: R[]; models: R[] }>("/performance/early-warnings");
  return <Load q={q}>{(d) => { const late = d.projects.filter((p) => p.estimate.available && p.estimate.days_from_target > 0); return (
    <div className="space-y-6">
      <Section flush title="Projected finish at the current pace" note={`${plural(late.length, "active project")} would finish after the target date. This is arithmetic on recorded progress, not a prediction model.`}>
        <DataTable caption="Projected finish" rows={d.projects} rowKey={(r) => r.project_id} pageSize={20} columns={[{ key: "name", label: "Project", render: (r) => <div className="min-w-52"><Link className="font-medium hover:underline" href={`/projects/${r.project_id}`}>{r.name}</Link><span className="block text-xs text-muted">{r.department}</span></div> }, { key: "progress", label: "Progress", render: (r) => <Progress value={r.progress} planned={r.planned_progress} label={r.name} /> }, { key: "target", label: "Target", render: (r) => <span className="num whitespace-nowrap">{day(r.target)}</span> }, { key: "finish", label: "At current pace", value: (r) => r.estimate.days_from_target, render: (r) => r.estimate.available ? <span className="num whitespace-nowrap">{day(r.estimate.date)}{r.estimate.days_from_target > 0 && <span className="block text-xs text-critical">{r.estimate.days_from_target} days late</span>}</span> : <span className="text-muted">{r.estimate.reason ?? r.estimate.note ?? "Not available"}</span> }, { key: "flags", label: "Warnings", sortable: false, render: (r) => r.flags.length ? <ul>{r.flags.map((f: R) => <li key={f.key} className="flex items-start gap-1.5"><SeverityIcon severity={f.severity} className="mt-0.5 size-3.5" />{f.text}</li>)}</ul> : <span className="text-muted">None</span> }]} />
      </Section>
      <Section flush title="What late tasks have in common" note="Share of finished tasks that were late. These are associations in past records, not causes."><DataTable caption="Factors" rows={d.factors} rowKey={(r) => r.factor} empty="Not enough finished tasks" columns={[{ key: "factor", label: "Factor" }, { key: "late_rate_with", label: "Late with it", numeric: true, render: (r) => percent(r.late_rate_with) }, { key: "late_rate_without", label: "Late without it", numeric: true, render: (r) => percent(r.late_rate_without) }, { key: "tasks_with", label: "Tasks with it", numeric: true }, { key: "tasks_without", label: "Tasks without it", numeric: true }]} /></Section>
      <div className="grid gap-6 xl:grid-cols-2">{d.models.map((x) => (
        <Section key={x.name} title={x.name} actions={<Badge tone={x.available ? "good" : "neutral"}>{x.available ? "In use" : "Switched off"}</Badge>}>
          <p>{x.reason ?? "The model improved on the average late rate when tested on newer tasks."}</p>
          <div className="mt-4"><Facts items={[["Records available", number(x.records)], ["Minimum to use", x.minimum], ...(x.metrics ? [["Ranking accuracy (AUC, 0.5 is chance)", x.metrics.auc?.toFixed(2)], ["Error against baseline (Brier)", `${x.metrics.brier?.toFixed(3)} against ${x.metrics.baseline_brier?.toFixed(3)}`]] as [string, string][] : [])]} /></div>
          {x.data_label && <p className="mt-3 text-xs text-muted">Trained on: {x.data_label.toLowerCase()}.</p>}
          {x.limitations && <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px] text-muted">{x.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul>}
        </Section>))}</div>
    </div>); }}</Load>;
}

function Indicators() {
  const q = useApi<{ kpis: Kpi[]; objectives: R[] }>("/performance/kpis"), departments = useApi<R[]>("/performance/departments"), focus = useFocus();
  return <Load q={q}>{(d) => { const kpis = focus.on ? d.kpis.filter((k) => focus.teams.some((t) => t.name === k.department)) : d.kpis, slipping = kpis.filter((k) => k.trend === "Declining" && k.target_met === false); return (
    <div className="space-y-6">
      {slipping.length > 0 && <Notice title={`${plural(slipping.length, "indicator")} below target and declining`}>{slipping.map((k) => k.name).join(", ")}</Notice>}
      <KpiTable kpis={kpis} />
      <Detail label="Goals, each department's delivery, and the recorded values">
      <Section flush title="Strategic objectives"><DataTable caption="Objectives" rows={d.objectives} rowKey={(r) => r.id} empty="No objectives yet" columns={[{ key: "name", label: "Objective", render: (r) => <span className="font-medium">{r.name}</span> }, { key: "priority", label: "Priority", numeric: true, render: (r) => `${r.priority} of 5` }, { key: "met", label: "Targets met", numeric: true, render: (r) => r.measured ? `${r.met} of ${r.measured}` : "Not measured" }, { key: "active_projects", label: "Active projects", numeric: true }, { key: "at_risk", label: "At risk", numeric: true, render: (r) => <span className={r.at_risk ? "text-critical" : ""}>{r.at_risk}</span> }]} /></Section>
      <Section flush title="Delivery by department" note="Finished and active projects"><Load q={departments}>{(x) => <DataTable caption="Department delivery" rows={x} rowKey={(r) => r.department_id} columns={[{ key: "department", label: "Department", render: (r) => <Link className="font-medium hover:underline" href={`/projects?department=${r.department_id}`}>{r.department}</Link> }, { key: "completed", label: "Completed", numeric: true }, { key: "on_time_rate", label: "On time", numeric: true, render: (r) => percent(r.on_time_rate) }, { key: "average_delay_days", label: "Average delay", numeric: true, render: (r) => r.average_delay_days === null ? "Not available" : `${number(r.average_delay_days)} days` }, { key: "active", label: "Active", numeric: true }, { key: "at_risk", label: "At risk", numeric: true }, { key: "effort_accuracy", label: "Hours used against estimate", numeric: true, render: (r) => r.effort_accuracy === null ? "Not available" : percent(r.effort_accuracy * 100) }]} />}</Load></Section>
      <RecordManager resource="kpi_observations" title="Indicator values" note="Add a new value each period" columns={["kpi_id", "period", "value"]} />
      <RecordManager resource="kpis" title="Indicator definitions" columns={["name", "unit", "baseline", "target", "direction", "frequency", "owner_id"]} />
      </Detail>
    </div>); }}</Load>;
}

export default function Performance() {
  useTitle("Performance Analytics");
  const url = useUrlState(), tab = url.get("tab") || "indicators";
  return (
    <>
      <PageHeader title="Performance Analytics" description="What was delivered, what changed, and what looks likely next" />
      <div className="mb-6"><Tabs label="Performance sections" value={tab} onChange={(v) => url.set({ tab: v === "indicators" ? null : v })} items={[{ key: "indicators", label: "Indicators" }, { key: "impact", label: "Results chain" }, { key: "cohorts", label: "Program cohorts", extra: true }, { key: "warnings", label: "Early warnings", extra: true }]} /></div>
      {tab === "impact" ? <Impact /> : tab === "cohorts" ? <Cohorts /> : tab === "warnings" ? <Warnings /> : <Indicators />}
    </>
  );
}
