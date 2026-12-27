"use client";
import { useState } from "react";
import { day, dayShort, money, moneyShort, month, number, percent, plural } from "@/lib/format";
import { BarRows, ChartSection, ColumnChart, SERIES, TrendChart } from "./charts";
import { DataTable } from "./table";
import { Select, Slider } from "./ui/controls";
import { Badge, Empty, Facts, Figures, Notice, Progress, Section, Status } from "./ui/layout";

type R = Record<string, any>;
const Finding = ({ f }: { f: R | null | undefined }) => (f ? <Notice title={f.title}><p>{f.text}</p><p className="mt-1">{f.action}</p></Notice> : null);

function Youth({ s }: { s: R }) {
  const c = s.current, chosen = [...s.weekly_attendance].slice(-3) as R[], done = s.cohorts.filter((x: R) => !x.in_progress);
  const weeks = [1, 2, 3, 4, 5, 6].map((w) => ({ week: `Week ${w}`, ...Object.fromEntries(chosen.map((x) => [x.cohort, x.weeks[w - 1]])) })), series = chosen.map((x) => ({ key: x.cohort, label: x.cohort }));
  if (!s.cohorts.length) return <Section><Empty title="No program cohorts yet">Add the first cohort below.</Empty></Section>;
  return (
    <div className="space-y-6">
      <Finding f={s.finding} />
      {c && <Section title={`${c.cohort}, ${c.in_progress ? "in progress" : "finished"}`} note={`${day(c.start_date)} to ${day(c.end_date)}`}><Facts columns={4} items={[["Enrolled", `${c.enrolled} of ${c.capacity} places`], ["Attendance so far", percent(c.attendance_rate)], ["Participation", percent(c.participation_rate)], ["Cost", c.cost == null ? "Restricted" : `${money(c.cost)}, ${money(c.cost_per_participant)} each`]]} /></Section>}
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection title="Weekly attendance" note="Last three cohorts" legend={series} table={{ head: ["Week", ...chosen.map((x) => x.cohort)], rows: weeks.map((w: R) => [w.week, ...chosen.map((x) => percent(w[x.cohort]))]) }}><TrendChart label="Weekly attendance by cohort" data={weeks} x="week" domain={[0, 100]} format={(v) => percent(v)} series={series} /></ChartSection>
        <ChartSection title="Completion by cohort" note="Share of enrolled participants who finished"><ColumnChart label="Completion by cohort" data={done} x="cohort" series={[{ key: "completion_rate", label: "Completion" }]} format={(v) => percent(v)} height={220} /></ChartSection>
      </div>
      <Section flush title="Cohort results"><DataTable caption="Cohort results" rows={s.cohorts as R[]} rowKey={(r) => r.program_id} columns={[{ key: "cohort", label: "Cohort" }, { key: "enrolled", label: "Enrolled", numeric: true }, { key: "attendance_rate", label: "Attendance", numeric: true, render: (r) => percent(r.attendance_rate) }, { key: "completion_rate", label: "Completion", numeric: true, render: (r) => r.in_progress ? "In progress" : percent(r.completion_rate) }, { key: "knowledge_gain", label: "Knowledge change", numeric: true, render: (r) => r.knowledge_gain === null ? "Not yet" : `+${r.knowledge_gain.toFixed(1)} points` }, { key: "cost_per_completion", label: "Cost per completion", numeric: true, render: (r) => r.cost == null ? "Restricted" : money(r.cost_per_completion) }]} /></Section>
      {s.teams.length > 0 && <Section flush title={`Teams in ${c?.cohort ?? "the latest cohort"}`} note="Business ideas, deliverables and team budgets"><DataTable caption="Teams" rows={s.teams as R[]} rowKey={(r) => r.id} columns={[{ key: "name", label: "Team", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.venture}</span></> }, { key: "members", label: "Members", numeric: true }, { key: "accepted", label: "Deliverables accepted", render: (r) => <Progress value={r.total ? r.accepted / r.total : null} label={`${r.name} deliverables`} /> }, { key: "submitted", label: "Awaiting review", numeric: true }, { key: "late", label: "Late", numeric: true, render: (r) => <span className={r.late ? "text-critical" : ""}>{r.late}</span> }, { key: "spent", label: "Budget used", numeric: true, render: (r) => r.budget == null ? "Restricted" : `${money(r.spent)} of ${money(r.budget)}` }]} /></Section>}
    </div>
  );
}

