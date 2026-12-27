"use client";
import { useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { AreaPicker } from "@/components/focus";
import { Calendar } from "@/components/portfolio-views";
import { SavedViews } from "@/components/saved-views";
import { DataTable } from "@/components/table";
import { TASK_STATUS, TaskSheet, TaskTable } from "@/components/tasks";
import { Button, Checkbox, Input, Select } from "@/components/ui/controls";
import { Badge, Load, PageHeader, Section } from "@/components/ui/layout";
import { Filters } from "@/components/ui/simple";
import { Tabs } from "@/components/ui/overlays";
import { day } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useLookup, useMe, useTitle, useUrlState } from "@/lib/hooks";
import type { ProjectRow, Row, Task } from "@/lib/types";

export default function Tasks() {
  useTitle("Tasks & Milestones");
  const url = useUrlState(), me = useMe().data;
  const view = url.get("view") || "list";
  const focus = useFocus(), area = url.get("area"), wanted = (departmentId: number, project: string) => { if (!focus.on) return true; const a = focus.area(departmentId, project); return area ? a === area : a !== null; };
  const [draft, setDraft] = useState<any>(null);
  const departments = useLookup("departments"), people = useLookup("employees"), projects = useLookup("projects");
  const params = { status: url.get("status") || "open", department_id: url.get("department"), assignee_id: url.get("assignee") || (focus.view === "own" ? me?.employee_id : undefined), project_id: url.get("project"), search: url.get("search"), overdue: url.get("overdue") === "1" || undefined, limit: 1000 };
  const q = useApi<{ items: Task[]; total: number }>(view === "milestones" ? null : "/tasks", { ...params, status: params.status === "all" ? "" : params.status });
  // Open tasks of a finished or cancelled project are left to the full view.
  const rows = useApi<ProjectRow[]>(focus.on ? "/projects" : null), ended = new Set(rows.data?.filter((p) => ["Completed", "Cancelled", "Archived"].includes(p.status)).map((p) => p.id));
  const shownTasks = (q.data?.items ?? []).filter((t) => wanted(t.department_id, t.project) && (!focus.on || !!params.project_id || !ended.has(t.project_id)));
  const milestones = useApi<{ items: Row[] }>(view === "list" ? null : "/records/milestones");
  const allowed = new Set(projects.data?.map((p) => p.id));
  const shownMilestones = (milestones.data?.items ?? []).filter((x) => allowed.has(x.project_id) && (!params.project_id || String(x.project_id) === params.project_id) && (params.status === "all" || params.status === "Done" ? true : !x.completed_date));
  const pick = (k: string, label: string, items: { id: number; label: string }[] | undefined, all: string) => <Select aria-label={label} className="h-8 w-44 text-[13px]" value={url.get(k)} onChange={(e) => url.set({ [k]: e.target.value })}><option value="">{all}</option>{items?.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}</Select>;
  return (
    <>
      <PageHeader title="Tasks & Milestones" description={q.data && view !== "milestones" ? `${q.data.total.toLocaleString()} tasks, ${q.data.items.filter((t) => t.overdue).length} overdue` : undefined} actions={<><SavedViews page="tasks" current={url.all} apply={(f) => url.set({ ...Object.fromEntries(Object.keys(url.all).map((k) => [k, null])), ...f })} />{me?.permissions.includes("tasks.write") && <Button onClick={() => setDraft({})}><Plus />Add task</Button>}</>} />
      {focus.on && <AreaPicker value={area} onChange={(v) => url.set({ area: v })} />}
      <Filters active={["search", "status", "project", "department", "assignee", "overdue"].some((k) => !!url.get(k))}><div className="no-print mb-4 flex flex-wrap items-center gap-2">
        <Input type="search" aria-label="Search tasks" placeholder="Search tasks" className="h-8 w-full text-[13px] sm:w-56" value={url.get("search")} onChange={(e) => url.set({ search: e.target.value })} />
        <Select aria-label="Status" className="h-8 w-36 text-[13px]" value={params.status} onChange={(e) => url.set({ status: e.target.value === "open" ? null : e.target.value })}><option value="open">Open</option><option value="all">All</option>{TASK_STATUS.map((s) => <option key={s}>{s}</option>)}</Select>
        {pick("project", "Project", projects.data, "All projects")}{pick("department", "Department", departments.data, "All departments")}{pick("assignee", "Assigned to", people.data, "Everyone")}
        <Checkbox label="Overdue only" checked={url.get("overdue") === "1"} onCheckedChange={(c) => url.set({ overdue: c ? 1 : null })} />
      </div></Filters>
      <Section flush>
        <div className="px-5 pt-3"><Tabs label="Layout" value={view} onChange={(v) => url.set({ view: v === "list" ? null : v })} items={[{ key: "list", label: "Tasks" }, { key: "milestones", label: "Milestones" }, { key: "calendar", label: "Calendar" }]} /></div>
        {view === "list" && <Load q={focus.on && rows.isPending ? { ...q, data: undefined, error: null } : q}>{() => <TaskTable rows={shownTasks} onOpen={(id) => url.set({ open: id })} sort={url.get("sort")} onSort={(s) => url.set({ sort: s })} />}</Load>}
        {view === "milestones" && <Load q={milestones}>{() => <DataTable caption="Milestones" rows={shownMilestones} rowKey={(r) => r.id} empty="No milestones match" columns={[
          { key: "name", label: "Milestone", render: (r) => <span className="font-medium">{r.name}{r.is_critical && <Badge tone="warning" className="ml-2">Critical</Badge>}</span> },
          { key: "project_id", label: "Project", value: (r) => r._labels.project_id, render: (r) => <Link className="hover:underline" href={`/projects/${r.project_id}?tab=tasks`}>{r._labels.project_id}</Link> },
          { key: "due_date", label: "Due", render: (r) => <span className={`num ${!r.completed_date && me && r.due_date < me.today ? "font-medium text-critical" : ""}`}>{day(r.due_date)}</span> },
          { key: "completed_date", label: "Completed", render: (r) => r.completed_date ? <span className="num">{day(r.completed_date)}</span> : <span className="text-muted">Open</span> },
        ]} />}</Load>}
        {view === "calendar" && <Load q={q}>{() => <Calendar today={me?.today ?? ""} items={[...shownTasks.filter((t) => t.due_date).map((t) => ({ id: `t${t.id}`, date: t.due_date!, title: t.title, href: `/tasks?view=calendar&open=${t.id}`, tone: t.overdue ? "critical" as const : undefined })), ...shownMilestones.map((x) => ({ id: `m${x.id}`, date: x.due_date as string, title: `Milestone: ${x.name}`, href: `/projects/${x.project_id}?tab=tasks`, tone: "muted" as const }))]} />}</Load>}
      </Section>
      <TaskSheet openId={url.get("open") ? Number(url.get("open")) : null} draft={draft} onDraft={setDraft} onOpen={(id) => url.set({ open: id })} onClose={() => url.set({ open: null })} />
    </>
  );
}
