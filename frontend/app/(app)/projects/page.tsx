"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Plus } from "lucide-react";
import { AreaPicker } from "@/components/focus";
import { STATUSES } from "@/components/overview-filters";
import { Board, Calendar, Timeline } from "@/components/portfolio-views";
import { IntakeDialog } from "@/components/project-form";
import { SavedViews } from "@/components/saved-views";
import { type Column, DataTable } from "@/components/table";
import { Button, Input, Select } from "@/components/ui/controls";
import { Health, Load, PageHeader, Progress, Section, Status } from "@/components/ui/layout";
import { Filters } from "@/components/ui/simple";
import { Tabs, Tip } from "@/components/ui/overlays";
import { day, money, number, percent, plural } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useLookup, useMe, useTitle, useUrlState } from "@/lib/hooks";
import { FLAGS, filterProjects, RUNNING } from "@/lib/projects";
import type { ProjectRow } from "@/lib/types";


export default function Projects() {
  useTitle("Project Portfolio");
  const url = useUrlState(), router = useRouter(), me = useMe();
  const q = useApi<ProjectRow[]>("/projects"), departments = useLookup("departments"), owners = useLookup("employees");
  const view = url.get("view") || "table";
  const [adding, setAdding] = useState(url.get("new") === "1");
  const f = url.all, search = url.get("search");
  const focus = useFocus(), area = url.get("area"), own = useApi<{ projects: { id: number }[] }>(focus.view === "own" ? "/my-workspace" : null), mine = own.data && new Set(own.data.projects.map((p) => p.id));
  const rows = useMemo(() => filterProjects(q.data ?? [], f).filter((r) => { if (!focus.on) return true; if (focus.view === "own" && !mine?.has(r.id)) return false; const a = focus.area(r.department_id, r.name); return area ? a === area : a !== null; }), [q.data, JSON.stringify(f), focus, area, own.data]);
  const finance = me.data?.finance_scope !== "none";
  const columns: Column<ProjectRow>[] = [
    { key: "name", label: "Project", render: (r) => <div className="min-w-52"><Link href={`/projects/${r.id}`} className="font-medium hover:text-brand hover:underline">{r.name}</Link><span className="block text-xs text-muted">{r.code}, {r.department}</span></div> },
    { key: "status", label: "Status", render: (r) => <Status value={r.status} /> },
    { key: "health", label: "Health", render: (r) => !RUNNING.includes(r.status) ? <span className="text-muted">Not running</span> : r.flags.length ? <Tip text={r.flags.map((x) => x.text).join(". ")}><button type="button" className="cursor-help"><Health value={r.health} /></button></Tip> : <Health value={r.health} /> },
    { key: "owner", label: "Owner", detail: true, render: (r) => r.owner ?? <span className="text-critical">No owner</span> },
    { key: "progress", label: "Progress", render: (r) => <Progress value={r.progress} planned={r.status === "Active" ? r.planned_progress : null} label={`Progress of ${r.name}`} /> },
    { key: "target_date", label: "Target", render: (r) => <span className="num whitespace-nowrap">{day(r.target_date)}</span> },
    { key: "score", label: "Priority", detail: true, numeric: true, render: (r) => r.score === null ? <span className="text-muted">Not scored</span> : number(r.score) },
    ...(finance ? [{ key: "approved_budget", label: "Budget", detail: true, numeric: true, render: (r: ProjectRow) => r.finance_visible ? (r.approved_budget === null ? <span className="text-muted">Not set</span> : money(r.approved_budget)) : <span className="text-muted">Restricted</span> }, { key: "budget_utilization", label: "Used", detail: true, numeric: true, render: (r: ProjectRow) => r.budget_utilization === null ? "" : <span className={r.budget_utilization > 100 ? "text-critical" : ""}>{percent(r.budget_utilization)}</span> }] : []),
  ];
  const today = me.data?.today ?? "";
  const active = ["status", "department", "owner", "health", "flag", "from", "to", "search"].filter((k) => f[k]);
  return (
    <>
      <PageHeader title="Project Portfolio" description={q.data ? focus.view === "own" ? "The projects you work on" : `${plural(rows.length, "project")} shown of ${q.data.length}` : undefined} actions={<><SavedViews page="projects" current={f} apply={(x) => router.replace(`/projects?${new URLSearchParams(x)}`)} />{me.data?.permissions.includes("projects.write") && <Button onClick={() => setAdding(true)}><Plus />Propose project</Button>}</>} />
      {focus.on && <AreaPicker value={area} onChange={(v) => url.set({ area: v })} />}
      <Filters active={active.length > 0}><div className="no-print mb-4 flex flex-wrap items-center gap-2">
        <Input type="search" aria-label="Search projects" placeholder="Search name, code, owner" className="h-8 w-full text-[13px] sm:w-60" value={search} onChange={(e) => url.set({ search: e.target.value })} />
        <Select aria-label="Status" className="h-8 w-40 text-[13px]" value={f.status ?? ""} onChange={(e) => url.set({ status: e.target.value })}><option value="">All but archived</option><option value="all">All statuses</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</Select>
        <Select aria-label="Department" className="h-8 w-44 text-[13px]" value={f.department ?? ""} onChange={(e) => url.set({ department: e.target.value })}><option value="">All departments</option>{departments.data?.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select>
        <Select aria-label="Owner" className="h-8 w-40 text-[13px]" value={f.owner ?? ""} onChange={(e) => url.set({ owner: e.target.value })}><option value="">All owners</option>{owners.data?.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select>
        <Select aria-label="Health" className="h-8 w-36 text-[13px]" value={f.health ?? ""} onChange={(e) => url.set({ health: e.target.value })}><option value="">Any health</option>{["On track", "Needs attention", "At risk", "On Hold"].map((h) => <option key={h}>{h}</option>)}</Select>
        <Select aria-label="Issue" className="h-8 w-44 text-[13px]" value={f.flag ?? ""} onChange={(e) => url.set({ flag: e.target.value })}><option value="">Any issue</option>{Object.entries(FLAGS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        {(f.from || f.to) && <span className="text-[13px] text-muted">Completed {day(f.from)} to {day(f.to)}</span>}
        {active.length > 0 && <Button size="sm" variant="ghost" onClick={() => url.set(Object.fromEntries(active.map((k) => [k, null])))}>Clear filters</Button>}
      </div></Filters>
      <Section flush>
        <div className="px-5 pt-3"><Tabs label="Layout" value={view} onChange={(v) => url.set({ view: v === "table" ? null : v })} items={[{ key: "table", label: "Table" }, { key: "board", label: "Board" }, { key: "timeline", label: "Timeline" }, { key: "calendar", label: "Calendar" }]} /></div>
        <Load q={focus.ready && (focus.view !== "own" || !own.isPending) ? q : { ...q, data: undefined, error: null }}>{() => view === "board" ? <Board rows={rows} /> : view === "timeline" ? <Timeline rows={rows} today={today} /> : view === "calendar" ? (
          <Calendar today={today} items={rows.flatMap((r) => [...(r.start_date ? [{ id: `s${r.id}`, date: r.start_date, title: `Starts: ${r.name}`, href: `/projects/${r.id}`, tone: "muted" as const }] : []), ...(r.target_date ? [{ id: `t${r.id}`, date: r.target_date, title: `Due: ${r.name}`, href: `/projects/${r.id}`, tone: r.flags.some((x) => x.key === "overdue") ? "critical" as const : undefined }] : [])])} />
        ) : <DataTable caption="Projects" columns={columns} rows={rows} rowKey={(r) => r.id} sort={url.get("sort")} onSort={(s) => url.set({ sort: s })} onRow={(r) => router.push(`/projects/${r.id}`)} empty="No projects match these filters" emptyText="Clear a filter or change the search." />}</Load>
      </Section>
      <IntakeDialog open={adding} onClose={() => setAdding(false)} />
    </>
  );
}