function Marketing({ s }: { s: R }) {
  const [measure, setMeasure] = useState("conversion_rate");
  const measures: R = { conversion_rate: ["Conversion rate", (v: number) => percent(v, 1)], engagement_rate: ["Engagement rate", (v: number) => percent(v, 1)], click_through_rate: ["Click-through rate", (v: number) => percent(v, 1)], registrations: ["Registrations", (v: number) => number(v)], ...(s.channels.some((c: R) => c.cost_per_registration !== null) ? { cost_per_registration: ["Cost per registration", (v: number) => `$${v.toFixed(2)}`] } : {}) };
  const [label, format] = measures[measure];
  if (!s.campaigns.length) return <Section><Empty title="No campaigns yet">Add or import campaigns to see results.</Empty></Section>;
  return (
    <div className="space-y-6">
      <Finding f={s.finding} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Section title="Campaign funnel" note={s.funnel[3].value ? `${percent((s.funnel[4].value / s.funnel[3].value) * 100)} of registrations became enrollments` : undefined}><ul className="space-y-3">{s.funnel.map((f: R, i: number) => <li key={f.stage} className="text-[13px]"><span className="flex justify-between"><span>{f.stage}</span><span className="num">{number(f.value)}{i > 0 && s.funnel[i - 1].value > 0 && <span className="ml-2 text-muted">{percent((f.value / s.funnel[i - 1].value) * 100, 1)} of previous</span>}</span></span><span aria-hidden className="mt-1 block h-2.5 rounded-[3px] bg-[#e6ebf2]"><span className="block h-full min-w-0.5 rounded-[3px] bg-series-1" style={{ width: `${(Math.log10(f.value + 1) / Math.log10(s.funnel[0].value + 1)) * 100}%` }} /></span></li>)}</ul><p className="mt-3 text-xs text-muted">Bars use a logarithmic scale because the stages differ by orders of magnitude.</p></Section>
        <Section title="Channel comparison" actions={<Select aria-label="Measure" className="h-8 w-48 text-[13px]" value={measure} onChange={(e) => setMeasure(e.target.value)}>{Object.entries(measures).map(([k, v]: any) => <option key={k} value={k}>{v[0]}</option>)}</Select>}><BarRows label={label} format={format} items={[...s.channels].filter((c: R) => c[measure] !== null).sort((a: R, b: R) => b[measure] - a[measure]).map((c: R) => ({ name: c.channel, value: c[measure], note: plural(c.campaigns, "campaign") }))} /></Section>
      </div>
      <Section flush title="Campaigns"><DataTable caption="Campaigns" rows={s.campaigns as R[]} rowKey={(r) => r.id} pageSize={15} columns={[{ key: "name", label: "Campaign", render: (r) => <div className="min-w-52"><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.channel}, {dayShort(r.start_date)} to {day(r.end_date)}</span></div> }, { key: "status", label: "Status", render: (r) => <Status value={r.status} /> }, { key: "reach", label: "Reach", numeric: true, render: (r) => number(r.reach) }, { key: "engagement_rate", label: "Engagement", numeric: true, render: (r) => percent(r.engagement_rate, 1) }, { key: "conversion_rate", label: "Conversion", numeric: true, render: (r) => percent(r.conversion_rate, 1) }, { key: "registrations", label: "Registrations", numeric: true, render: (r) => `${number(r.registrations)} of ${r.target_registrations ? number(r.target_registrations) : "no target"}` }, { key: "enrollments", label: "Enrollments", numeric: true }, { key: "cost_per_registration", label: "Cost per registration", numeric: true, render: (r) => r.cost_per_registration == null ? <span className="text-muted">Not available</span> : `$${r.cost_per_registration.toFixed(2)}` }]} /></Section>
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection title="Website registrations" table={{ head: ["Month", "Sessions", "Registrations", "Conversion"], rows: s.website.map((w: R) => [month(w.month), number(w.sessions), number(w.registrations), percent(w.conversion, 1)]) }}><TrendChart label="Website registrations by month" data={s.website} x="month" tick={month} format={(v) => number(v)} series={[{ key: "registrations", label: "Registrations" }]} /></ChartSection>
        <Section title="Engagement by content type" note="Engagements per person reached on published posts"><BarRows label="Engagement by content type" format={(v) => percent(v, 1)} items={s.content.map((c: R) => ({ name: c.type, value: c.engagement_rate ?? 0, note: plural(c.posts, "post") }))} /></Section>
      </div>
      <Section flush title="Content calendar" note="Two weeks back and everything ahead"><DataTable caption="Content calendar" rows={s.calendar as R[]} rowKey={(r) => r.id} pageSize={12} empty="Nothing planned" columns={[{ key: "publish_date", label: "Date", render: (r) => <span className="num">{day(r.publish_date)}</span> }, { key: "title", label: "Post" }, { key: "channel", label: "Channel" }, { key: "content_type", label: "Type" }, { key: "status", label: "Status", render: (r) => <Status value={r.status} /> }]} /></Section>
    </div>
  );
}

