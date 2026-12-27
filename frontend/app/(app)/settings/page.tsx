"use client";
import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { LookupSelect, RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Button, Checkbox, Field, Input, Select, Switch } from "@/components/ui/controls";
import { Badge, Empty, Load, PageHeader, Section } from "@/components/ui/layout";
import { Dialog, Tabs } from "@/components/ui/overlays";
import { api } from "@/lib/api";
import { day } from "@/lib/format";
import { useApi, useMe, useSave, useTitle, useUrlState } from "@/lib/hooks";

type R = Record<string, any>;
const LABELS: [string, [string, string, string][]][] = [
  ["When to raise an alert", [["inactive_days", "Days without an update", "days"], ["budget_warning_percent", "Budget used before a warning", "%"], ["overrun_tolerance_percent", "Allowed forecast overrun", "%"], ["schedule_slip_points", "Progress behind plan", "points"], ["milestone_window_days", "Show milestones due within", "days"]]],
  ["Capacity planning", [["overallocation_percent", "Counted as over capacity above", "%"], ["underutilization_percent", "Counted as free below", "%"], ["planning_percent", "Share of hours open for planning", "%"], ["horizon_weeks", "Planning period", "weeks"], ["forward_budget", "Budget available for further costs", "USD"]]],
  ["Recommendation thresholds", [["threshold_prioritize", "Prioritize from", "points"], ["threshold_proceed", "Proceed with Conditions from", "points"], ["threshold_reassess", "Reassess from, otherwise Defer", "points"]]],
  ["Data retention", [["retention_audit_days", "Keep the audit trail for", "days"], ["retention_participant_days", "Keep participant records for", "days"]]],
];

/** Shown in the organization workspace. The demonstration workspace holds synthetic participants only. */
function Review({ review, can }: { review: R | null; can: boolean }) {
  const demo = useMe().data?.workspace.is_demo, [open, setOpen] = useState(false), [v, setV] = useState<R>({});
  const save = useSave(() => api.put("/settings/privacy-review", v), { success: "Review recorded. Participant records can now be added", done: () => setOpen(false) });
  const withdraw = useSave(() => api.delete("/settings/privacy-review"), { success: "Review withdrawn. New participant records are refused" });
  if (demo !== false) return null;
  return (
    <Section title="Privacy and security review" note="Participant records are refused until a completed review is recorded here" actions={can && (review ? <Button type="button" size="sm" variant="outline" disabled={withdraw.isPending} onClick={() => withdraw.mutate(undefined)}>Withdraw</Button> : <Button type="button" size="sm" onClick={() => setOpen(true)}>Record review</Button>)}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1"><Badge tone={review ? "good" : "warning"}>{review ? "Recorded" : "Not recorded"}</Badge>{review ? <span>{review.reviewer}, {day(review.reviewed_on)}. {review.reference}</span> : <span className="text-muted">{can ? "Use the checklist in the security documentation." : "Only the Executive Director can record it."}</span>}</div>
      <Dialog open={open} onOpenChange={setOpen} title="Record the completed review"><form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); e.stopPropagation(); save.mutate(undefined); }}>
        <Field label="Reviewer" required><Input required minLength={2} value={v.reviewer ?? ""} onChange={(e) => setV({ ...v, reviewer: e.target.value })} /></Field>
        <Field label="Reviewed on" required><Input required type="date" value={v.reviewed_on ?? ""} onChange={(e) => setV({ ...v, reviewed_on: e.target.value })} /></Field>
        <Field label="Where the signed review is kept" required><Input required minLength={10} value={v.reference ?? ""} onChange={(e) => setV({ ...v, reference: e.target.value })} /></Field>
        {save.error && <p role="alert" className="text-[13px] text-critical">{save.error.message}</p>}
        <div className="flex justify-end"><Button type="submit" disabled={save.isPending}>Record review</Button></div></form></Dialog>
    </Section>
  );
}

