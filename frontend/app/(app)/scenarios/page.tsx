"use client";
import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Plus, Trash2 } from "lucide-react";
import paths from "@/public/assets/web/scenario-planner.webp";
import { ChartSection, ColumnChart } from "@/components/charts";
import { ConfirmDialog } from "@/components/records";
import { AssumptionForm, complete, KINDS, newAssumption, useDescribe } from "@/components/scenario-assumptions";
import { change, METRICS, ScenarioResults } from "@/components/scenario-results";
import { Button, Checkbox, Field, Input, Select, Textarea } from "@/components/ui/controls";
import { Badge, Empty, Load, Loading, Notice, PageHeader, Section, Status } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { Dialog } from "@/components/ui/overlays";
import { api } from "@/lib/api";
import { day, money, moneyShort, number, percent } from "@/lib/format";
import { useApi, useMe, useSave, useTitle, useUrlState } from "@/lib/hooks";
import type { Assumption, Scenario, ScenarioResult } from "@/lib/types";
import { useSimple } from "@/lib/view";

const KEY_METRICS = ["projects_postponed", "unmet_hours", "total_cost", "budget_remaining"];
const shortName = (n: string) => n.split(":")[0].trim();

function Approve({ scenario, onApplied }: { scenario: Scenario; onApplied: (changes: string[]) => void }) {
  const describe = useDescribe();
  const [open, setOpen] = useState(false), [sure, setSure] = useState(false), [why, setWhy] = useState("");
  const apply = useSave<void, { applied: string[] }>(() => api.post(`/scenarios/${scenario.id}/apply`, { confirm: sure, rationale: why }), { success: "Scenario approved and applied", done: (r) => onApplied(r.applied) });
  return (
    <>
      <Button onClick={() => setOpen(true)}>Approve and apply</Button>
      <Dialog open={open} onOpenChange={setOpen} title={`Approve ${scenario.name}`} description="This changes live project records. It is the only point at which a scenario does.">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); apply.mutate(); }}>
            <div><p className="text-[13px] font-medium">What will change</p><ul className="mt-1 list-disc space-y-1 pl-5">{scenario.assumptions.map((a, i) => <li key={i}>{describe(a)}</li>)}</ul></div>
            {scenario.results && !scenario.results.feasible && <Notice tone="critical" title="This plan does not fit">{scenario.results.message}</Notice>}
            <Field label="Rationale" required hint="Kept with the decision. At least 10 characters."><Textarea required minLength={10} value={why} onChange={(e) => setWhy(e.target.value)} /></Field>
            <Checkbox label="I confirm these changes to live records" checked={sure} onCheckedChange={(c) => setSure(c === true)} />
            {apply.error && <p role="alert" className="text-[13px] text-critical">{apply.error.message}</p>}
            <div className="flex justify-end gap-2"><Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button><Button type="submit" disabled={!sure || apply.isPending}>Approve and apply</Button></div>
          </form>
      </Dialog>
    </>
  );
}