/** Same formulas as finance.property_measures on the server. */
export function propertyReturn(d: { acquisition_cost: number; renovation_cost: number; annual_rent: number; vacancy_rate: number; annual_operating_expenses: number; expected_sale_value: number | null; holding_years: number }) {
  const total = d.acquisition_cost + d.renovation_cost, noi = d.annual_rent * (1 - d.vacancy_rate) - d.annual_operating_expenses;
  const gain = d.expected_sale_value === null ? null : noi * d.holding_years + d.expected_sale_value - total;
  return { total, noi, yield_on_cost: total ? (noi / total) * 100 : null, cap_rate: d.acquisition_cost ? (noi / d.acquisition_cost) * 100 : null, total_roi: gain === null || !total ? null : (gain / total) * 100 };
}

function RealEstate({ s }: { s: R }) {
  const open = (s.deals as R[]).filter((d) => !["Closed", "Rejected"].includes(d.stage)), [id, setId] = useState<number>(open[0]?.id ?? 0), deal = open.find((d) => d.id === id);
  const [t, setT] = useState({ rent: 0, renovation: 0, vacancy: 0 });
  if (!s.deals.length) return <Section><Empty title="No property opportunities to show">Add one below, or import a list.</Empty></Section>;
  const now = deal && propertyReturn(deal as any), test = deal && propertyReturn({ ...(deal as any), annual_rent: deal.annual_rent * (1 + t.rent / 100), renovation_cost: deal.renovation_cost * (1 + t.renovation / 100), vacancy_rate: Math.min(1, deal.vacancy_rate + t.vacancy / 100) });
  return (
    <div className="space-y-6">
      <Finding f={s.finding} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Section title="Pipeline" note={`${plural(open.length, "open opportunity", "open opportunities")}`}><BarRows label="Pipeline value by stage" format={(v) => moneyShort(v)} items={s.pipeline.map((p: R) => ({ name: p.stage, value: p.value, note: plural(p.count, "property", "properties") }))} /></Section>
        <Section title="Yield on cost, open opportunities" note="Net operating income a year against total investment"><BarRows label="Yield on cost" format={(v) => percent(v, 1)} items={[...open].filter((d) => d.yield_on_cost !== null).sort((a, b) => b.yield_on_cost - a.yield_on_cost).slice(0, 8).map((d) => ({ name: d.name, value: d.yield_on_cost, note: money(d.total_investment) }))} /></Section>
      </div>
      {deal && now && test && <Section title="Test the assumptions of one deal" note="Changes here are not saved" actions={<Select aria-label="Property" className="h-8 w-56 text-[13px]" value={id} onChange={(e) => { setId(Number(e.target.value)); setT({ rent: 0, renovation: 0, vacancy: 0 }); }}>{open.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}>
        <div className="grid gap-8 lg:grid-cols-2">
          <div className="space-y-5"><Slider label="Rent" min={-30} max={30} value={t.rent} format={(v) => `${v > 0 ? "+" : ""}${v}%`} onChange={(v) => setT({ ...t, rent: v })} /><Slider label="Renovation cost" min={-30} max={60} step={5} value={t.renovation} format={(v) => `${v > 0 ? "+" : ""}${v}%`} onChange={(v) => setT({ ...t, renovation: v })} /><Slider label="Extra vacancy" min={0} max={25} value={t.vacancy} format={(v) => `${v} points`} onChange={(v) => setT({ ...t, vacancy: v })} /></div>
          <DataTable caption="Deal test" rowKey={(r) => r[0]} rows={[["Total investment", money(now.total), money(test.total)], ["Net operating income a year", money(now.noi), money(test.noi)], ["Yield on cost", percent(now.yield_on_cost, 1), percent(test.yield_on_cost, 1)], ["Capitalization rate", percent(now.cap_rate, 1), percent(test.cap_rate, 1)], [`Total return over ${deal.holding_years} years`, percent(now.total_roi, 1), percent(test.total_roi, 1)]]} columns={[{ key: "0", label: "Measure", sortable: false }, { key: "1", label: "Recorded", numeric: true, sortable: false }, { key: "2", label: "Tested", numeric: true, sortable: false, className: "font-medium" }]} />
        </div><p className="mt-3 text-xs text-muted">{deal.assumptions || "No assumptions recorded for this deal."}</p></Section>}
      <Section flush title="Property comparison" note="Returns are projections from recorded assumptions, not results"><DataTable caption="Property comparison" rows={s.deals as R[]} rowKey={(r) => r.id} sort="" pageSize={20} columns={[{ key: "name", label: "Property", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.property_type}, {r.location}</span></> }, { key: "stage", label: "Stage", render: (r) => <Badge>{r.stage}</Badge> }, { key: "total_investment", label: "Investment", numeric: true, render: (r) => money(r.total_investment) }, { key: "noi", label: "Net income a year", numeric: true, render: (r) => money(r.noi) }, { key: "cap_rate", label: "Cap rate", numeric: true, render: (r) => percent(r.cap_rate, 1) }, { key: "yield_on_cost", label: "Yield on cost", numeric: true, render: (r) => percent(r.yield_on_cost, 1) }, { key: "annualized_roi", label: "Return a year", numeric: true, render: (r) => percent(r.annualized_roi, 1) }]} /></Section>
    </div>
  );
}

