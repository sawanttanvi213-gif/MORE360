"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { day, dayShort, hours } from "@/lib/format";
import { useApi, useMe, useSave } from "@/lib/hooks";
import type { Task } from "@/lib/types";
import { cn } from "@/lib/utils";
import { ConfirmDialog, LookupSelect } from "./records";
import { type Column, DataTable } from "./table";
import { Button, Checkbox, Field, Input, Select, Textarea } from "./ui/controls";
import { Dialog } from "./ui/overlays";
import { Badge, Facts, Load, Status } from "./ui/layout";

export const TASK_STATUS = ["To Do", "In Progress", "Blocked", "Done"];
const PRIORITY = ["Low", "Medium", "High", "Critical"];
type Draft = Partial<Task> & { dep_ids?: number[] };

export function useTaskAccess() {
  const me = useMe().data;
  return (t: { department_id?: number; assignee_id?: number | null }) => {
    const manage = !!me && me.permissions.includes("tasks.write") && (me.scope === "all" || me.department_id === t.department_id);
    return { manage, own: manage || (!!me && me.employee_id !== null && me.employee_id === t.assignee_id && (me.permissions.includes("tasks.own") || me.permissions.includes("tasks.write"))) };
  };
}

export function TaskForm({ task, onDone }: { task: Draft; onDone: () => void }) {
  const [v, setV] = useState<Draft>({ status: "To Do", priority: "Medium", recurrence: "None", ...task, dep_ids: task.depends_on?.map((d) => d.id) ?? [] });
  const siblings = useApi<{ items: Task[] }>(v.project_id ? "/tasks" : null, { project_id: v.project_id, limit: 1000 });
  const set = (c: Draft) => setV((s) => ({ ...s, ...c }));
  const save = useSave(() => {
    const body = { project_id: v.project_id, title: v.title, description: v.description ?? "", parent_id: v.parent_id ?? null, meeting_id: v.meeting_id ?? null, assignee_id: v.assignee_id ?? null, status: v.status, priority: v.priority, start_date: v.start_date || null, due_date: v.due_date || null, estimated_hours: v.estimated_hours ?? null, recurrence: v.recurrence, blocker: v.blocker ?? "", link: v.link ?? "", depends_on: v.dep_ids };
    return v.id ? api.patch(`/tasks/${v.id}`, body) : api.post("/tasks", body);
  }, { success: "Task saved", done: onDone });
  const others = siblings.data?.items.filter((t) => t.id !== v.id) ?? [];
  const parents = others.filter((t) => t.parent_id === null);
  return (
    <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
      <Field label="Title" required className="sm:col-span-2"><Input required minLength={2} value={v.title ?? ""} onChange={(e) => set({ title: e.target.value })} /></Field>
      <Field label="Project" required><LookupSelect required table="projects" value={v.project_id} disabled={!!task.project_id && !task.id} onChange={(x) => set({ project_id: x ?? undefined, dep_ids: [], parent_id: null })} /></Field>
      <Field label="Assigned to"><LookupSelect table="employees" placeholder="Not assigned" value={v.assignee_id} onChange={(x) => set({ assignee_id: x })} /></Field>
      <Field label="Status"><Select value={v.status} onChange={(e) => set({ status: e.target.value })}>{TASK_STATUS.map((s) => <option key={s}>{s}</option>)}</Select></Field>
      <Field label="Priority"><Select value={v.priority} onChange={(e) => set({ priority: e.target.value })}>{PRIORITY.map((s) => <option key={s}>{s}</option>)}</Select></Field>
      <Field label="Start date"><Input type="date" value={v.start_date ?? ""} onChange={(e) => set({ start_date: e.target.value })} /></Field>
      <Field label="Due date"><Input type="date" value={v.due_date ?? ""} onChange={(e) => set({ due_date: e.target.value })} /></Field>
      <Field label="Estimated hours"><Input type="number" min={0} step="any" value={v.estimated_hours ?? ""} onChange={(e) => set({ estimated_hours: e.target.value === "" ? null : Number(e.target.value) })} /></Field>
      <Field label="Repeats"><Select value={v.recurrence} onChange={(e) => set({ recurrence: e.target.value })}>{["None", "Weekly", "Monthly", "Quarterly"].map((s) => <option key={s} value={s}>{s === "None" ? "Does not repeat" : s}</option>)}</Select></Field>
      {v.status === "Blocked" && <Field label="What is blocking it" required className="sm:col-span-2"><Input required value={v.blocker ?? ""} onChange={(e) => set({ blocker: e.target.value })} /></Field>}
      <Field label="Part of (parent task)" className="sm:col-span-2"><Select value={v.parent_id ?? ""} onChange={(e) => set({ parent_id: e.target.value ? Number(e.target.value) : null })}><option value="">None</option>{parents.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}</Select></Field>
      <fieldset className="sm:col-span-2"><legend className="mb-1 text-[13px] font-medium">Can only finish after</legend>
        {others.length === 0 ? <p className="text-[13px] text-muted">{v.project_id ? "No other tasks in this project." : "Choose a project first."}</p> : <div className="max-h-40 space-y-1.5 overflow-y-auto rounded-[5px] border p-3">{others.map((t) => <Checkbox key={t.id} label={<span>{t.title} <span className="text-muted">{dayShort(t.due_date)}</span></span>} checked={v.dep_ids!.includes(t.id)} onCheckedChange={(c) => set({ dep_ids: c ? [...v.dep_ids!, t.id] : v.dep_ids!.filter((x) => x !== t.id) })} />)}</div>}
      </fieldset>
      <Field label="Description" className="sm:col-span-2"><Textarea value={v.description ?? ""} onChange={(e) => set({ description: e.target.value })} /></Field>
      <Field label="Link" hint="A document or page that belongs to this task." className="sm:col-span-2"><Input type="url" placeholder="https://" value={v.link ?? ""} onChange={(e) => set({ link: e.target.value })} /></Field>
      {save.error && <p role="alert" className="text-[13px] text-critical sm:col-span-2">{save.error.message}</p>}
      <div className="flex justify-end gap-2 border-t pt-4 sm:col-span-2"><Button variant="outline" onClick={onDone}>Cancel</Button><Button type="submit" disabled={save.isPending}>Save task</Button></div>
    </form>
  );
}