function Editor({ scenario, start, baseline, onClose, onSaved, onApplied }: { onApplied: (changes: string[]) => void; scenario: Scenario | null; start: Assumption[]; baseline: ScenarioResult; onClose: () => void; onSaved: (id: number) => void }) {
  const me = useMe().data!, describe = useDescribe();
  const [name, setName] = useState(scenario?.name ?? ""), [description, setDescription] = useState(scenario?.description ?? "");
  const [items, setItems] = useState<Assumption[]>(scenario?.assumptions ?? start), [active, setActive] = useState<number | null>(scenario ? null : start.length ? 0 : null);
  const [result, setResult] = useState<ScenarioResult | null>(scenario?.results ?? null), [error, setError] = useState(""), [busy, setBusy] = useState(false), [removing, setRemoving] = useState(false);
  const locked = !!scenario && scenario.status !== "Draft", run = useRef(0);
  const ready = items.filter(complete), key = JSON.stringify(ready), payload = () => ({ name, description, assumptions: items.map(({ kind, params }) => ({ kind, params })) });
  const dirty = !scenario || name !== scenario.name || description !== scenario.description || JSON.stringify(items) !== JSON.stringify(scenario.assumptions);

  // Recalculate shortly after the last change. Only the newest answer is shown.
  useEffect(() => {
    if (locked) return;
    if (!ready.length) { setResult(null); setError(""); return; }
    const mine = ++run.current;
    const timer = setTimeout(async () => {
      setBusy(true);
      try { const r = await api.post<ScenarioResult>("/scenarios/simulate", { name: "Preview", assumptions: ready.map(({ kind, params }) => ({ kind, params })) }); if (mine === run.current) { setResult(r); setError(""); } }
      catch (e) { if (mine === run.current) setError((e as Error).message); }
      finally { if (mine === run.current) setBusy(false); }
    }, 350);
    return () => clearTimeout(timer);
  }, [key, locked]);

  const save = useSave<void, Scenario>(() => (scenario ? api.put(`/scenarios/${scenario.id}`, payload()) : api.post("/scenarios", payload())), { success: "Scenario saved", done: (s) => onSaved(s.id) });
  const discard = useSave(() => api.delete(`/scenarios/${scenario!.id}`), { success: "Scenario discarded", done: onClose });
  return (
    <>
      <PageHeader title={scenario?.name ?? "New scenario"} description={locked ? <>Applied {day(scenario!.approved_on)} by {scenario!.approved_by}. The results below are the ones that were approved.</> : "Change assumptions and see the effect. Live records stay as they are."} actions={<>
        <Button variant="outline" onClick={onClose}>Back to comparison</Button>
        {scenario && !locked && <Button variant="danger" onClick={() => setRemoving(true)}>Discard</Button>}
        {!locked && <Button variant={dirty ? "primary" : "outline"} disabled={!name || !items.length || !items.every(complete) || !dirty || save.isPending} onClick={() => save.mutate()}>Save scenario</Button>}
        {scenario && !locked && !dirty && me.permissions.includes("scenarios.approve") && <Approve scenario={scenario} onApplied={onApplied} />}
      </>} />
      {save.error && <Notice tone="critical" title="The scenario was not saved">{save.error.message}</Notice>}
      <div className="grid items-start gap-6 xl:grid-cols-[380px_minmax(0,1fr)]">
        <Section title="Assumptions">
          <div className="space-y-4">
            <Field label="Scenario name" required><Input disabled={locked} value={name} onChange={(e) => setName(e.target.value)} placeholder="Launch now with a part-time hire" /></Field>
            <Field label="Question it answers"><Textarea rows={2} disabled={locked} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
            <ul className="divide-y border-y">{items.map((a, i) => (
              <li key={i} className="py-3">
                <div className="flex items-start gap-2"><button type="button" aria-expanded={active === i} onClick={() => setActive(active === i ? null : i)} className="min-w-0 flex-1 text-left"><span className="block text-[13px] text-muted">{KINDS[a.kind]}</span><span className="block">{complete(a) ? describe(a) : "Fill in the details"}</span></button>
                  {!locked && <Button size="iconSm" variant="ghost" aria-label={`Remove assumption ${i + 1}`} onClick={() => { setItems(items.filter((_, j) => j !== i)); setActive(null); }}><Trash2 /></Button>}</div>
                {active === i && <div className="mt-3"><AssumptionForm item={a} readOnly={locked} onChange={(params) => setItems(items.map((x, j) => (j === i ? { ...x, params } : x)))} /></div>}
              </li>))}
              {items.length === 0 && <li className="py-3 text-[13px] text-muted">Add the first change to test.</li>}
            </ul>
            {!locked && <Select aria-label="Add a change" value="" onChange={(e) => { if (!e.target.value) return; setItems([...items, newAssumption(e.target.value, me.today)]); setActive(items.length); }}><option value="">Add a change</option>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>}
          </div>
        </Section>
        <div className="min-w-0 space-y-6">
          {error && <Notice tone="critical" title="This cannot be calculated yet">{error}</Notice>}
          {result ? <ScenarioResults result={result} baseline={baseline} stale={busy} /> : busy ? <Loading label="Calculating" /> : !error && <Section><Empty title="Results appear here">Add a change on the left. Every current commitment is kept unless you change it.</Empty></Section>}
        </div>
      </div>
      <ConfirmDialog open={removing} onClose={() => setRemoving(false)} danger pending={discard.isPending} title="Discard this scenario?" text="It is removed from the comparison. The audit trail keeps a note of it." confirm="Discard" onConfirm={() => discard.mutate(undefined)} />
    </>
  );
}

/** Shown by the page, because the scenario that was approved is locked and redrawn as soon as it is applied. */
function Applied({ changes, onClose }: { changes: string[] | null; onClose: () => void }) {
  return (
    <Dialog open={!!changes} onOpenChange={(o) => !o && onClose()} title="Changes applied">
      <ul className="list-disc space-y-1 pl-5">{changes?.map((c) => <li key={c}>{c}</li>)}</ul>
      <div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={onClose}>Close</Button><Button asChild><Link href="/reports?report=executive_decision">Open the decision report</Link></Button></div>
    </Dialog>
  );
}

