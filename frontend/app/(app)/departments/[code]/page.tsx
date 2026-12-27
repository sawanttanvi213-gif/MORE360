"use client";
import { use } from "react";
import Link from "next/link";
import { BarRows } from "@/components/charts";
import { InsightList } from "@/components/decisions";
import { DepartmentSpecial } from "@/components/department-special";
import { KpiTable } from "@/components/kpis";
import { FieldTrips, MoretvIdeas } from "@/components/program-content";
import { RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Empty, Figures, Health, Load, PageHeader, Progress, Section, Status } from "@/components/ui/layout";
import { Tabs } from "@/components/ui/overlays";
import { day, moneyShort, number, percent } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useTitle, useUrlState } from "@/lib/hooks";
import type { Insight, Kpi, ProjectRow } from "@/lib/types";

interface Dept { department: { id: number; code: string; name: string; description: string }; projects: ProjectRow[]; capacity: Record<string, any> | null; people: { employee_id: number; name: string; title: string; utilization: number | null }[]; finance: Record<string, any> | null; insights: Insight[]; kpis: Kpi[]; tabs: { key: string; label: string }[]; can_edit: boolean; special: Record<string, any> | null }
const HEADLINE: Record<string, string> = { YOUTH: "Programs", MARKETING: "Results", REALESTATE: "Properties", COMMUNITY: "Events and partners", ENERGY: "Research", DIGITAL: "Website", ADMIN: "Administration" };
/** Sample program material, beside the recorded data of the department that runs it. */
const CONTENT: Record<string, { key: string; label: string; View: () => React.ReactNode }> = { MARKETING: { key: "moretv", label: "MOREtv ideas", View: MoretvIdeas }, YOUTH: { key: "trips", label: "Field trips", View: FieldTrips } };
const plural = (l: string) => (l === "Attendance" ? l : l.endsWith("y") ? `${l.slice(0, -1)}ies` : l.endsWith("s") ? l : `${l}s`);

export default function DepartmentPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = use(params), url = useUrlState(), q = useApi<Dept>(`/departments/${code}`), tab = url.get("tab") || "overview", focus = useFocus();
  useTitle(q.data?.department.name);
  return <Load q={q}>{(d) => {
    const content = CONTENT[d.department.code], record = d.tabs.find((t) => t.key === tab), running = d.projects.filter((p) => ["Active", "Approved", "On Hold"].includes(p.status));
    return (
      <>
        <PageHeader back={focus.view === "lead" ? { href: "/departments", label: "Department Workspaces" } : undefined} title={d.department.name} description={d.department.description} />
        <div className="mb-6"><Tabs label="Department sections" value={tab} onChange={(v) => url.set({ tab: v === "overview" ? null : v })} items={[{ key: "overview", label: "Overview" }, { key: "work", label: HEADLINE[d.department.code] ?? "Work" }, ...(content ? [{ key: content.key, label: content.label }] : []), { key: "indicators", label: "Indicators", extra: true }, ...d.tabs.map((t) => ({ key: t.key, label: plural(t.label), extra: true }))]} /></div>
        {tab === "overview" && <div className="space-y-6">
          <Figures items={[{ label: "Active projects", value: number(d.projects.filter((p) => p.status === "Active").length), href: `/projects?department=${d.department.id}` }, { label: "Planned against available hours", plain: "Team time already booked", value: percent(d.capacity?.utilization), note: "Next 6 weeks", href: `/resources?department=${d.department.id}`, tone: (d.capacity?.utilization ?? 0) > 100 ? "critical" : undefined }, { label: "Budget used", value: d.finance ? percent(d.finance.budget_utilization) : "Restricted", note: d.finance ? `${moneyShort(d.finance.actual_cost)} of ${moneyShort(d.finance.approved_budget)}` : undefined, href: d.finance ? `/finance?department=${d.department.id}` : undefined }, { label: "Indicators on target", plain: "Targets reached", value: d.kpis.length ? `${d.kpis.filter((k) => k.target_met).length} of ${d.kpis.length}` : "None defined" }]} />
          {d.insights.length > 0 && <Section flush title="Needs a decision"><InsightList insights={d.insights} limit={4} /></Section>}
          <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <Section flush title="Current projects"><DataTable caption="Department projects" rows={running} rowKey={(r) => r.id} empty="No current projects" columns={[{ key: "name", label: "Project", render: (r) => <Link className="font-medium hover:underline" href={`/projects/${r.id}`}>{r.name}</Link> }, { key: "status", label: "Status", render: (r) => <Status value={r.status} /> }, { key: "health", label: "Health", render: (r) => <Health value={r.health} /> }, { key: "progress", label: "Progress", render: (r) => <Progress value={r.progress} planned={r.planned_progress} label={r.name} /> }, { key: "target_date", label: "Target", render: (r) => <span className="num whitespace-nowrap">{day(r.target_date)}</span> }]} /></Section>
            <Section title="Team workload" note="Next 6 weeks. The dark mark is 100%.">{d.people.length ? <BarRows label="Team workload" format={(v) => percent(v)} reference={100} max={Math.max(130, ...d.people.map((p) => p.utilization ?? 0))} items={d.people.map((p) => ({ name: p.name, value: p.utilization ?? 0, href: `/resources?department=${d.department.id}&employee=${p.employee_id}`, tone: (p.utilization ?? 0) > 100 ? "critical" as const : undefined }))} /> : <Empty title="No people in this department" />}</Section>
          </div>
        </div>}
        {tab === "work" && <DepartmentSpecial code={d.department.code} special={d.special} />}
        {content && tab === content.key && <content.View />}
        {tab === "indicators" && <KpiTable kpis={d.kpis} />}
        {record && <RecordManager key={record.key} resource={record.key} title={plural(record.label)} search canEdit={d.can_edit} note={record.key === "participants" ? "Pseudonymous codes only. Never enter names, contact details or health information." : undefined} />}
      </>);
  }}</Load>;
}
