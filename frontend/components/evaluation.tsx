"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useApi, useSave } from "@/lib/hooks";
import type { Criterion, Evaluations, Ranking } from "@/lib/types";
import { Button, Field, Input, Select, Textarea } from "./ui/controls";
import { Dialog } from "./ui/overlays";
import { Load } from "./ui/layout";

export const RECOMMENDATIONS = ["Prioritize", "Proceed with Conditions", "Reassess", "Defer"];

export function EvaluateDialog({ projectId, name, open, onClose }: { projectId: number; name: string; open: boolean; onClose: () => void }) {
  const ranking = useApi<Ranking>(open ? "/prioritization" : null), past = useApi<Evaluations>(open ? `/projects/${projectId}/evaluations` : null);
  const [scores, setScores] = useState<Record<string, number>>({}), [evidence, setEvidence] = useState<Record<string, string>>({}), [note, setNote] = useState("");
  useEffect(() => { if (!open) return; const now = past.data?.history.find((h) => h.is_current); setScores(Object.fromEntries(now?.scores.map((s) => [s.key, s.score]) ?? [])); setEvidence(Object.fromEntries(now?.scores.map((s) => [s.key, s.evidence]) ?? [])); }, [open, past.data]);
  const save = useSave<void, { score: number | null }>(() => api.post(`/prioritization/projects/${projectId}/evaluate`, { scores, evidence, note }), { success: (r) => r.score === null ? "Saved. Score the remaining criteria to get a priority score" : `Evaluated: ${Math.round(r.score)} of 100`, done: () => { setNote(""); onClose(); } });
  const total = (c: Criterion[]) => c.every((x) => scores[x.key]) ? c.reduce((s, x) => s + ((scores[x.key] - 1) / 4) * x.weight * 100, 0) : null;
  return (
    <Dialog side open={open} onOpenChange={(o) => !o && onClose()} title={`Evaluate ${name}`} description="Score each criterion from 1 to 5 against its description. Earlier evaluations are kept.">
      <Load q={ranking}>{(d) => { const t = total(d.criteria); return (
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <div className="divide-y">{d.criteria.map((c) => (
            <fieldset key={c.key} className="py-4 first:pt-0">
              <legend className="sr-only">{c.name}</legend>
              <div className="flex items-baseline justify-between gap-3"><span className="font-medium">{c.name}</span><span className="num text-[13px] text-muted">Weight {Math.round(c.weight * 100)}%</span></div>
              <div className="mt-2 grid grid-cols-5 gap-1" role="radiogroup" aria-label={c.name}>{[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={scores[c.key] === n} aria-label={`${n}: ${c.rubric[n]}`} onClick={() => setScores({ ...scores, [c.key]: n })} className="num h-9 rounded-[5px] border border-line-strong hover:bg-cloud aria-checked:border-brand aria-checked:bg-brand aria-checked:text-white">{n}</button>)}</div>
              <p className="mt-1.5 min-h-5 text-[13px] text-muted">{scores[c.key] ? c.rubric[scores[c.key]] : "Not scored"}</p>
              <Input aria-label={`Evidence for ${c.name}`} placeholder="Evidence for this score" className="mt-1.5" value={evidence[c.key] ?? ""} onChange={(e) => setEvidence({ ...evidence, [c.key]: e.target.value })} />
            </fieldset>))}
          </div>
          <Field label="Note"><Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
          {save.error && <p role="alert" className="mt-2 text-[13px] text-critical">{save.error.message}</p>}
          <div className="mt-5 flex items-center justify-between border-t pt-4"><p>Priority score <span className="num font-semibold">{t === null ? "after all criteria are scored" : `${Math.round(t)} of 100`}</span></p><Button type="submit" disabled={save.isPending || Object.keys(scores).length === 0}>Save evaluation</Button></div>
        </form>); }}</Load>
    </Dialog>
  );
}

export function OverrideDialog({ projectId, name, open, onClose }: { projectId: number; name: string; open: boolean; onClose: () => void }) {
  const [choice, setChoice] = useState(""), [why, setWhy] = useState("");
  const save = useSave(() => api.post(`/prioritization/projects/${projectId}/override`, { recommendation: choice, justification: why }), { success: "Override recorded", done: () => { setWhy(""); onClose(); } });
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()} title={`Override the recommendation for ${name}`} description="The calculated score stays visible next to your decision.">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
        <Field label="Recommendation" required><Select required value={choice} onChange={(e) => setChoice(e.target.value)}><option value="">Choose</option>{RECOMMENDATIONS.map((r) => <option key={r}>{r}</option>)}</Select></Field>
        <Field label="Justification" required hint="At least 20 characters. It is kept in the audit trail with your name."><Textarea required minLength={20} value={why} onChange={(e) => setWhy(e.target.value)} /></Field>
        {save.error && <p role="alert" className="text-[13px] text-critical">{save.error.message}</p>}
        <div className="flex justify-end"><Button type="submit" disabled={save.isPending}>Record override</Button></div>
      </form>
    </Dialog>
  );
}