/** Introduces the page until a comparison is on screen, then shrinks to a header so the results come first. */
function Intro({ comparing, onNew }: { comparing: number; onNew: () => void }) {
  const about = "Test a decision on a copy of the portfolio before you make it";
  const add = <Button onClick={onNew}><Plus />New scenario</Button>;
  if (comparing) return <div className="flex items-start gap-4"><span className="hidden shrink-0 rounded-[5px] bg-brand-soft p-1 sm:block"><Image src={paths} alt="" sizes="110px" loading="eager" className="h-12 w-auto" /></span><div className="min-w-0 flex-1"><PageHeader title="Scenario Planner" description={about} actions={add} /></div></div>;
  return (
    <header className="mb-6 grid items-center gap-x-8 overflow-hidden rounded-md bg-brand-soft md:grid-cols-[minmax(0,1fr)_minmax(0,380px)]">
      <div className="px-5 py-6 sm:px-7"><h1 className="text-[26px] leading-tight font-semibold tracking-tight">Scenario Planner</h1><p className="mt-1">{about}.</p><p className="mt-3 max-w-md text-muted">Choose up to three saved scenarios to compare with today{"'"}s plan, or start a new one. Live records stay as they are.</p><div className="mt-5">{add}</div></div>
      <Image src={paths} alt="One building with three paths leading to three different outcomes" loading="eager" sizes="380px" className="hidden h-auto w-full px-4 py-3 md:block" />
    </header>
  );
}

function Comparison({ scenarios, baseline, onOpen, onNew }: { scenarios: Scenario[]; baseline: ScenarioResult; onOpen: (id: number) => void; onNew: () => void }) {
  const simple = useSimple(), [shown, setShown] = useState<number[] | null>(null);
  const refresh = useSave(() => Promise.all(scenarios.filter((s) => s.outdated).map((s) => api.post(`/scenarios/${s.id}/recalculate`))), { success: "Scenarios recalculated" });
  const outdated = scenarios.filter((s) => s.outdated);
  const usable = scenarios.filter((s) => s.results), ids = shown ?? usable.filter((s) => s.status === "Draft").slice(0, 3).map((s) => s.id), list = usable.filter((s) => ids.includes(s.id));
  const bars = [{ name: "Today", ...baseline.metrics }, ...list.map((s) => ({ name: shortName(s.name), ...s.results!.metrics }))];
  const fits = list.filter((s) => s.results!.feasible);
  const finding = !list.length ? "" : fits.length === list.length ? "Every scenario shown can be staffed and funded." : fits.length ? `${fits.map((s) => shortName(s.name)).join(" and ")} ${fits.length > 1 ? "fit" : "fits"}. ${list.filter((s) => !s.results!.feasible).map((s) => shortName(s.name)).join(" and ")} would force other work to wait.` : "None of these fit without moving other work.";
  return (
    <>
      <Intro comparing={list.length} onNew={onNew} />
      <div className="space-y-6">
        {outdated.length > 0 && <Notice title="The live plan has changed" action={<Button size="sm" disabled={refresh.isPending} onClick={() => refresh.mutate(undefined)}>{refresh.isPending ? "Recalculating" : "Recalculate"}</Button>}>{outdated.map((s) => shortName(s.name)).join(", ")} {outdated.length > 1 ? "were" : "was"} calculated against an earlier plan. Recalculate before you compare.</Notice>}
        {list.length > 0 && <>
          <Section flush title="Today against the alternatives" note={finding}>
            <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Scenario comparison"><table className="w-full min-w-[720px] text-[13px]">
              <caption className="sr-only">Baseline and scenario comparison</caption>
              <thead><tr className="border-y bg-cloud/70 text-left align-top"><th scope="col" className="px-5 py-3 font-medium text-muted">Measure</th><th scope="col" className="px-3 py-3 text-right font-medium">Today{"'"}s plan</th>{list.map((s) => <th key={s.id} scope="col" className="w-56 px-3 py-3 text-right font-medium"><button type="button" className="text-right hover:underline" onClick={() => onOpen(s.id)}>{s.name}</button></th>)}</tr></thead>
              <tbody>
                <tr className="border-b"><th scope="row" className="px-5 py-2.5 text-left font-normal text-muted">Fits people and budget</th><td className="px-3 py-2.5 text-right"><Badge tone={baseline.feasible ? "good" : "critical"}>{baseline.feasible ? "Fits" : "Does not fit"}</Badge></td>{list.map((s) => <td key={s.id} className="px-3 py-2.5 text-right"><Badge tone={s.results!.feasible ? "good" : "critical"}>{s.results!.feasible ? "Fits" : "Does not fit"}</Badge></td>)}</tr>
                {METRICS.filter((m) => !simple || KEY_METRICS.includes(m.key)).map((m) => <tr key={m.key} className="border-b"><th scope="row" title={m.hint} className="px-5 py-2.5 text-left font-normal text-muted">{m.label}</th><td className="num px-3 py-2.5 text-right">{m.format(baseline.metrics[m.key])}</td>{list.map((s) => { const c = change(m, s.results!.metrics, baseline.metrics); return <td key={s.id} className="num px-3 py-2.5 text-right"><span className="font-medium">{m.format(s.results!.metrics[m.key])}</span>{c && c.text !== "No change" && <span className={`block text-xs ${c.tone}`}>{c.text}</span>}</td>; })}</tr>)}
                <tr><th scope="row" className="px-5 py-2.5 text-left align-top font-normal text-muted">Trade-off</th><td className="px-3 py-2.5 text-right align-top text-muted">None</td>{list.map((s) => <td key={s.id} className="px-3 py-2.5 text-right align-top">{s.results!.postponed.length ? `${s.results!.postponed.map((p) => p.name).join(", ")} would wait. ${s.results!.shortages[0] ?? ""}` : s.results!.metrics.hire_cost > 0 ? `Costs ${money(s.results!.metrics.hire_cost)} more for new capacity` : "No other project has to move"}</td>)}</tr>
              </tbody></table></div>
          </Section>
          <Detail label="Charts of budget, hours and priority">
          <div className="grid gap-6 lg:grid-cols-3">
            <ChartSection title="Budget left" note="After every committed cost">{bars.some((b) => b.budget_remaining !== null) ? <ColumnChart label="Budget left by scenario" data={bars} x="name" series={[{ key: "budget_remaining", label: "Budget left" }]} format={moneyShort} height={200} /> : <Empty title="No budget limit set" />}</ChartSection>
            <ChartSection title="Planning hours used" note={`Of ${number(baseline.metrics.hours_available)} hours available today`}><ColumnChart label="Share of planning hours used by scenario" data={bars} x="name" series={[{ key: "utilization", label: "Hours used" }]} format={(v) => percent(v)} height={200} /></ChartSection>
            <ChartSection title="Priority value delivered" note="Total score of projects that can be kept"><ColumnChart label="Priority value by scenario" data={bars} x="name" series={[{ key: "achievable_value", label: "Priority value" }]} format={(v) => number(v)} height={200} /></ChartSection>
          </div>
          </Detail>
        </>}
        <Section flush title="Saved scenarios" note="Tick up to three to compare">{scenarios.length ? <ul className="divide-y border-t">{scenarios.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center gap-4 px-5 py-3"><input type="checkbox" className="size-4 accent-brand" aria-label={`Compare ${s.name}`} checked={ids.includes(s.id)} disabled={!s.results || (!ids.includes(s.id) && ids.length >= 3)} onChange={(e) => setShown(e.target.checked ? [...ids, s.id] : ids.filter((i) => i !== s.id))} />
            <div className="min-w-0 flex-1"><button type="button" className="text-left font-medium hover:underline" onClick={() => onOpen(s.id)}>{s.name}</button><p className="text-[13px] text-muted">{s.description}</p><p className="text-xs text-muted">Calculated {day(s.calculated_at)} by {s.created_by}</p></div><Status value={s.status} /><Button size="sm" variant="outline" onClick={() => onOpen(s.id)}>Open</Button></li>))}</ul> : <Empty title="No scenarios yet" action={<Button onClick={onNew}>Create the first scenario</Button>}>Test a new project, a hire or a delay without touching live records.</Empty>}</Section>
      </div>
    </>
  );
}

