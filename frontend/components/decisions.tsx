"use client";
import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { day } from "@/lib/format";
import { useMe, useSave } from "@/lib/hooks";
import type { Insight } from "@/lib/types";
import { useSimple } from "@/lib/view";
import { Button, Field, Textarea } from "./ui/controls";
import { Dialog } from "./ui/overlays";
import { SeverityIcon } from "./ui/layout";

export interface PendingDecision { id: number; title: string; context: string; recommendation: string; project_id: number | null; project: string | null; scenario_id: number | null; raised_on: string; due_date: string | null }

export function DecisionActions({ decision }: { decision: { id: number; title: string; context: string; recommendation: string } }) {
  const me = useMe();
  const [choice, setChoice] = useState<string | null>(null), [note, setNote] = useState("");
  const save = useSave(() => api.post(`/decisions/${decision.id}`, { status: choice, outcome: note }), { success: "Decision recorded", done: () => { setChoice(null); setNote(""); } });
  if (!me.data?.permissions.includes("decisions.approve")) return <span className="text-[13px] text-muted">Waiting for the Executive Director</span>;
  return (
    <>
      <div className="flex gap-1.5"><Button size="sm" variant="outline" onClick={() => setChoice("Approved")}>Approve</Button><Button size="sm" variant="outline" onClick={() => setChoice("Deferred")}>Defer</Button><Button size="sm" variant="outline" onClick={() => setChoice("Rejected")}>Reject</Button></div>
      <Dialog open={!!choice} onOpenChange={(o) => !o && setChoice(null)} title={`${choice === "Approved" ? "Approve" : choice === "Deferred" ? "Defer" : "Reject"}: ${decision.title}`} description={decision.recommendation}>
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <Field label="Reason for the record" required hint="Kept in the project's decision history."><Textarea required minLength={5} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
          <div className="mt-5 flex justify-end gap-2"><Button variant="outline" onClick={() => setChoice(null)}>Cancel</Button><Button type="submit" disabled={save.isPending}>Record decision</Button></div>
        </form>
      </Dialog>
    </>
  );
}

/** The question every insight answers: what happened, the evidence, why it matters, what to do. */
export function InsightList({ insights, limit = 5 }: { insights: Insight[]; limit?: number }) {
  const simple = useSimple(), few = simple ? 3 : limit;
  const [all, setAll] = useState(false), [open, setOpen] = useState<string | null>(insights[0]?.key ?? null);
  const shown = all ? insights : insights.slice(0, few);
  return (
    <>
      <ul className="divide-y border-y">
        {shown.map((i) => {
          const expanded = open === i.key;
          return (
            <li key={i.key}>
              <button type="button" aria-expanded={expanded} onClick={() => setOpen(expanded ? null : i.key)} className="flex w-full items-start gap-3 px-5 py-3 text-left hover:bg-cloud">
                <SeverityIcon severity={i.severity} className="mt-0.5" /><span className="flex-1 font-medium">{i.title}</span><span className="hidden shrink-0 text-[13px] text-muted sm:block">{!simple && i.category}</span>
              </button>
              {expanded && (
                <div className="grid gap-x-8 gap-y-3 px-5 pb-4 pl-12 text-[13px] md:grid-cols-3">
                  {!simple && <div><p className="text-muted">Evidence</p><ul className="mt-0.5 space-y-0.5">{i.evidence.map((e) => <li key={e}>{e}</li>)}</ul></div>}
                  <div><p className="text-muted">Why it matters</p><p className="mt-0.5">{i.impact}</p></div>
                  <div className={simple ? "md:col-span-2" : undefined}><p className="text-muted">{simple ? "What to do" : "Recommended action"}</p><p className="mt-0.5">{i.action}</p><Button asChild size="sm" variant="outline" className="mt-2"><Link href={i.link}>{i.link_label}</Link></Button></div>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {insights.length > few && <div className="px-5 py-3"><Button variant="link" size="sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${insights.length}`}</Button></div>}
    </>
  );
}

export function PendingDecisions({ items }: { items: PendingDecision[] }) {
  const simple = useSimple(), [all, setAll] = useState(false), shown = simple && !all ? items.slice(0, 3) : items;
  return (
    <><ul className="divide-y border-t">
      {shown.map((d) => (
        <li key={d.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-3">
          <div className="min-w-0 max-w-2xl flex-1 basis-72"><p className="font-medium">{d.title}</p>{!simple && <p className="mt-0.5 text-[13px] text-muted">{d.context}</p>}<p className="mt-1 text-[13px]">{d.recommendation}</p>
            <p className="mt-1 text-xs text-muted">{d.project_id && <><Link className="underline decoration-line-strong underline-offset-2 hover:text-ink" href={`/projects/${d.project_id}?tab=decisions`}>{d.project}</Link>, </>}{d.due_date ? `due ${day(d.due_date)}` : `raised ${day(d.raised_on)}`}</p></div>
          <DecisionActions decision={d} />
        </li>
      ))}
    </ul>
    {simple && items.length > 3 && <div className="border-t px-5 py-3"><Button variant="link" size="sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${items.length}`}</Button></div>}</>
  );
}