function Analysis() {
  const q = useApi<{ analysis: Record<string, number>; limits: Record<string, [number, number]>; can_edit: boolean; integrations: R; privacy_review: R | null; can_review: boolean }>("/settings");
  const [v, setV] = useState<Record<string, number>>({});
  useEffect(() => { if (q.data) setV(q.data.analysis); }, [q.data]);
  const save = useSave(() => api.put("/settings", v), { success: "Settings saved. All pages now use them" });
  return <Load q={q}>{(d) => (
    <form className="space-y-6" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
      <div className="grid gap-6 xl:grid-cols-2">{LABELS.map(([title, fields]) => <Section key={title} title={title}><div className="grid gap-4 sm:grid-cols-2">{fields.filter(([k]) => k in d.analysis).map(([k, label, unit]) => <Field key={k} label={`${label} (${unit})`}><Input type="number" disabled={!d.can_edit} min={d.limits[k][0]} max={d.limits[k][1]} value={v[k] ?? ""} onChange={(e) => setV({ ...v, [k]: e.target.value === "" ? (null as any) : Number(e.target.value) })} /></Field>)}</div></Section>)}</div>
      {save.error && <p role="alert" className="text-critical">{save.error.message}</p>}
      {d.can_edit ? <Button type="submit" disabled={save.isPending || JSON.stringify(v) === JSON.stringify(d.analysis)}>Save settings</Button> : <p className="text-[13px] text-muted">Only the Executive Director and System Administrator can change these.</p>}
      <Review review={d.privacy_review} can={d.can_review} />
      <Section flush title="Integrations" note="Set by environment variables on the server. External services stay off until configured."><ul className="divide-y border-t">{([["Language model for the assistant", d.integrations.language_model], ["Outgoing webhook", d.integrations.webhook], ["Scheduled automation", d.integrations.scheduler]] as [string, boolean][]).map(([l, on]) => <li key={l} className="flex justify-between px-5 py-2.5"><span>{l}</span><Badge tone={on ? "good" : "neutral"}>{on ? "On" : "Off"}</Badge></li>)}<li className="flex justify-between px-5 py-2.5"><span>Sign-in</span><Badge>{d.integrations.sign_in === "local" ? "Built-in accounts" : "Supabase"}</Badge></li></ul></Section>
    </form>)}</Load>;
}

function Users() {
  const q = useApi<{ users: R[]; roles: R[] }>("/users"), [v, setV] = useState<R | null>(null);
  const save = useSave(() => { const b = { name: v!.name, email: v!.email, role: v!.role, department_id: v!.department_id ?? null, employee_id: v!.employee_id ?? null, password: v!.password || null, is_active: v!.is_active }; return v!.id ? api.put(`/users/${v!.id}`, b) : api.post("/users", b); }, { success: "User saved", done: () => setV(null) });
  return <Load q={q}>{(d) => (
    <div className="space-y-6">
      <Section flush title="Users" actions={<Button size="sm" onClick={() => setV({ role: "viewer", is_active: true })}><Plus />Add user</Button>}><DataTable caption="Users" rows={d.users} rowKey={(r) => r.id} columns={[{ key: "name", label: "Name", render: (r) => <><span className="font-medium">{r.name}</span><span className="block text-xs text-muted">{r.email}</span></> }, { key: "role_name", label: "Role" }, { key: "department", label: "Department", render: (r) => r.department ?? <span className="text-muted">All</span> }, { key: "is_active", label: "Access", render: (r) => <Badge tone={r.is_active ? "good" : "neutral"}>{r.is_active ? "Active" : "Blocked"}</Badge> }, { key: "_", label: "", sortable: false, className: "text-right", render: (r) => <Button size="sm" variant="ghost" onClick={() => setV({ ...r })}>Edit</Button> }]} /></Section>
      <Section flush title="What each role can see"><DataTable caption="Roles" rows={d.roles} rowKey={(r) => r.key} columns={[{ key: "name", label: "Role", render: (r) => <span className="font-medium">{r.name}</span> }, { key: "scope", label: "Can change", render: (r) => ({ all: "All departments", department: "Own department", none: "Nothing" } as R)[r.scope] }, { key: "finance", label: "Finances", render: (r) => ({ all: "All", department: "Own department", none: "Hidden" } as R)[r.finance] }, { key: "participants", label: "Participant records", render: (r) => r.participants ? "Yes, pseudonymous" : "Hidden" }]} /></Section>
      <Dialog open={!!v} onOpenChange={(o) => !o && setV(null)} title={v?.id ? "Edit user" : "Add user"}>{v && <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
        <Field label="Name" required><Input required minLength={2} value={v.name ?? ""} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field><Field label="Email" required><Input required type="email" value={v.email ?? ""} onChange={(e) => setV({ ...v, email: e.target.value })} /></Field>
        <Field label="Role"><Select value={v.role} onChange={(e) => setV({ ...v, role: e.target.value })}>{d.roles.map((r) => <option key={r.key} value={r.key}>{r.name}</option>)}</Select></Field><Field label="Department"><LookupSelect table="departments" placeholder="None" value={v.department_id} onChange={(x) => setV({ ...v, department_id: x })} /></Field>
        <Field label="Linked person" hint="Needed for My Workspace and time recording"><LookupSelect table="employees" placeholder="None" value={v.employee_id} onChange={(x) => setV({ ...v, employee_id: x })} /></Field><Field label={v.id ? "New password" : "Password"} hint={v.id ? "Leave empty to keep the current one" : "At least 12 characters"}><Input type="password" autoComplete="new-password" minLength={12} value={v.password ?? ""} onChange={(e) => setV({ ...v, password: e.target.value })} /></Field>
        <Checkbox label="Can sign in" checked={v.is_active} onCheckedChange={(c) => setV({ ...v, is_active: c === true })} />
        {save.error && <p role="alert" className="text-[13px] text-critical sm:col-span-2">{save.error.message}</p>}
        <div className="flex justify-end sm:col-span-2"><Button type="submit" disabled={save.isPending}>Save user</Button></div></form>}</Dialog>
    </div>)}</Load>;
}

