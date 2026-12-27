"use client";
import Link from "next/link";
import { BarRows, ChartSection, ColumnChart, TrendChart, Waterfall } from "@/components/charts";
import { TeamPicker } from "@/components/focus";
import { RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Input, Select } from "@/components/ui/controls";
import { Empty, Figures, Load, Notice, PageHeader, Section, Status } from "@/components/ui/layout";
import { Detail, Filters } from "@/components/ui/simple";
import { Tabs } from "@/components/ui/overlays";
import { day, money, moneyShort, month, number, percent, plural, shortDepartment } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useSimple } from "@/lib/view";
import { useApi, useLookup, useMe, useTitle, useUrlState } from "@/lib/hooks";

type R = Record<string, any>;
interface Finance { totals: R; waterfall: { name: string; value: number; kind: string }[]; departments: R[]; monthly: { month: string; amount: number; partial: boolean }[]; forecast: R; burn_rate: number | null; months_of_runway: number | null; categories: { category: string; amount: number }[]; funding: R[]; projects: R[]; period: { from: string; to: string; spent: number }; scope: string }

export default function FinancePage() {
  useTitle("Financial Analytics");
  const simple = useSimple(), url = useUrlState(), me = useMe().data, tab = url.get("tab") || "overview", focus = useFocus(), pick = focus.on && me?.finance_scope === "all", whole = me?.workspace.more_departments === false, department = url.get("department") || (pick && !whole ? String(focus.teams[0].id) : ""); // With only the focus teams open, the first view is all of them together.
  const allowed = me && me.finance_scope !== "none", departments = useLookup("departments");
  const q = useApi<Finance>(allowed && focus.ready ? "/finance" : null, { department_id: department, date_from: url.get("from"), date_to: url.get("to") }), units = useApi<R[]>(allowed && tab === "value" ? "/finance/cost-effectiveness" : null, { department_id: department });
  if (me && !allowed) return <Section><Empty title="Financial information is restricted">Your role does not include budgets or expenses.</Empty></Section>;
  return (
    <>
      <PageHeader title="Financial Analytics" description={q.data && `Budgets for current projects. Spending detail from ${day(q.data.period.from)} to ${day(q.data.period.to)}.`} actions={<Filters className="no-print" active={!!(url.get("department") && !focus.on || url.get("from") || url.get("to"))}>
        <Input type="date" aria-label="From" className="w-36" value={url.get("from")} onChange={(e) => url.set({ from: e.target.value })} /><Input type="date" aria-label="To" className="w-36" value={url.get("to")} onChange={(e) => url.set({ to: e.target.value })} />
        {me?.finance_scope === "all" && !focus.on && <Select aria-label="Department" className="w-48" value={department} onChange={(e) => url.set({ department: e.target.value })}><option value="">All departments</option>{departments.data?.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select>}</Filters>} />
      {pick && <TeamPicker all={whole} value={department} onChange={(id) => url.set({ department: id })} />}
      <div className="mb-6"><Tabs label="Finance sections" value={tab} onChange={(v) => url.set({ tab: v === "overview" ? null : v })} items={[{ key: "overview", label: "Overview" }, { key: "projects", label: "Projects" }, { key: "funding", label: "Funding", extra: true }, { key: "value", label: "Return and cost-effectiveness", extra: true }]} /></div>
      <Load q={q}>{(d) => {
        const t = d.totals, over = d.projects.filter((p) => p.status !== "Completed" && p.forecast_overrun > 0).sort((a, b) => b.forecast_overrun - a.forecast_overrun), f = d.forecast, funded = d.projects.filter((p) => p.status !== "Completed" && p.approved_budget).sort((a, b) => b.approved_budget - a.approved_budget).slice(0, 8);
        const history = d.monthly.filter((m) => !m.partial).slice(-15), last = history[history.length - 1];
        const chart: R[] = [...history.map((m) => ({ month: m.month, amount: m.amount })), ...(f.available ? f.points.map((p: R) => ({ month: p.month, expected: p.value, band: [p.low, p.high] })) : [])];
        if (f.available && last) { const i = chart.findIndex((c) => c.month === last.month); chart[i] = { ...chart[i], expected: last.amount, band: [last.amount, last.amount] }; }
        if (!d.projects.length) return <Section><Empty title="No financial records here">Record a budget on a project, or import budgets and expenses.</Empty></Section>;
        if (tab === "projects") return (
          <Section flush title="Budget and forecast by project"><DataTable caption="Project finances" rows={d.projects} rowKey={(r) => r.project_id} pageSize={60} columns={[
            { key: "name", label: "Project", render: (r) => <div className="min-w-52"><Link href={`/projects/${r.project_id}?tab=budget`} className="font-medium hover:underline">{r.name}</Link><span className="block text-xs text-muted">{r.department}</span></div> }, { key: "status", label: "Status", detail: true, render: (r) => <Status value={r.status} /> },
            { key: "approved_budget", label: "Approved", numeric: true, render: (r) => r.approved_budget === null ? "Not set" : money(r.approved_budget) }, { key: "actual_cost", label: "Spent", numeric: true, render: (r) => money(r.actual_cost) }, { key: "budget_utilization", label: "Used", numeric: true, render: (r) => <span className={r.budget_utilization > 100 ? "text-critical" : ""}>{r.budget_utilization === null ? "" : percent(r.budget_utilization)}</span> },
            { key: "estimate_at_completion", label: "Forecast", detail: true, numeric: true, render: (r) => money(r.estimate_at_completion) }, { key: "variance", label: "Under or over", numeric: true, render: (r) => r.variance === null ? "" : <span className={r.variance < 0 ? "text-critical" : ""}>{r.variance < 0 ? `${money(-r.variance)} over` : `${money(r.variance)} under`}</span> },
          ]} /></Section>);
        if (tab === "funding") return (
          <div className="space-y-6">{d.scope !== "all" ? <Section><Empty title="Funding sources are visible to leadership only" /></Section> : <>
            <Section title="Funding allocation" note="Allocated to project budgets against the total. The dark mark is the total."><BarRows label="Funding allocated" format={(v) => money(v)} items={d.funding.map((s) => ({ name: s.name, value: s.allocated, planned: s.total, note: `of ${moneyShort(s.total)}, ${money(s.unallocated)} free`, tone: s.allocated > s.total ? "critical" as const : undefined }))} /></Section>
            <RecordManager resource="funding_sources" title="Funding sources" /></>}</div>);
        if (tab === "value") return (
          <div className="space-y-6">
            <Section flush title="Return on investment" note="Only for projects expected to earn revenue, and only once revenue is recorded"><DataTable caption="Return on investment" rows={d.projects.filter((p) => p.revenue_expected)} rowKey={(r) => r.project_id} empty="No project is expected to earn revenue" columns={[{ key: "name", label: "Project", render: (r) => <Link href={`/projects/${r.project_id}?tab=budget`} className="font-medium hover:underline">{r.name}</Link> }, { key: "actual_cost", label: "Cost", numeric: true, render: (r) => money(r.actual_cost) }, { key: "revenue", label: "Revenue", numeric: true, render: (r) => r.revenue === null ? <span className="text-muted">None recorded</span> : money(r.revenue) }, { key: "roi_percent", label: "Return", numeric: true, render: (r) => r.roi_percent === null ? <span className="text-muted">Not available</span> : percent(r.roi_percent, 1) }, { key: "roi_note", label: "Basis", sortable: false }]} /></Section>
            <Section flush title="Cost-effectiveness of programs" note="Community programs are judged on cost for each outcome. No money value is assigned to them."><Load q={units}>{(u) => <DataTable caption="Cost-effectiveness" rows={u} rowKey={(r) => r.project_id} empty="No program outcomes recorded" columns={[{ key: "name", label: "Program", render: (r) => <Link href={`/projects/${r.project_id}`} className="font-medium hover:underline">{r.name}</Link> }, { key: "count", label: "People reached", numeric: true, render: (r) => number(r.count) }, { key: "cost", label: "Cost", numeric: true, render: (r) => money(r.cost) }, { key: "cost_per_unit", label: "Cost each", numeric: true, render: (r) => r.cost_per_unit === null ? "Not available" : `${money(r.cost_per_unit)} per ${r.unit}` }, { key: "cost_per_outcome", label: "Cost per outcome", numeric: true, render: (r) => r.cost_per_outcome == null ? <span className="text-muted">Not available</span> : `${money(r.cost_per_outcome)} per ${r.outcome_unit}` }]} />}</Load></Section>
          </div>);
        return (
          <div className="space-y-6">
            {over.length > 0 && <Notice tone="critical" title={`${plural(over.length, "project")} forecast to finish over budget, by ${money(t.forecast_overrun)} in total`}>{over.slice(0, 4).map((p, i) => <span key={p.project_id}>{i > 0 && ", "}<Link className="underline" href={`/projects/${p.project_id}?tab=budget`}>{p.name}</Link> ({money(p.forecast_overrun)})</span>)}</Notice>}
            <Figures items={[{ label: "Approved budget", value: moneyShort(t.approved_budget), note: plural(t.funded_projects, "current project") }, { label: "Spent", value: moneyShort(t.actual_cost), note: `${percent(t.budget_utilization)} of budget` }, { label: "Forecast at completion", plain: "Likely final cost", value: moneyShort(t.estimate_at_completion), note: t.variance < 0 ? `${money(-t.variance)} over budget` : `${money(t.variance)} under budget`, tone: t.variance < 0 ? "critical" : undefined }, { label: "Average monthly spending", plain: "Spent in a typical month", value: moneyShort(d.burn_rate), note: d.months_of_runway === null ? undefined : `Remaining budget lasts ${number(d.months_of_runway, 1)} months at this rate` }]} />
            {simple && funded.length > 0 && <Section title="Spent so far on each project" note="The dark mark is the approved budget."><BarRows label="Spent so far on each project" format={(v) => money(v)} items={funded.map((p) => ({ name: p.name, value: p.actual_cost, planned: p.approved_budget, note: `of ${money(p.approved_budget)}`, tone: p.actual_cost > p.approved_budget ? "critical" as const : undefined, href: `/projects/${p.project_id}?tab=budget` }))} /></Section>}
            <Detail label="Where the budget goes, spending by month, department and category">
            <div className="grid gap-6 xl:grid-cols-2">
              <ChartSection title="Where the approved budget goes" note={t.variance < 0 ? `After spending, commitments and expected costs, the balance is ${money(t.variance)}` : `${money(t.variance)} is left after all expected costs`} table={{ head: ["Step", "Amount"], rows: d.waterfall.map((w) => [w.name, money(w.value)]) }}><Waterfall label="Budget waterfall" data={d.waterfall} format={moneyShort} /></ChartSection>
              <ChartSection title="Monthly spending and forecast" note={f.available ? `Next months use "${f.method.toLowerCase()}", the method with the smallest error on past months. The band covers about 80% of past errors.` : f.reason ?? f.note} legend={[{ key: "amount", label: "Spent" }, { key: "expected", label: "Expected", color: "var(--color-series-1)", dashed: true }]} table={{ head: ["Month", "Spent", "Expected", "Range"], rows: chart.map((c) => [month(c.month), c.amount === undefined ? "" : money(c.amount), c.expected === undefined ? "" : money(c.expected), c.band && c.amount === undefined ? c.band.map(money).join(" to ") : ""]) }}>
                <TrendChart label="Monthly spending" data={chart} x="month" tick={month} format={moneyShort} bandKey="band" series={[{ key: "amount", label: "Spent" }, { key: "expected", label: "Expected", color: "var(--color-series-1)", dashed: true }]} height={228} /></ChartSection>
            </div>
            <div className="grid gap-6 xl:grid-cols-2">
              <ChartSection title="Budget against forecast by department" legend={[{ key: "approved_budget", label: "Approved budget" }, { key: "estimate_at_completion", label: "Forecast at completion" }]} table={{ head: ["Department", "Approved", "Spent", "Forecast"], rows: d.departments.map((x) => [x.department, money(x.approved_budget), money(x.actual_cost), money(x.estimate_at_completion)]) }}><ColumnChart label="Budget and forecast by department" data={d.departments.map((x) => ({ ...x, short: shortDepartment(x.department) }))} x="short" series={[{ key: "approved_budget", label: "Approved budget" }, { key: "estimate_at_completion", label: "Forecast at completion" }]} format={moneyShort} /></ChartSection>
              <Section title="Spending by category" note={d.categories[0] && `${d.categories[0].category} is the largest, ${percent((d.categories[0].amount / d.categories.reduce((s, c) => s + c.amount, 0)) * 100)} of ${money(d.period.spent)} in this period`}><BarRows label="Spending by category" format={(v) => money(v)} items={d.categories.map((c) => ({ name: c.category, value: c.amount }))} /></Section>
            </div>
            </Detail>
          </div>);
      }}</Load>
    </>
  );
}