export default function Scenarios() {
  useTitle("Scenario Planner");
  const [applied, setApplied] = useState<string[] | null>(null);
  const url = useUrlState(), me = useMe().data, allowed = !!me?.permissions.includes("scenarios.write");
  const list = useApi<Scenario[]>(allowed ? "/scenarios" : null), base = useApi<ScenarioResult>(allowed ? "/scenarios/baseline" : null);
  if (me && !allowed) return <Section><Empty title="Scenario Planner is not available for your role">It uses organization-wide staffing and financial data.</Empty></Section>;
  const open = url.get("open"), project = url.get("project"), close = () => url.set({ open: null, project: null, new: null });
  return (
    <><Applied changes={applied} onClose={() => { setApplied(null); close(); }} />
    <Load q={base} label="Calculating today's plan">{(b) => <Load q={list}>{(s) => {
      const scenario = s.find((x) => String(x.id) === open);
      if (scenario) return <Editor key={`${scenario.id}-${scenario.calculated_at}`} scenario={scenario} start={[]} baseline={b} onClose={close} onApplied={setApplied} onSaved={() => {}} />;
      if (project || url.get("new")) return <Editor key="new" scenario={null} baseline={b} start={project ? [{ kind: "add_project", params: { existing: true, project_id: Number(project) } }] : []} onClose={close} onApplied={setApplied} onSaved={(id) => url.set({ open: id, project: null, new: null })} />;
      return <Comparison scenarios={s} baseline={b} onOpen={(id) => url.set({ open: id })} onNew={() => url.set({ new: 1 })} />;
    }}</Load>}</Load></>
  );
}