function Automation() {
  const q = useApi<R[]>("/automation"), can = !!useMe().data?.permissions.includes("settings.write");
  const save = useSave((r: R) => api.put(`/automation/${r.id}`, { is_enabled: r.is_enabled, threshold: r.threshold }), { success: "Rule saved" });
  const run = useSave<void, R>(() => api.post("/automation/run"), { success: (r) => `Rules checked. ${r.created ?? 0} new notifications` });
  return <Section flush title="Automation rules" note="Rules create notifications inside MORE360. They never change or stop a project." actions={can && <Button size="sm" variant="outline" disabled={run.isPending} onClick={() => run.mutate()}>Run now</Button>}><Load q={q}>{(d) => d.length ? <ul className="divide-y border-t">{d.map((r) => <li key={r.id} className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3"><Switch aria-label={r.name} disabled={!can || save.isPending} checked={r.is_enabled} onCheckedChange={(c) => save.mutate({ ...r, is_enabled: c })} /><div className="min-w-0 flex-1"><p className="font-medium">{r.name}</p><p className="text-[13px] text-muted">{r.description}</p></div>{r.threshold_label && <label className="flex items-center gap-2 text-[13px] text-muted"><Input key={r.threshold} type="number" min={0} disabled={!can} className="h-8 w-20 text-ink" defaultValue={r.threshold} onBlur={(e) => Number(e.target.value) !== r.threshold && e.target.value !== "" && save.mutate({ ...r, threshold: Number(e.target.value) })} />{r.threshold_label}</label>}<span className="num w-40 text-right text-xs text-muted">{r.last_run_at ? `Last run ${day(r.last_run_at)}` : "Not run yet"}</span></li>)}</ul> : <Empty title="No rules configured" />}</Load></Section>;
}

function Audit() {
  const [search, setSearch] = useState(""), [page, setPage] = useState(0), q = useApi<{ total: number; items: R[] }>("/audit", { search, limit: 50, offset: page * 50 });
  return <Section flush title="Audit trail" note="Every change with the person and date. Entries cannot be edited or deleted here." actions={<Input type="search" aria-label="Search the audit trail" placeholder="Search" className="h-8 w-48" value={search} onChange={(e) => { setSearch(e.target.value); setPage(0); }} />}><Load q={q}>{(d) => <><DataTable caption="Audit trail" rows={d.items} rowKey={(r) => r.id} pageSize={50} columns={[{ key: "date", label: "Date", sortable: false, render: (r) => <span className="num whitespace-nowrap">{day(r.date)}</span> }, { key: "summary", label: "Change", sortable: false }, { key: "entity", label: "Record", sortable: false, render: (r) => <span className="block first-letter:uppercase">{r.entity.replace(/_/g, " ")}</span> }, { key: "user", label: "By", sortable: false }]} /><div className="flex items-center justify-between border-t px-5 py-3 text-[13px] text-muted"><span className="num">{d.total ? `${page * 50 + 1} to ${Math.min(d.total, (page + 1) * 50)} of ${d.total}` : ""}</span><span className="flex gap-2"><Button size="sm" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>Newer</Button><Button size="sm" variant="outline" disabled={(page + 1) * 50 >= d.total} onClick={() => setPage(page + 1)}>Older</Button></span></div></>}</Load></Section>;
}

export default function Settings() {
  useTitle("Settings");
  const url = useUrlState(), me = useMe().data, tab = url.get("tab") || "analysis", can = (p: string) => !!me?.permissions.includes(p);
  return (
    <>
      <PageHeader title="Settings" />
      <div className="mb-6"><Tabs label="Settings sections" value={tab} onChange={(v) => url.set({ tab: v === "analysis" ? null : v })} items={[{ key: "analysis", label: "Analysis rules" }, { key: "automation", label: "Automation" }, { key: "people", label: "People and skills" }, { key: "objectives", label: "Objectives" }, ...(can("users.write") ? [{ key: "users", label: "Users and roles" }] : []), ...(can("audit.read") ? [{ key: "audit", label: "Audit trail" }] : [])]} /></div>
      {tab === "analysis" && <Analysis />}{tab === "automation" && <Automation />}{tab === "users" && can("users.write") && <Users />}{tab === "audit" && can("audit.read") && <Audit />}
      {tab === "objectives" && <RecordManager resource="strategic_objectives" title="Strategic objectives" />}
      {tab === "people" && <div className="space-y-6"><RecordManager resource="employees" title="People" search columns={["code", "name", "title", "department_id", "employment_type", "weekly_hours", "is_active"]} /><RecordManager resource="employee_skills" title="Skills by person" columns={["employee_id", "skill_id", "level"]} /><RecordManager resource="skills" title="Skill list" />{me?.finance_scope === "all" && <RecordManager resource="employee_rates" title="Hourly cost" note="Visible to leadership and analysts only" />}</div>}
    </>
  );
}