function Community({ s }: { s: R }) {
  const series = [{ key: "beneficiaries", label: "Reached" }, { key: "target", label: "Target", color: SERIES[1] }];
  return (
    <div className="space-y-6">
      <Figures items={[{ label: "Events held", value: number(s.events_held) }, { label: "People reached", value: number(s.beneficiaries), note: s.target_achievement === null ? undefined : `${percent(s.target_achievement)} of target` }, { label: "Volunteer hours", value: number(s.volunteer_hours) }, { label: "Active partners", value: number(s.partners.Active ?? 0) }]} />
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection title="People reached by quarter" note="Attendance counts. One person can attend several events." legend={series} table={{ head: ["Quarter", "Reached", "Target", "Volunteer hours"], rows: s.quarters.map((q: R) => [q.quarter, number(q.beneficiaries), number(q.target), number(q.volunteer_hours)]) }}>{s.quarters.length ? <ColumnChart label="People reached by quarter" data={s.quarters} x="quarter" tick={(v) => v.replace("20", "")} series={series} format={(v) => number(v)} /> : <Empty title="No events yet" />}</ChartSection>
        <Section flush title="Upcoming events"><DataTable caption="Upcoming events" rows={s.upcoming as R[]} rowKey={(r) => r.id} empty="Nothing planned" columns={[{ key: "name", label: "Event" }, { key: "event_date", label: "Date", render: (r) => <span className="num">{day(r.event_date)}</span> }, { key: "target_beneficiaries", label: "Target", numeric: true }]} /></Section>
      </div>
    </div>
  );
}

