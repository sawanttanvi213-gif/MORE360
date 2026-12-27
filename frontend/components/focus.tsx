"use client";
import Link from "next/link";
import { AREAS, COMING_SOON, type AreaKey, useFocus } from "@/lib/focus";
import { day, moneyShort, number, percent, plural } from "@/lib/format";
import { useApi, useMe } from "@/lib/hooks";
import { RUNNING, UNDER_WAY } from "@/lib/projects";
import type { Insight, ProjectRow } from "@/lib/types";
import { cn } from "@/lib/utils";
import { setView } from "@/lib/view";
import { InsightList, type PendingDecision, PendingDecisions } from "./decisions";
import { TripRatings } from "./program-content";
import { Button } from "./ui/controls";
import { Empty, Figures, Health, Load, Progress, Section } from "./ui/layout";

function Choices({ label, items, value, onChange }: { label: string; items: { key: string; label: string }[]; value: string; onChange: (v: string) => void }) {
  return (
    <div role="group" aria-label={label} className="no-print flex flex-wrap gap-2">
      {items.map((i) => <button key={i.key} type="button" aria-pressed={value === i.key} onClick={() => onChange(i.key)} className={cn("rounded-[5px] border px-3 py-1.5 text-[13.5px]", value === i.key ? "border-brand bg-brand-soft font-medium text-brand" : "bg-paper hover:border-line-strong hover:bg-cloud")}>{i.label}</button>)}
    </div>
  );
}

export function AreaPicker({ value, onChange }: { value: string; onChange: (v: string | null) => void }) {
  const { areas } = useFocus();
  return areas.length < 2 ? null : <div className="mb-4"><Choices label="Area" value={value} onChange={(v) => onChange(v || null)} items={[{ key: "", label: areas.length === 2 ? "Both" : "All three" }, ...areas.map((a) => ({ key: a.key, label: a.name }))]} /></div>;
}

export function TeamPicker({ value, onChange, all }: { value: string; onChange: (id: string) => void; /** Offers every team together. */ all?: boolean }) {
  const { teams } = useFocus();
  return <div className="mb-6"><Choices label="Team" value={value} onChange={onChange} items={[...(all ? [{ key: "", label: "All teams" }] : []), ...teams.map((t) => ({ key: String(t.id), label: t.name }))]} /><p className="mt-2 text-[13px] text-muted">Marketing and MOREtv share one team and one budget, so they are shown together here.</p></div>;
}

const needsHelp = (p: ProjectRow) => p.health === "At risk" || p.health === "Needs attention";

function AreaCard({ area, rows }: { area: (typeof AREAS)[number]; rows: ProjectRow[] }) {
  const running = rows.filter((r) => RUNNING.includes(r.status)).sort((a, b) => Number(needsHelp(b)) - Number(needsHelp(a)) || (a.target_date ?? "9").localeCompare(b.target_date ?? "9")), help = running.filter(needsHelp).length, moving = running.filter((r) => UNDER_WAY.includes(r.status)).length, held = running.length - moving;
  return (
    <section aria-label={area.name} className="flex flex-col rounded-md border bg-paper">
      <div className="px-5 pt-4 pb-3"><h2 className="text-lg font-semibold">{area.name}</h2><p className="text-[13px] text-muted">{running.length ? <>{plural(moving, "project")} under way{held > 0 && `, ${held} on hold`}. {help ? <span className="font-medium text-critical">{help} {help === 1 ? "needs" : "need"} help.</span> : "Nothing needs help."}</> : "No project under way."}</p></div>
      <ul className="flex-1 divide-y border-t">{running.slice(0, 3).map((p) => (
        <li key={p.id}><Link href={`/projects/${p.id}`} className="block px-5 py-3 hover:bg-cloud"><span className="block font-medium">{p.name}</span><span className="mt-1.5 flex flex-wrap items-center justify-between gap-2"><Progress value={p.progress} label={`Progress of ${p.name}`} /><Health value={p.health} /></span><span className="mt-1 block text-[13px] text-muted">{p.status === "On Hold" ? "On hold. Planned for" : "Due"} {day(p.target_date)}</span></Link></li>))}</ul>
      {"more" in area && <Link href={area.more.href} className="border-t px-5 py-3 text-[13.5px] text-brand hover:bg-cloud">{area.more.label}</Link>}
      <Link href={`/projects?area=${area.key}`} className="border-t px-5 py-3 text-[13.5px] text-brand hover:bg-cloud">See all {area.name} projects</Link>
    </section>
  );
}

