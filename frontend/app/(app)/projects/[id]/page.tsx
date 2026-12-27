"use client";
import { use, useState } from "react";
import { ActivityTab, BudgetTab, DecisionsTab, DocumentsTab, IndicatorsTab, MeetingsTab, OverviewTab, TasksTab, TeamTab } from "@/components/project-tabs";
import { RecordDialog } from "@/components/records";
import { Button, Field, Textarea } from "@/components/ui/controls";
import { Dialog, Menu, Tabs } from "@/components/ui/overlays";
import { Health, Load, PageHeader, Status } from "@/components/ui/layout";
import { api } from "@/lib/api";
import { useApi, useSave, useTitle, useUrlState } from "@/lib/hooks";
import type { ProjectDetail } from "@/lib/types";

const TABS = [["overview", "Overview"], ["tasks", "Tasks and milestones"], ["budget", "Budget"], ["team", "Team and allocation"], ["indicators", "Performance indicators"], ["documents", "Documents"], ["meetings", "Meeting notes"], ["activity", "Activity history"], ["decisions", "Decisions and recommendations"]] as const;
const VERB: Record<string, string> = { "Under Evaluation": "Start evaluation", Approved: "Approve", Active: "Start work", "On Hold": "Place on hold", Completed: "Mark as completed", Cancelled: "Cancel project", Proposed: "Return to proposed" };

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params), url = useUrlState();
  const q = useApi<ProjectDetail>(`/projects/${id}`);
  const tab = TABS.some(([k]) => k === url.get("tab")) ? url.get("tab") : "overview";
  const [moving, setMoving] = useState<string | null>(null), [reason, setReason] = useState(""), [editing, setEditing] = useState(false);
  useTitle(q.data?.name);
  const move = useSave(() => api.post(`/projects/${id}/status`, { status: moving, reason }), { success: "Status changed", done: () => { setMoving(null); setReason(""); } });
  const shelve = useSave((action: string) => api.post(`/projects/${id}/${action}`), { success: "Saved" });
  return (
    <Load q={q}>{(p) => {
      const next = p.transitions ?? [], main = next.find((s) => ["Under Evaluation", "Approved", "Active", "Completed"].includes(s));
      const needsReason = moving === "On Hold" || moving === "Cancelled";
      return (
        <>
          <PageHeader back={{ href: "/projects", label: "Project Portfolio" }} title={p.name} description={<span className="flex flex-wrap items-center gap-2">{p.code}, {p.department}<Status value={p.status} />{["Active", "Approved", "On Hold"].includes(p.status) && <Health value={p.health} />}{!p.finance_visible && <span className="text-[13px]">Health leaves out the budget</span>}</span>} actions={p.can_edit && <>
            {p.status !== "Archived" && <Button variant="outline" onClick={() => setEditing(true)}>Edit</Button>}
            {main && <Button variant={main === "Completed" ? "outline" : "primary"} onClick={() => setMoving(main)}>{main === "Active" && p.status !== "Approved" ? (p.status === "Completed" ? "Reopen" : "Resume work") : VERB[main]}</Button>}
            <Menu trigger={<Button variant="outline">More</Button>} items={[...next.filter((s) => s !== main).map((s) => ({ label: VERB[s], onSelect: () => setMoving(s), danger: s === "Cancelled" })), p.status === "Archived" ? { label: "Restore", onSelect: () => shelve.mutate("restore") } : { label: "Archive", disabled: ["Active", "Approved"].includes(p.status), onSelect: () => shelve.mutate("archive") }]} />
          </>} />
          <div className="mb-6"><Tabs label="Project sections" value={tab} onChange={(v) => url.set({ tab: v, open: null })} items={TABS.map(([key, label]) => ({ key, label, extra: !["overview", "tasks", "budget", "team"].includes(key) }))} /></div>
          {tab === "overview" && <OverviewTab p={p} />}
          {tab === "tasks" && <TasksTab p={p} open={url.get("open") ? Number(url.get("open")) : null} setOpen={(i) => url.set({ open: i })} />}
          {tab === "budget" && <BudgetTab p={p} />}
          {tab === "team" && <TeamTab p={p} />}
          {tab === "indicators" && <IndicatorsTab p={p} />}
          {tab === "documents" && <DocumentsTab p={p} />}
          {tab === "meetings" && <MeetingsTab p={p} />}
          {tab === "activity" && <ActivityTab p={p} />}
          {tab === "decisions" && <DecisionsTab p={p} />}
          <RecordDialog resource="projects" path="/projects" title="Edit project" record={p as any} open={editing} onClose={() => setEditing(false)} skip={["code", "status"]} />
          <Dialog open={!!moving} onOpenChange={(o) => !o && setMoving(null)} title={moving ? `${VERB[moving]}: ${p.name}` : ""} description={`Moves the project from ${p.status} to ${moving}.`}>
            <form onSubmit={(e) => { e.preventDefault(); move.mutate(undefined); }}>
              <Field label="Reason" required={needsReason} hint="Shown in the activity history."><Textarea required={needsReason} minLength={needsReason ? 5 : undefined} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
              {move.error && <p role="alert" className="mt-3 text-[13px] text-critical">{move.error.message}</p>}
              <div className="mt-5 flex justify-end gap-2"><Button variant="outline" onClick={() => setMoving(null)}>Go back</Button><Button type="submit" variant={moving === "Cancelled" ? "danger" : "primary"} disabled={move.isPending}>{moving && VERB[moving]}</Button></div>
            </form>
          </Dialog>
        </>
      );
    }}</Load>
  );
}