const Energy = ({ s }: { s: R }) => (
  <div className="space-y-6"><Finding f={s.finding} />
    <Section flush title="Research opportunities" note="Simple payback. Estimates come from the recorded research and are not results."><DataTable caption="Research opportunities" rows={s.opportunities as R[]} rowKey={(r) => r.id} empty="No research yet" columns={[{ key: "name", label: "Opportunity", render: (r) => <div className="min-w-56"><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.findings}</span></div> }, { key: "technology", label: "Technology" }, { key: "stage", label: "Stage", render: (r) => <Badge>{r.stage}</Badge> }, { key: "feasibility", label: "Feasibility", numeric: true, render: (r) => r.feasibility === null ? "Not rated" : `${r.feasibility} of 5` }, { key: "implementation_cost", label: "Cost", numeric: true, render: (r) => money(r.implementation_cost) }, { key: "annual_savings", label: "Savings a year", numeric: true, render: (r) => money(r.annual_savings) }, { key: "payback_years", label: "Payback", numeric: true, render: (r) => r.payback_years === null ? "Not available" : `${r.payback_years.toFixed(1)} years` }]} /></Section></div>
);

const Digital = ({ s }: { s: R }) => (
  <div className="space-y-6">
    <Figures items={[{ label: "Pages reviewed on time", value: percent(s.current_share), note: `${s.overdue} of ${s.total} overdue` }, { label: "Broken links", value: number(s.broken_links), tone: s.broken_links ? "critical" : undefined }, { label: "Pages slower than 3 seconds", value: number(s.slow_pages) }, { label: "Open content requests", value: number(s.open_requests), note: s.average_turnaround_days === null ? undefined : `${number(s.average_turnaround_days, 1)} days average turnaround` }]} />
    <Section flush title="Pages to look at first" note="Overdue for review, with broken links or no owner"><DataTable caption="Website pages" rows={s.pages as R[]} rowKey={(r) => r.id} pageSize={15} columns={[{ key: "title", label: "Page", render: (r) => <><span className="font-medium">{r.title}</span><span className="block text-xs text-muted">{r.path}</span></> }, { key: "days_overdue", label: "Review", numeric: true, render: (r) => r.days_overdue > 0 ? <span className="text-critical">{r.days_overdue} days overdue</span> : "On time" }, { key: "broken_links", label: "Broken links", numeric: true }, { key: "load_seconds", label: "Load time", numeric: true, render: (r) => r.load_seconds === null ? "Not measured" : `${r.load_seconds} s` }, { key: "monthly_views", label: "Views a month", numeric: true, render: (r) => number(r.monthly_views) }, { key: "has_owner", label: "Owner", render: (r) => r.has_owner ? "Assigned" : <span className="text-critical">No owner</span> }]} /></Section>
  </div>
);

const Admin = ({ s }: { s: R }) => (
  <Figures items={[{ label: "Open items", value: number(s.open) }, { label: "Overdue", value: number(s.overdue), tone: s.overdue ? "critical" : undefined }, { label: "Due soon", value: number(s.due_soon) }, { label: "Open meeting actions", value: number(s.open_actions), href: "/tasks" }]} />
);

const VIEWS: Record<string, (p: { s: R }) => React.ReactNode> = { YOUTH: Youth, MARKETING: Marketing, REALESTATE: RealEstate, COMMUNITY: Community, ENERGY: Energy, DIGITAL: Digital, ADMIN: Admin };
export function DepartmentSpecial({ code, special }: { code: string; special: R | null }) {
  const View = VIEWS[code];
  return special && !special.restricted && View ? <View s={special} /> : <Section><Empty title="This information is restricted for your role" /></Section>;
}
