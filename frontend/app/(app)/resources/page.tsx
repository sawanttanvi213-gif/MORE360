"use client";
import { useState } from "react";
import Link from "next/link";
import { BarRows, ChartSection, TrendChart } from "@/components/charts";
import { TeamPicker } from "@/components/focus";
import { RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Button, Select } from "@/components/ui/controls";
import { Badge, Empty, Facts, Figures, Load, Notice, PageHeader, Section } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { Dialog, Tabs, Tip } from "@/components/ui/overlays";
import { day, dayShort, hours, money, number, percent, plural } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useLookup, useMe, useTitle, useUrlState } from "@/lib/hooks";
import type { PersonLoad, WeekCell } from "@/lib/types";
import { useSimple } from "@/lib/view";

interface Capacity {
  weeks: string[]; people: PersonLoad[]; summary: { available: number; allocated: number; utilization: number | null; remaining: number; overallocated: number; people: number };
  departments: { department_id: number; department: string; available: number; allocated: number; utilization: number | null; people: number }[]; forecast: { week: string; available: number; allocated: number; utilization: number | null }[];
  conflicts: { employee_id: number; name: string; department: string; weeks_over: number; first_week: string; last_week: string; peak_utilization: number; excess_hours: number; projects: { project_id: number; name: string; hours_per_week: number }[] }[];
  under: { employee_id: number; name: string; department: string; utilization: number; free_per_week: number; skills: Record<string, number> }[]; limits: { over: number; under: number };
}

/** Load is a step scale in one hue. Over capacity switches to the warning color and always prints its number. */
function shade(c: WeekCell, over: number): { bg: string; fg: string } {
  if (c.available === 0) return { bg: "repeating-linear-gradient(45deg,#e9edf3,#e9edf3 4px,#f7f9fc 4px,#f7f9fc 8px)", fg: "#55617a" };
  const u = c.utilization ?? 0;
  if (u > over + 20) return { bg: "#ce1924", fg: "#fff" };
  if (u > over) return { bg: "#f3bbbe", fg: "#6b0d13" };
  if (u >= 85) return { bg: "#8ab6e3", fg: "#101d3b" };
  if (u >= 60) return { bg: "#bdd5f0", fg: "#101d3b" };
  if (u > 0) return { bg: "#e1ecf8", fg: "#101d3b" };
  return { bg: "#f7f9fc", fg: "#55617a" };
}

function Heatmap({ people, weeks, over, onPick }: { people: PersonLoad[]; weeks: string[]; over: number; onPick: (id: number) => void }) {
  if (!people.length) return <Empty title="No people to show">Add people in Data Management to see capacity.</Empty>;
  const groups = [...new Set(people.map((p) => p.department))];
  return (
    <>
      <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Weekly utilization by person">
        <table className="w-full min-w-[820px] border-separate border-spacing-[2px] px-4 text-[13px]">
          <caption className="sr-only">Weekly utilization by person</caption>
          <thead><tr><th scope="col" className="w-52 px-1 py-1.5 text-left font-medium text-muted">Person</th>{weeks.map((w) => <th key={w} scope="col" className="num py-1.5 text-center text-xs font-normal text-muted">{dayShort(w)}</th>)}<th scope="col" className="py-1.5 text-right text-xs font-normal text-muted">Average</th></tr></thead>
          {groups.map((g) => (
            <tbody key={g}>
              <tr><th scope="rowgroup" colSpan={weeks.length + 2} className="px-1 pt-3 pb-1 text-left text-xs font-medium text-muted">{g}</th></tr>
              {people.filter((p) => p.department === g).map((p) => (
                <tr key={p.employee_id}>
                  <th scope="row" className="px-1 text-left font-normal"><button type="button" onClick={() => onPick(p.employee_id)} className="truncate hover:underline">{p.name}</button></th>
                  {p.weeks.map((c) => { const s = shade(c, over); return <td key={c.week} className="p-0"><Tip text={c.available === 0 ? `${dayShort(c.week)}: on leave` : `${dayShort(c.week)}: ${number(c.allocated)} of ${number(c.available)} hours${c.leave ? `, ${number(c.leave)} hours leave` : ""}`}><button type="button" onClick={() => onPick(p.employee_id)} className="num h-8 w-full rounded-[3px] text-xs" style={{ background: s.bg, color: s.fg }}>{c.available === 0 ? "Leave" : `${Math.round(c.utilization ?? 0)}%`}</button></Tip></td>; })}
                  <td className={`num pr-1 text-right ${(p.utilization ?? 0) > over ? "font-medium text-critical" : ""}`}>{percent(p.utilization)}</td>
                </tr>))}
            </tbody>))}
        </table>
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 px-5 py-4 text-xs text-muted">{([["#e1ecf8", "Under 60%"], ["#bdd5f0", "60 to 84%"], ["#8ab6e3", `85 to ${over}%`], ["#f3bbbe", `Over ${over}%`], ["#ce1924", `Over ${over + 20}%`]] as const).map(([c, l]) => <li key={l} className="flex items-center gap-1.5"><span className="size-3 rounded-[2px]" style={{ background: c }} />{l}</li>)}</ul>
    </>
  );
}