function StatusControl({ task, disabled }: { task: Task; disabled: boolean }) {
  const [blocking, setBlocking] = useState(false), [reason, setReason] = useState("");
  const save = useSave<Record<string, any>, Task & { next_occurrence?: string | null }>((b) => api.patch(`/tasks/${task.id}`, b), { success: (r) => r.next_occurrence ? `Saved. The next one is due ${day(r.next_occurrence)}` : "Task updated", done: () => setBlocking(false) });
  if (disabled) return <Status value={task.status} />;
  return (
    <>
      <select aria-label={`Status of ${task.title}`} className="field h-8 w-32 text-[13px]" value={task.status} disabled={save.isPending} onChange={(e) => (e.target.value === "Blocked" ? setBlocking(true) : save.mutate({ status: e.target.value }))}>{TASK_STATUS.map((s) => <option key={s}>{s}</option>)}</select>
      <Dialog open={blocking} onOpenChange={setBlocking} title="What is blocking this task?"><form onSubmit={(e) => { e.preventDefault(); save.mutate({ status: "Blocked", blocker: reason }); }}><Field label="Blocker" required><Input required value={reason} onChange={(e) => setReason(e.target.value)} /></Field><div className="mt-5 flex justify-end"><Button type="submit">Mark as blocked</Button></div></form></Dialog>
    </>
  );
}