/** Money and approvals for whoever leads all areas, or the team's own money and time for a department manager. */
function Glance({ rows, waiting }: { rows: ProjectRow[]; waiting: number }) {
  const { teams, view } = useFocus(), me = useMe().data, lead = view === "lead", money = me?.finance_scope !== "none", own = lead || !teams[0] ? null : teams[0].id;
  const f = useApi<{ totals: Record<string, any> }>(money ? "/finance" : null, { department_id: own }), c = useApi<{ summary: Record<string, any> }>("/resources/capacity", { weeks: 6, department_id: own });
  const running = rows.filter((r) => RUNNING.includes(r.status)), help = running.filter(needsHelp).length, moving = running.filter((r) => UNDER_WAY.includes(r.status)).length, held = running.length - moving, t = f.data?.totals, wait = "Loading";
  return <Figures items={[
    { label: "Projects under way", value: number(moving), note: [help ? `${help} ${help === 1 ? "needs" : "need"} help` : "Nothing needs help", held ? `${held} on hold` : ""].filter(Boolean).join(", "), href: "/projects" },
    ...(money ? [{ label: lead ? "Money spent, all areas" : "Your team's money spent", value: t ? moneyShort(t.actual_cost) : wait, note: t && `of ${moneyShort(t.approved_budget)} approved`, href: "/finance" }] : []),
    { label: lead ? "Everyone's time booked" : "Your team's time booked", value: c.data ? percent(c.data.summary.utilization) : wait, note: "Next 6 weeks", href: "/resources" },
    ...(lead ? [{ label: "Waiting for your answer", value: number(waiting), note: waiting ? "Listed below" : "Nothing to approve"}] : []),
  ]} />;
}

/** The first page of the simple view: the areas this person works on, what is urgent, and what waits for an answer. */
export function FocusOverview({ decisions }: { decisions: PendingDecision[] }) {
  const me = useMe().data, focus = useFocus(), projects = useApi<ProjectRow[]>("/projects");
  const [first, second] = focus.teams, a = useApi<{ insights: Insight[] }>(first ? `/departments/${first.code.toLowerCase()}` : null), b = useApi<{ insights: Insight[] }>(second ? `/departments/${second.code.toLowerCase()}` : null);
  return (
    <Load q={projects}>{(all) => {
      const rows = all.filter((p) => focus.area(p.department_id, p.name)), ids = new Set(rows.map((p) => p.id)), seen = new Set<string>(), order = ["critical", "warning", "info"];
      const urgent = [...(a.data?.insights ?? []), ...(b.data?.insights ?? [])].filter((i) => (!i.project_ids.length || i.project_ids.some((x) => ids.has(x))) && !seen.has(i.title) && seen.add(i.title)).sort((x, y) => order.indexOf(x.severity) - order.indexOf(y.severity));
      const waiting = decisions.filter((d) => d.project_id !== null && ids.has(d.project_id));
      const trips = focus.view === "team" && focus.areas.some((x) => x.key === "youth"), closed = me?.workspace.more_departments === false;
      return (
        <div className="space-y-6">
          {closed && <Glance rows={rows} waiting={waiting.length} />}
          <div className={cn("grid gap-5", focus.areas.length === 3 ? "lg:grid-cols-3" : focus.areas.length === 2 && "lg:grid-cols-2")}>{focus.areas.map((area) => <AreaCard key={area.key} area={area} rows={rows.filter((p) => focus.area(p.department_id, p.name) === (area.key as AreaKey))} />)}</div>
          <Section flush title="Look at these first" note="The most urgent things, in order. Select one to see what to do.">
            <Load q={a}>{() => urgent.length ? <InsightList key={urgent.length} insights={urgent} /> : <Empty title="Nothing is urgent" />}</Load>
          </Section>
          {trips && <TripRatings />}
          {waiting.length > 0 && <Section flush title={focus.view === "lead" ? "Waiting for a yes or no" : "Waiting for the Executive Director"}><PendingDecisions items={waiting} /></Section>}
          {closed ? focus.view === "lead" && <Section title="Coming soon"><ul className="flex flex-wrap gap-2">{COMING_SOON.map((d) => <li key={d.code} className="rounded-[5px] border border-dashed px-3 py-1.5 text-[13.5px] text-muted">{d.name}</li>)}</ul></Section> : <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border bg-paper px-5 py-3"><p className="text-muted">The charts, the filters and the less common pages are in the full view.</p><Button size="sm" variant="outline" onClick={() => setView("full")}>Open full view</Button></div>}
        </div>
      );
    }}</Load>
  );
}