function PersonSheet({ person, onClose }: { person: PersonLoad | undefined; onClose: () => void }) {
  return (
    <Dialog side open={!!person} onOpenChange={(o) => !o && onClose()} title={person?.name ?? ""} description={person && `${person.title}, ${person.department}`}>
      {person && <div className="space-y-6">
        <Facts items={[["Hours a week", hours(person.weekly_hours)], ["Employment", person.employment_type], ["Average utilization", percent(person.utilization)], ["Highest week", percent(person.peak_utilization)]]} />
        <div><h3 className="mb-2 font-medium">Allocation by project</h3>{person.projects.length ? <BarRows label="Hours a week by project" format={(v) => `${number(v, 1)} h a week`} items={[...person.projects].sort((a, b) => b.hours_per_week - a.hours_per_week).map((x) => ({ name: x.name, value: x.hours_per_week, href: `/projects/${x.project_id}?tab=team` }))} /> : <p className="text-muted">No planned work in this period.</p>}</div>
        <div><h3 className="mb-2 font-medium">Skills</h3><ul className="flex flex-wrap gap-1.5">{Object.entries(person.skills).map(([k, v]) => <li key={k}><Badge>{k}, level {v} of 5</Badge></li>)}</ul></div>
      </div>}
    </Dialog>
  );
}