function TaskDetail({ task, onEdit, onOpen, onClose }: { task: Task; onEdit: (d: Draft) => void; onOpen: (id: number) => void; onClose: () => void }) {
  const me = useMe().data, access = useTaskAccess()(task);
  const comments = useApi<{ id: number; author: string; body: string; date: string }[]>(`/tasks/${task.id}/comments`);
  const siblings = useApi<{ items: Task[] }>(task.subtasks ? "/tasks" : null, { project_id: task.project_id, limit: 1000 });
  const [text, setText] = useState(""), [time, setTime] = useState(""), [when, setWhen] = useState(me?.today ?? ""), [removing, setRemoving] = useState(false);
  const comment = useSave(() => api.post(`/tasks/${task.id}/comments`, { body: text }), { done: () => setText("") });
  const log = useSave(() => api.post("/time", { task_id: task.id, hours: Number(time), entry_date: when || null }), { success: "Time recorded", done: () => setTime("") });
  const remove = useSave(() => api.delete(`/tasks/${task.id}`), { success: "Task deleted", done: () => { setRemoving(false); onClose(); } });
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2"><StatusControl task={task} disabled={!access.own} /><Badge>{task.priority} priority</Badge>{task.overdue && <Badge tone="critical">Overdue</Badge>}{task.waiting && <Badge tone="warning">Waiting on another task</Badge>}{task.meeting_id && <Badge>Meeting action</Badge>}{access.manage && <span className="ml-auto flex gap-1"><Button size="sm" variant="outline" onClick={() => onEdit(task)}>Edit</Button>{task.parent_id === null && <Button size="sm" variant="outline" onClick={() => onEdit({ project_id: task.project_id, parent_id: task.id })}>Add subtask</Button>}<Button size="sm" variant="danger" onClick={() => setRemoving(true)}>Delete</Button></span>}</div>
      {task.blocker && <p className="rounded bg-critical-soft px-3 py-2 text-[13px]">Blocked: {task.blocker}</p>}
      <Facts items={[["Project", task.project], ["Assigned to", task.assignee ?? "Not assigned"], ["Start", day(task.start_date)], ["Due", day(task.due_date)], ["Estimated", task.estimated_hours === null ? "Not estimated" : hours(task.estimated_hours)], ["Recorded", `${Number(task.actual_hours.toFixed(2))} h`], ["Repeats", task.recurrence === "None" ? "Does not repeat" : task.recurrence], ["Link", /^https?:\/\//.test(task.link) ? <a className="text-brand underline" href={task.link} target="_blank" rel="noreferrer">Open link</a> : "None"]]} />
      {task.description && <p className="whitespace-pre-wrap">{task.description}</p>}
      {task.depends_on.length > 0 && <div><h3 className="font-medium">Waits for</h3><ul className="mt-1 divide-y">{task.depends_on.map((d) => <li key={d.id} className="flex justify-between py-1.5"><button type="button" className="text-left hover:underline" onClick={() => onOpen(d.id)}>{d.title}</button><Status value={d.done ? "Done" : "Open"} /></li>)}</ul></div>}
      {task.subtasks > 0 && <div><h3 className="font-medium">Subtasks, {task.subtasks_done} of {task.subtasks} done</h3><ul className="mt-1 divide-y">{siblings.data?.items.filter((t) => t.parent_id === task.id).map((t) => <li key={t.id} className="flex justify-between py-1.5"><button type="button" className="text-left hover:underline" onClick={() => onOpen(t.id)}>{t.title}</button><Status value={t.status} /></li>)}</ul></div>}
      {access.own && me?.employee_id && <form className="flex items-end gap-2 border-t pt-4" onSubmit={(e) => { e.preventDefault(); log.mutate(undefined); }}><Field label="Record my time (hours)"><Input type="number" min={0.25} max={24} step={0.25} required value={time} onChange={(e) => setTime(e.target.value)} /></Field><Field label="Day"><Input type="date" max={me.today} value={when} onChange={(e) => setWhen(e.target.value)} /></Field><Button type="submit" variant="outline" disabled={log.isPending}>Record</Button></form>}
      <div className="border-t pt-4"><h3 className="font-medium">Comments</h3>
        <Load q={comments}>{(c) => c.length ? <ul className="mt-2 space-y-3">{c.map((x) => <li key={x.id}><p className="text-[13px] text-muted">{x.author}, {day(x.date)}</p><p className="whitespace-pre-wrap">{x.body}</p></li>)}</ul> : <p className="mt-1 text-[13px] text-muted">No comments yet.</p>}</Load>
        {access.own && <form className="mt-3 flex items-start gap-2" onSubmit={(e) => { e.preventDefault(); comment.mutate(undefined); }}><Textarea aria-label="New comment" rows={2} required value={text} onChange={(e) => setText(e.target.value)} /><Button type="submit" variant="outline" disabled={comment.isPending}>Add</Button></form>}
      </div>
      <ConfirmDialog open={removing} onClose={() => setRemoving(false)} danger pending={remove.isPending} title="Delete this task?" text={<>{`"${task.title}"`} and its comments are removed. {task.subtasks > 0 && "Its subtasks are removed too. "}The deletion stays in the audit trail.</>} confirm="Delete task" onConfirm={() => remove.mutate(undefined)} />
    </div>
  );
}

/** Sheet that shows one task, or a form when creating or editing. */
export function TaskSheet({ openId, draft, onClose, onOpen, onDraft }: { openId: number | null; draft: Draft | null; onClose: () => void; onOpen: (id: number) => void; onDraft: (d: Draft | null) => void }) {
  const q = useApi<Task>(openId ? `/tasks/${openId}` : null);
  const editing = !!draft;
  return (
    <Dialog side open={editing || !!openId} onOpenChange={(o) => { if (!o) { onDraft(null); if (!editing || !openId) onClose(); } }} title={editing ? (draft.id ? "Edit task" : draft.parent_id ? "Add subtask" : "Add task") : q.data?.title ?? "Task"}>
      {editing ? <TaskForm key={draft.id ?? "new"} task={draft} onDone={() => onDraft(null)} /> : openId ? <Load q={q}>{(t) => <TaskDetail key={t.id} task={t} onEdit={onDraft} onOpen={onOpen} onClose={onClose} />}</Load> : null}
    </Dialog>
  );
}

export function TaskTable({ rows, onOpen, hideProject, sort, onSort, empty }: { rows: Task[]; onOpen: (id: number) => void; hideProject?: boolean; sort?: string; onSort?: (s: string) => void; empty?: string }) {
  const access = useTaskAccess();
  const columns: Column<Task>[] = [
    { key: "title", label: "Task", render: (t) => <div className="min-w-56"><button type="button" onClick={() => onOpen(t.id)} className="text-left font-medium hover:text-brand hover:underline">{t.parent_id && <span className="font-normal text-muted">Subtask: </span>}{t.title}</button><span className="block text-xs text-muted">{[!hideProject && t.project, t.subtasks > 0 && `${t.subtasks_done} of ${t.subtasks} subtasks done`, t.waiting && "waiting on another task", t.blocker && `blocked: ${t.blocker}`].filter(Boolean).join(", ")}</span></div> },
    { key: "status", label: "Status", value: (t) => TASK_STATUS.indexOf(t.status), render: (t) => <StatusControl task={t} disabled={!access(t).own} /> },
    { key: "priority", label: "Priority", detail: true, value: (t) => PRIORITY.indexOf(t.priority) },
    { key: "assignee", label: "Assigned to", render: (t) => t.assignee ?? <span className="text-critical">Not assigned</span> },
    { key: "due_date", label: "Due", render: (t) => <span className={cn("num whitespace-nowrap", t.overdue && "font-medium text-critical")}>{day(t.due_date)}</span> },
    { key: "actual_hours", label: "Hours", detail: true, numeric: true, render: (t) => <>{Math.round(t.actual_hours)} <span className="text-muted">of {t.estimated_hours === null ? "none set" : Math.round(t.estimated_hours)}</span></> },
  ];
  return <DataTable caption="Tasks" columns={columns} rows={rows} rowKey={(t) => t.id} sort={sort} onSort={onSort} empty={empty ?? "No tasks match"} pageSize={40} />;
}
