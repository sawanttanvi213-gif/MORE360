"use client";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import scene from "@/public/assets/web/executive-overview.webp";
import { BarRows, ChartSection, TrendChart } from "@/components/charts";
import { InsightList, type PendingDecision, PendingDecisions } from "@/components/decisions";
import { FocusOverview } from "@/components/focus";
import { MyWork } from "@/components/my-work";
import { GlobalFilters } from "@/components/overview-filters";
import { Button } from "@/components/ui/controls";
import { Empty, Figures, Load, Recommendation, Section } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { query } from "@/lib/api";
import { day, dayShort, longDay, month, money, moneyShort, number, percent, plural } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useMe, useTitle, useUrlState } from "@/lib/hooks";
import type { Insight, Me } from "@/lib/types";
import { useSimple } from "@/lib/view";

interface Overview {
  period: { from: string; to: string };
  kpis: { active_projects: number; completed: number; completed_on_time: number; on_time_rate: number | null; budget_utilization: number | null; budget: number | null; spent: number | null; resource_utilization: number | null; resource_basis: string; overallocated_hours: number; attention: number; at_risk: number; is_current: boolean };
  health: { health: string; count: number }[]; departments: { department_id: number; department: string; budget: number; spent: number; committed: number; forecast: number; utilization: number | null }[];
  trend: { month: string; active: number; completed: number; on_time_rate: number | null; spend: number | null }[]; insights: Insight[];
  milestones: { id: number; name: string; due_date: string; project_id: number; project: string; days: number; is_critical: boolean }[];
  capacity: { department_id: number; department: string; available: number; allocated: number; utilization: number | null }[];
  inactive: { project_id: number; name: string; owner: string | null; days: number }[]; priorities: { project_id: number; name: string; score: number | null; recommendation: string | null; status: string }[]; decisions: PendingDecision[]; finance_visible: boolean; has_data: boolean;
}
const HEALTH_COLOR: Record<string, string> = { "On track": "var(--color-series-1)", "Needs attention": "var(--color-warn)", "At risk": "var(--color-critical)", "On Hold": "#8b97ab" };

function Welcome({ me, data, about }: { me?: Me; data?: Overview; about?: string }) {
  const simple = useSimple();
  const hour = new Date().getHours(), greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const k = data?.kpis, waiting = data?.decisions.length ?? 0;
  return (
    <header className="mb-5 flex min-h-[136px] items-center justify-between gap-6 overflow-hidden rounded-md bg-brand-soft pl-5 sm:pl-7">
      <div className="min-w-0 py-4 pr-5">
        <h1 className="text-[13px] font-medium text-brand">{simple ? "Overview" : "Executive Overview"}</h1>
        <p className="mt-0.5 text-2xl leading-tight font-semibold tracking-tight">{greeting}{me && `, ${me.name.split(" ")[0]}`}</p>
        {me && <p className="mt-1 text-muted">{longDay(me.today)}</p>}
        <p className="mt-1.5 min-h-[21px]">{about ? about : data?.has_data && k && <>{k.attention ? `${plural(k.attention, "project")} ${k.attention === 1 ? "needs" : "need"} attention` : "No project needs attention"}{waiting > 0 && ` and ${plural(waiting, "decision")} ${waiting === 1 ? "waits" : "wait"} for approval`}. {!simple && <span className="text-muted">Figures cover {day(data.period.from)} to {day(data.period.to)}.</span>}</>}</p>
      </div>
      <Image src={scene} alt="" loading="eager" sizes="260px" className="hidden h-[136px] w-auto shrink-0 self-end sm:block lg:mr-6" />
    </header>
  );
}

