"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useLookup, useMe, useSave } from "@/lib/hooks";
import { LookupSelect } from "./records";
import { Button, Checkbox, Field, Input, Select, Textarea } from "./ui/controls";
import { Dialog } from "./ui/overlays";

/** Every new project starts here and enters as Proposed. */
export function IntakeDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const me = useMe(), router = useRouter(), skills = useLookup(open ? "skills" : null);
  const [v, setV] = useState<Record<string, any>>({ revenue_expected: false });
  const [needs, setNeeds] = useState<{ skill: string; share: string }[]>([{ skill: "", share: "100" }]);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setV({ ...v, [k]: e.target.value });
  const number = (k: string) => (v[k] === "" || v[k] === undefined ? null : Number(v[k]));
  const chosen = needs.filter((n) => n.skill);
  const total = chosen.reduce((s, n) => s + Number(n.share || 0), 0);
  const skillError = chosen.length > 0 && Math.round(total) !== 100 ? `Shares add up to ${total}%. They should total 100%.` : "";
  const save = useSave<void, { id: number }>(() => api.post("/projects", {
    ...v, department_id: v.department_id ?? me.data?.department_id, start_date: v.start_date || null, target_date: v.target_date || null, estimated_hours: number("estimated_hours"), requested_budget: number("requested_budget"),
    skills: Object.fromEntries(chosen.map((n) => [n.skill, Number(n.share) / 100])),
  }), { success: "Proposal submitted for evaluation", done: (r) => { onClose(); router.push(`/projects/${r.id}?tab=decisions`); } });
  const finance = me.data?.finance_scope !== "none";
  return (
    <Dialog side open={open} onOpenChange={(o) => !o && onClose()} title="Propose a project" description="New work enters as Proposed. It is evaluated before it can be approved.">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); if (!skillError) save.mutate(); }}>
        <Field label="Project name" required className="sm:col-span-2"><Input required minLength={3} value={v.name ?? ""} onChange={set("name")} /></Field>
        <Field label="Business objective" required hint="What will be different when this is done?" className="sm:col-span-2"><Textarea required minLength={5} value={v.business_objective ?? ""} onChange={set("business_objective")} /></Field>
        <Field label="Department" required><LookupSelect required table="departments" value={v.department_id ?? (me.data?.scope === "department" ? me.data.department_id : null)} disabled={me.data?.scope === "department"} onChange={(x) => setV({ ...v, department_id: x })} /></Field>
        <Field label="Strategic objective"><LookupSelect table="strategic_objectives" placeholder="None" value={v.objective_id} onChange={(x) => setV({ ...v, objective_id: x })} /></Field>
        <Field label="Owner"><LookupSelect table="employees" placeholder="Not assigned" value={v.owner_id} onChange={(x) => setV({ ...v, owner_id: x })} /></Field>
        <Field label="Sponsor"><LookupSelect table="employees" placeholder="None" value={v.sponsor_id} onChange={(x) => setV({ ...v, sponsor_id: x })} /></Field>
        <Field label="Start date"><Input type="date" value={v.start_date ?? ""} onChange={set("start_date")} /></Field>
        <Field label="Target date"><Input type="date" min={v.start_date} value={v.target_date ?? ""} onChange={set("target_date")} /></Field>
        <Field label="Estimated hours"><Input type="number" min={0} value={v.estimated_hours ?? ""} onChange={set("estimated_hours")} /></Field>
        {finance && <Field label="Requested budget (USD)"><Input type="number" min={0} value={v.requested_budget ?? ""} onChange={set("requested_budget")} /></Field>}
        <fieldset className="sm:col-span-2">
          <legend className="mb-1 text-[13px] font-medium">Skills needed</legend>
          <div className="space-y-2">{needs.map((n, i) => (
            <div key={i} className="flex items-center gap-2">
              <Select aria-label={`Skill ${i + 1}`} value={n.skill} onChange={(e) => setNeeds(needs.map((x, j) => (j === i ? { ...x, skill: e.target.value } : x)))}><option value="">Choose a skill</option>{skills.data?.map((s) => <option key={s.id} value={s.id} disabled={needs.some((x, j) => j !== i && x.skill === String(s.id))}>{s.label}</option>)}</Select>
              <Input aria-label={`Share of effort for skill ${i + 1}, percent`} type="number" min={1} max={100} className="w-20" value={n.share} onChange={(e) => setNeeds(needs.map((x, j) => (j === i ? { ...x, share: e.target.value } : x)))} /><span className="text-muted">%</span>
              <Button size="iconSm" variant="ghost" aria-label="Remove skill" disabled={needs.length === 1} onClick={() => setNeeds(needs.filter((_, j) => j !== i))}><Trash2 /></Button>
            </div>))}
          </div>
          <Button size="sm" variant="ghost" className="mt-1" onClick={() => setNeeds([...needs, { skill: "", share: String(Math.max(0, 100 - total)) }])}>Add a skill</Button>
          {skillError && <p role="alert" className="text-xs text-critical">{skillError}</p>}
        </fieldset>
        <Field label="Expected impact" className="sm:col-span-2"><Textarea rows={2} value={v.expected_impact ?? ""} onChange={set("expected_impact")} /></Field>
        <Field label="How success will be measured" className="sm:col-span-2"><Textarea rows={2} value={v.success_metrics ?? ""} onChange={set("success_metrics")} /></Field>
        {finance && <Checkbox className="sm:col-span-2" label="This project is expected to earn revenue" checked={v.revenue_expected} onCheckedChange={(c) => setV({ ...v, revenue_expected: c === true })} />}
        {save.error && <p role="alert" className="text-[13px] text-critical sm:col-span-2">{save.error.message}</p>}
        <div className="flex justify-end gap-2 border-t pt-4 sm:col-span-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button type="submit" disabled={save.isPending}>Submit proposal</Button></div>
      </form>
    </Dialog>
  );
}