export default function Resources() {
  useTitle("Teams & Resources");
  const simple = useSimple(), url = useUrlState(), me = useMe().data, tab = url.get("tab") || "capacity";
  const weeks = url.get("weeks") || "10", focus = useFocus(), choose = focus.on && me?.workspace.more_departments !== false; // A team this small is shown as a whole.
  const department = url.get("department") || (focus.on && (choose || focus.view !== "lead") ? String(focus.teams[0].id) : "");
  const q = useApi<Capacity>(focus.ready ? "/resources/capacity" : null, { weeks, department_id: department }), departments = useLookup("departments"), skills = useLookup("skills");
  const [skill, setSkill] = useState("");
  const found = useApi<{ employee_id: number; name: string; title: string; department: string; level?: number; matched_skills?: Record<string, number>; free_hours_per_week: number; utilization: number | null }[]>(skill ? "/resources/suggestions" : null, { skill });
  const people = useApi<any[]>(tab === "people" ? "/resources/people" : null);
  const pick = (id: number | null) => url.set({ employee: id });
  return (
    <>
      <PageHeader title="Teams & Resources" description="Planned hours against available hours, after leave" actions={<>
        {!focus.on && <Select aria-label="Department" className="h-9 w-48" value={department} onChange={(e) => url.set({ department: e.target.value })}><option value="">All departments</option>{departments.data?.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select>}
        <Select aria-label="Period" className="h-9 w-40" value={weeks} onChange={(e) => url.set({ weeks: e.target.value })}>{[6, 10, 13, 20].map((w) => <option key={w} value={w}>Next {w} weeks</option>)}</Select></>} />
      {choose && <TeamPicker value={department} onChange={(id) => url.set({ department: id })} />}
      <div className="mb-6"><Tabs label="Resource sections" value={tab} onChange={(v) => url.set({ tab: v === "capacity" ? null : v })} items={[{ key: "capacity", label: "Capacity" }, { key: "people", label: "People and skills" }, { key: "leave", label: "Planned leave", extra: true }]} /></div>
      {tab === "capacity" && <Load q={q}>{(d) => { const over = d.departments.filter((x) => (x.utilization ?? 0) > d.limits.over);
        const heatmap = <Section flush title="Weekly workload" note="Select a person to see their projects"><Heatmap people={d.people} weeks={d.weeks} over={d.limits.over} onPick={pick} /></Section>;
        const comparison = <Section title="Department comparison" note={`Average over ${d.weeks.length} weeks. The dark mark is 100%.`}><BarRows label="Utilization by department" format={(v) => percent(v)} reference={100} max={Math.max(130, ...d.departments.map((x) => x.utilization ?? 0))} items={d.departments.map((x) => ({ name: x.department, value: x.utilization ?? 0, note: `${number(x.allocated)} of ${number(x.available)} h`, tone: (x.utilization ?? 0) > d.limits.over ? "critical" as const : undefined }))} /></Section>;
        const forecast = <ChartSection title="Capacity forecast" note="Planned hours fall as projects end. New work has not been added." legend={[{ key: "allocated", label: "Planned" }, { key: "available", label: "Available", color: "#55617a", dashed: true }]} table={{ head: ["Week", "Available", "Planned", "Utilization"], rows: d.forecast.map((f) => [dayShort(f.week), number(f.available), number(f.allocated), percent(f.utilization)]) }}><TrendChart label="Planned and available hours by week" data={d.forecast} x="week" tick={dayShort} format={(v) => number(v)} series={[{ key: "allocated", label: "Planned" }, { key: "available", label: "Available", color: "#55617a", dashed: true }]} height={250} /></ChartSection>;
        const conflicts = <Section flush title={simple ? "People with too much work" : "Allocation conflicts"} note="People planned beyond their available hours">
            <DataTable caption="Allocation conflicts" rows={d.conflicts} rowKey={(r) => r.employee_id} empty="No conflicts in this period" columns={[
              { key: "name", label: "Person", render: (r) => <><button type="button" className="font-medium hover:underline" onClick={() => pick(r.employee_id)}>{r.name}</button><span className="block text-xs text-muted">{r.department}</span></> },
              { key: "weeks_over", label: "Weeks over", detail: true, numeric: true, render: (r) => <>{r.weeks_over}<span className="block text-xs text-muted">{dayShort(r.first_week)} to {dayShort(r.last_week)}</span></> }, { key: "peak_utilization", label: "Highest week", detail: true, numeric: true, render: (r) => percent(r.peak_utilization) }, { key: "excess_hours", label: "Hours over", numeric: true, render: (r) => number(r.excess_hours) },
              { key: "projects", label: "Projects", sortable: false, render: (r) => <span>{r.projects.map((p, i) => <span key={p.project_id}>{i > 0 && ", "}<Link className="hover:underline" href={`/projects/${p.project_id}?tab=team`}>{p.name}</Link> <span className="num text-muted">{number(p.hours_per_week)} h</span></span>)}</span> },
            ]} />
          </Section>;
        const free = <Section flush title="People with free time"><DataTable caption="People with free time" rows={d.under} rowKey={(r) => r.employee_id} empty="Everyone is well used" columns={[{ key: "name", label: "Person", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{Object.keys(r.skills).join(", ")}</span></> }, { key: "utilization", label: "Planned", numeric: true, render: (r) => percent(r.utilization) }, { key: "free_per_week", label: "Free a week", numeric: true, render: (r) => hours(r.free_per_week) }]} /></Section>;
        const find = <Section flush title="Find someone by skill" note="Suggestions rank skill level and free time. They are not assignments." actions={<Select aria-label="Skill" className="h-8 w-48 text-[13px]" value={skill} onChange={(e) => setSkill(e.target.value)}><option value="">Choose a skill</option>{skills.data?.map((s) => <option key={s.id}>{s.label}</option>)}</Select>}>
              {!skill ? <Empty title="Choose a skill to see who could help" /> : <Load q={found}>{(f) => <DataTable caption={`People with ${skill}`} rows={f} rowKey={(r) => r.employee_id} empty="Nobody with this skill has free time" emptyText="Consider moving work, changing dates or testing a part-time hire in the Scenario Planner." columns={[{ key: "name", label: "Person", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.title}, {r.department}</span></> }, { key: "level", label: "Level", numeric: true, sortable: false, render: (r) => `${r.matched_skills?.[skill] ?? ""} of 5` }, { key: "free_hours_per_week", label: "Free a week", numeric: true, render: (r) => hours(r.free_hours_per_week) }]} />}</Load>}
            </Section>;
        return (
        <div className="space-y-6">
          {over.length > 0 && <Notice tone="critical" title={`${over[0].department} is planned at ${percent(over[0].utilization)} of its available hours`} action={me?.permissions.includes("scenarios.write") && <Button asChild size="sm"><Link href="/scenarios">Test options in Scenario Planner</Link></Button>}>{number(over[0].allocated - over[0].available)} hours over {d.weeks.length} weeks need to move, be postponed or be covered by extra capacity.</Notice>}
          <Figures items={[{ label: "Available", plain: "Hours the team has", value: hours(d.summary.available), note: `${d.summary.people} people, ${d.weeks.length} weeks` }, { label: "Planned", plain: "Hours already booked", value: hours(d.summary.allocated), note: `${percent(d.summary.utilization)} of available` }, { label: "Over capacity", plain: "Hours too many", value: hours(d.summary.overallocated), note: `${plural(d.people.filter((p) => p.weeks.some((w) => w.overallocated > 0)).length, "person", "people")} in at least one week`, tone: d.summary.overallocated > 0 ? "critical" : undefined }, { label: "People with free time", value: number(d.under.length), note: `Below ${d.limits.under}% planned` }]} />
          {simple ? <>
            {conflicts}
            {focus.on ? free : <div className="grid gap-6 xl:grid-cols-2">{free}{comparison}</div>}
            <Detail label="Each person week by week, the coming months, and finding someone by skill">{heatmap}<div className="grid gap-6 xl:grid-cols-2">{forecast}{find}</div></Detail>
          </> : <>
            {heatmap}
            <div className="grid gap-6 xl:grid-cols-2">{comparison}{forecast}</div>
            {conflicts}
            <div className="grid gap-6 xl:grid-cols-2">{free}{find}</div>
          </>}
        </div>); }}</Load>}
      {tab === "people" && <Section flush title="People"><Load q={people}>{(rows) => <DataTable caption="People" rows={rows.filter((r) => !department || String(r.department_id) === department)} rowKey={(r) => r.id} onRow={(r) => pick(r.id)} columns={[
        { key: "name", label: "Person", render: (r) => <><button type="button" onClick={() => pick(r.id)} className="font-medium hover:underline">{r.name}</button><span className="block text-xs text-muted">{r.title}</span></> }, { key: "department", label: "Department" }, { key: "employment_type", label: "Employment" }, { key: "weekly_hours", label: "Hours a week", numeric: true },
        { key: "skills", label: "Skills", sortable: false, render: (r) => Object.entries(r.skills).map(([k, v]) => `${k} (${v})`).join(", ") }, ...(rows.some((r) => r.hourly_cost != null) ? [{ key: "hourly_cost", label: "Hourly cost", numeric: true, render: (r: any) => money(r.hourly_cost) }] : []), { key: "leave", label: "Next leave", sortable: false, render: (r) => r.leave.length ? `${dayShort(r.leave[0].start)} to ${day(r.leave[0].end)}` : <span className="text-muted">None planned</span> },
      ]} />}</Load></Section>}
      {tab === "leave" && <RecordManager resource="resource_availability" title="Planned leave" note="Leave lowers available hours in every capacity view and scenario." />}
      <PersonSheet person={q.data?.people.find((p) => String(p.employee_id) === url.get("employee"))} onClose={() => pick(null)} />
    </>
  );
}