export default function ExecutiveOverview() {
  useTitle("Executive Overview");
  const url = useUrlState(), router = useRouter(), me = useMe(), simple = useSimple(), focus = useFocus();
  const f = Object.fromEntries(["date_from", "date_to", "department_id", "project_id", "owner_id", "status"].map((k) => [k, url.get(k)]));
  const q = useApi<Overview>("/overview", f);
  const names = focus.areas.map((a) => a.name), about = !focus.on ? undefined : focus.view === "own" ? "Here is your own work, with what is due first." : `Here is how ${names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]} are` : `${names[0]} is`} doing.`;
  const carry = (extra: Record<string, any>) => `/projects${query({ department: f.department_id, owner: f.owner_id, ...extra })}`;
  if (focus.on && focus.view === "own") return <><Welcome me={me.data} about={about} /><MyWork header={false} /></>;
  return (
    <>
      <Welcome me={me.data} data={q.data} about={about} />
      {focus.ready && !focus.on && <GlobalFilters get={url.get} set={url.set} />}
      <Load q={q}>{(d) => d.has_data && !focus.ready ? null : d.has_data && focus.on ? <FocusOverview decisions={d.decisions} /> : !d.has_data ? (
        <Section><Empty title="No projects match" action={me.data?.workspace.is_demo ? <Button variant="outline" onClick={() => router.replace("/")}>Clear filters</Button> : <Button asChild><Link href="/data">Import organization data</Link></Button>}>{me.data?.workspace.is_demo ? "Change or clear the filters to see results." : "Import projects, people and budgets, or add the first project, to start."}</Empty></Section>
      ) : (
        <div className="space-y-6">
          <Figures items={[
            { label: "Active projects", plain: "Projects under way", value: number(d.kpis.active_projects), note: `${plural(d.kpis.at_risk, "project")} at risk`, href: carry({ status: "Active" }) },
            ...(simple ? [] : [{ label: "On-time delivery", value: percent(d.kpis.on_time_rate), note: d.kpis.completed ? `${d.kpis.completed_on_time} of ${d.kpis.completed} completed on time` : "No projects completed in this period", href: carry({ status: "Completed", from: d.period.from, to: d.period.to }) }]),
            { label: "Budget utilization", plain: "Budget spent so far", value: d.finance_visible ? percent(d.kpis.budget_utilization) : "Restricted", note: d.finance_visible ? `${moneyShort(d.kpis.spent)} of ${moneyShort(d.kpis.budget)}` : "Not available for your role", href: d.finance_visible ? "/finance" : undefined },
            { label: "Resource utilization", plain: "Team time already booked", value: percent(d.kpis.resource_utilization), note: simple ? "Of everyone's available hours" : d.kpis.overallocated_hours > 0 ? `${number(d.kpis.overallocated_hours)} hours over capacity, ${d.kpis.resource_basis}` : d.kpis.resource_basis, href: "/resources" },
            { label: "Projects requiring attention", plain: "Projects that need help", value: number(d.kpis.attention), note: "At risk or needing action", href: carry({ flag: "attention" }), tone: d.kpis.attention > 0 ? "critical" : undefined },
          ]} />

          <Section flush id="decisions" title={simple ? "Look at these first" : "Decisions requiring attention"} note={d.insights.length ? simple ? "The most urgent things, in order. Select one to see what to do." : "Ordered by severity. Each one links to the records behind it." : undefined}>
            {d.insights.length ? <InsightList key={JSON.stringify(f)} insights={d.insights} /> : <Empty title="Nothing needs a decision">No rule found an issue in the selected records.</Empty>}
          </Section>

          {d.decisions.length > 0 && <Section flush title={simple ? "Waiting for a yes or no" : "Pending leadership decisions"} note={`${plural(d.decisions.length, "decision")} waiting for approval`}><PendingDecisions items={d.decisions} /></Section>}

          <Detail label="Project health, team capacity, budgets, delivery over time, milestones and priorities">
          <div className="grid gap-6 xl:grid-cols-2">
            <div className="space-y-6">
            <ChartSection title="Project health" note={`${d.health.find((h) => h.health === "On track")?.count ?? 0} of ${d.health.reduce((s, h) => s + h.count, 0)} running projects are on track${d.finance_visible ? "" : ", not counting budgets your role cannot see"}`}>
              <div className="flex h-7 gap-0.5" role="img" aria-label={d.health.map((h) => `${h.count} ${h.health}`).join(", ")}>{d.health.map((h) => <div key={h.health} style={{ flex: h.count, background: HEALTH_COLOR[h.health] ?? "#8b97ab" }} className="first:rounded-l-[4px] last:rounded-r-[4px]" />)}</div>
              <ul className="mt-4 divide-y">{d.health.map((h) => <li key={h.health}><Link href={carry({ health: h.health })} className="flex items-center gap-2 py-2 hover:text-brand"><span aria-hidden className="size-2.5 rounded-[2px]" style={{ background: HEALTH_COLOR[h.health] ?? "#8b97ab" }} /><span className="flex-1">{h.health}</span><span className="num font-medium">{h.count}</span></Link></li>)}</ul>
            </ChartSection>
            <Section flush title="Projects without recent updates">{d.inactive.length ? <ul className="divide-y border-t">{d.inactive.map((p) => <li key={p.project_id}><Link href={`/projects/${p.project_id}`} className="flex justify-between gap-4 px-5 py-2.5 hover:bg-cloud"><span className="min-w-0"><span className="block truncate">{p.name}</span><span className="text-[13px] text-muted">{p.owner ?? "No owner"}</span></span><span className="num shrink-0 text-[13px] text-critical">{p.days} days</span></Link></li>)}</ul> : <Empty title="All active projects have recent updates" />}</Section>
            </div>
            <ChartSection title="Team capacity, next 6 weeks" note={(() => { const over = d.capacity.filter((c) => (c.utilization ?? 0) > 100); return over.length ? `${over.map((c) => c.department).join(" and ")} ${over.length > 1 ? "are" : "is"} planned beyond available hours` : "Every department is within its available hours"; })()}>
              <BarRows label="Utilization by department" format={(v) => percent(v)} reference={100} max={Math.max(130, ...d.capacity.map((c) => c.utilization ?? 0))} items={d.capacity.map((c) => ({ name: c.department, value: c.utilization ?? 0, tone: (c.utilization ?? 0) > 100 ? "critical" as const : undefined, href: `/resources?department=${c.department_id}` }))} />
              <p className="mt-3 text-xs text-muted">The dark mark is 100% of available hours.</p>
            </ChartSection>
          </div>

          <div className={d.finance_visible ? "grid gap-6 xl:grid-cols-2" : ""}>
            {d.finance_visible && <ChartSection title="Budget by department" note="Spent to date against approved budget for running projects" table={{ head: ["Department", "Approved", "Spent", "Forecast"], rows: d.departments.map((x) => [x.department, money(x.budget), money(x.spent), money(x.forecast)]) }}>
              <BarRows label="Budget used by department" format={(v) => money(v)} items={d.departments.filter((x) => x.budget > 0 || x.spent > 0).map((x) => ({ name: x.department, value: x.spent, planned: x.budget, note: `of ${moneyShort(x.budget)}`, tone: (x.utilization ?? 0) > 100 ? "critical" as const : undefined, href: `/finance?department=${x.department_id}` }))} />
              <p className="mt-3 text-xs text-muted">The dark mark is the approved budget.</p>
            </ChartSection>}
            <ChartSection title="On-time delivery over time" note="Share of projects finished by their target date, over the six months up to each point" table={{ head: ["Month", "Active", "Completed", "On time"], rows: d.trend.map((t) => [month(t.month), t.active, t.completed, percent(t.on_time_rate)]) }}>
              <TrendChart label="On-time delivery rate by month" data={d.trend} x="month" tick={month} domain={[0, 100]} format={(v) => percent(v)} series={[{ key: "on_time_rate", label: "On time" }]} tooltipSeries={[{ key: "on_time_rate", label: "On time" }]} height={240} connect />
            </ChartSection>
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Section flush title="Critical milestones">{d.milestones.length ? <ul className="divide-y border-t">{d.milestones.map((m) => <li key={m.id}><Link href={`/projects/${m.project_id}?tab=tasks`} className="flex justify-between gap-4 px-5 py-2.5 hover:bg-cloud"><span className="min-w-0"><span className="block truncate">{m.name}</span><span className="block truncate text-[13px] text-muted">{m.project}</span></span><span className="shrink-0 text-right text-[13px]"><span className="num block">{dayShort(m.due_date)}</span><span className={m.days < 0 ? "text-critical" : "text-muted"}>{m.days < 0 ? `${-m.days} days late` : m.days === 0 ? "Today" : `in ${m.days} days`}</span></span></Link></li>)}</ul> : <Empty title="No milestones due soon" />}</Section>
            <Section flush title="Strategic priorities" actions={<Button asChild variant="ghost" size="sm"><Link href="/prioritization">View ranking</Link></Button>}>{d.priorities.length ? <ol className="divide-y border-t">{d.priorities.map((p) => <li key={p.project_id}><Link href={`/projects/${p.project_id}?tab=decisions`} className="flex items-center gap-3 px-5 py-2.5 hover:bg-cloud"><span className="num w-8 font-medium">{number(p.score)}</span><span className="min-w-0 flex-1"><span className="block truncate">{p.name}</span><span className="text-[13px] text-muted">{p.status}</span></span><Recommendation value={p.recommendation} /></Link></li>)}</ol> : <Empty title="No scored projects" />}</Section>
          </div>
          </Detail>
        </div>
      )}</Load>
    </>
  );
}
