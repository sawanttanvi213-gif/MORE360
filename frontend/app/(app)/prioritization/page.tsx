"use client";
import { Ellipsis } from "lucide-react";
import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { QuadrantChart, Legend } from "@/components/charts";
import { EvaluateDialog, OverrideDialog } from "@/components/evaluation";
import { Optimizer } from "@/components/optimizer";
import { type Column, DataTable } from "@/components/table";
import { Button, Select, Slider } from "@/components/ui/controls";
import { Badge, Empty, Load, Notice, PageHeader, Recommendation, Section, Status } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { Menu, Tabs } from "@/components/ui/overlays";
import { api } from "@/lib/api";
import { day, hours, money, number, percent, plural } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useMe, useSave, useTitle, useUrlState } from "@/lib/hooks";
import type { RankedProject, Ranking } from "@/lib/types";
import { useSimple } from "@/lib/view";

const GROUPS = ["Under Evaluation", "Active"];
const median = (v: number[]) => { const s = [...v].sort((a, b) => a - b); return s.length ? (s[Math.floor((s.length - 1) / 2)] + s[Math.ceil((s.length - 1) / 2)]) / 2 : 0; };

/** Several projects can share one position. Spread them slightly so each stays visible and clickable. */
function spread<T extends { x: number; y: number }>(points: T[], dx: number, dy: number): T[] {
  const seen: Record<string, number> = {};
  return points.map((p) => { const k = `${p.x.toFixed(2)}|${p.y.toFixed(2)}`, n = (seen[k] = (seen[k] ?? -1) + 1); if (!n) return p; const ring = Math.ceil(n / 8), a = (n % 8) * (Math.PI / 4); return { ...p, x: p.x + Math.cos(a) * dx * ring, y: p.y + Math.sin(a) * dy * ring }; });
}

function Matrices({ data }: { data: Ranking }) {
  const router = useRouter(), go = (id: number) => router.push(`/projects/${id}?tab=decisions`);
  const group = (p: RankedProject) => (p.status === "Active" || p.status === "Approved" ? 0 : p.status === "On Hold" ? 2 : 1);
  const legend = [{ key: "a", label: "Active or approved" }, { key: "b", label: "Proposed or under evaluation" }, { key: "c", label: "On hold" }];
  const effort = data.projects.filter((p) => p.impact && p.effort_hours !== null), mid = median(effort.map((p) => p.effort_hours!)), top = Math.max(...effort.map((p) => p.effort_hours!), 100) * 1.08;
  const quick = effort.filter((p) => p.impact! >= 4 && p.effort_hours! <= mid);
  const drains = effort.filter((p) => p.impact! <= 2 && p.effort_hours! > mid);
  return (
    <div className="space-y-6">
      <Section title="Impact against effort" note={`${plural(quick.length, "project")} with high impact for below-median effort${drains.length ? `, ${drains.length} with low impact for above-median effort` : ""}`}>
        <Legend items={legend} />
        <QuadrantChart label="Impact against remaining effort" xLabel="Remaining effort, hours" yLabel="Expected impact" yTicks={[1, 2, 3, 4, 5]} xDomain={[0, Math.ceil(top / 100) * 100]} yDomain={[0.5, 5.5]} xMid={mid} yMid={3} corners={["High impact, low effort", "High impact, high effort", "Low impact, low effort", "Low impact, high effort"]} xFormat={(v) => number(v)} onPick={go}
          data={spread(effort.map((p) => ({ id: p.project_id, name: p.name, x: p.effort_hours!, y: p.impact!, group: group(p), note: `Score ${number(p.score)}, impact ${p.impact} of 5, ${number(p.effort_hours)} hours` })), top * 0.014, 0.12)} />
        <p className="text-xs text-muted">Projects with the same position are drawn next to each other. The vertical line is the median effort.</p>
      </Section>
      <Section title="Strategic alignment against priority score" note="Projects at the lower right are well aligned but held back by another criterion, such as resources or cost">
        <Legend items={legend} />
        <QuadrantChart label="Strategic alignment against priority score" xLabel="Strategic alignment" yLabel="Priority score" xTicks={[1, 2, 3, 4, 5]} xDomain={[0.5, 5.5]} yDomain={[0, 100]} xMid={3} yMid={data.thresholds.proceed} corners={["Less aligned, high score", "Aligned, high score", "Less aligned, low score", "Aligned, low score"]} yFormat={(v) => number(v)} onPick={go}
          data={spread(data.projects.map((p) => ({ id: p.project_id, name: p.name, x: p.alignment!, y: p.score!, group: group(p), note: `Alignment ${p.alignment} of 5, score ${number(p.score)}, ${p.recommendation}` })), 0.1, 0)} />
      </Section>
    </div>
  );
}

function WeightPanel({ data, draft, setDraft }: { data: Ranking; draft: Record<string, number>; setDraft: (w: Record<string, number> | null) => void }) {
  const me = useMe().data;
  const total = Object.values(draft).reduce((s, v) => s + v, 0);
  const save = useSave(() => api.put("/prioritization/weights", { weights: Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, v / 100])) }), { success: "Weights saved for everyone", done: () => setDraft(null) });
  return (
    <Section title="Criteria weights" note="Move a slider to preview the ranking. Nothing is saved until you choose to.">
      <div className="space-y-4">{data.criteria.map((c) => <Slider key={c.key} label={c.name} value={draft[c.key]} min={0} max={60} step={5} format={(v) => `${v}%`} onChange={(v) => setDraft({ ...draft, [c.key]: v })} />)}</div>
      <p className={`num mt-4 text-[13px] ${total === 100 ? "text-muted" : "text-critical"}`}>{total === 100 ? "Total 100%" : `Total ${total}%. It needs to be 100% to update the ranking.`}</p>
      <div className="mt-3 flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => setDraft(null)}>Reset</Button>{total !== 100 && <Button size="sm" variant="outline" onClick={() => { const keys = Object.keys(draft); if (!total) return; const v = keys.map((k) => Math.round((draft[k] / total) * 20) * 5); v[v.indexOf(Math.max(...v))] += 100 - v.reduce((a, b) => a + b, 0); setDraft(Object.fromEntries(keys.map((k, i) => [k, v[i]]))); }}>Scale to 100%</Button>}{me?.permissions.includes("weights.write") && <Button size="sm" disabled={total !== 100 || !data.preview || save.isPending} onClick={() => save.mutate(undefined)}>Save for everyone</Button>}</div>
    </Section>
  );
}

function Compare({ ids, all, setIds }: { ids: number[]; all: RankedProject[]; setIds: (i: number[]) => void }) {
  const q = useApi<any>(ids.length >= 2 ? `/prioritization/compare?${ids.map((i) => `ids=${i}`).join("&")}` : null);
  return (
    <div className="space-y-6">
      <Section title="Choose projects" note="Between two and five"><div className="flex flex-wrap gap-2">{[...ids, ...(ids.length < 5 ? [0] : [])].map((id, i) => <Select key={i} aria-label={`Project ${i + 1}`} className="w-64" value={id || ""} onChange={(e) => { const v = Number(e.target.value); setIds(v ? (id ? ids.map((x) => (x === id ? v : x)) : [...ids, v]) : ids.filter((x) => x !== id)); }}><option value="">{id ? "Remove" : "Add a project"}</option>{all.map((p) => <option key={p.project_id} value={p.project_id} disabled={p.project_id !== id && ids.includes(p.project_id)}>{p.name}</option>)}</Select>)}</div></Section>
      {ids.length < 2 ? <Section><Empty title="Choose at least two projects">You can also select projects in the ranking and open the comparison from there.</Empty></Section> : <Load q={q}>{(d) => (
        <>
          <Section flush title="Side by side"><div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison"><table className="w-full min-w-[640px] text-[13px]"><thead><tr className="border-y bg-cloud/70 text-left"><th scope="col" className="px-5 py-2 font-medium text-muted">Measure</th>{d.projects.map((p: any) => <th key={p.project_id} scope="col" className="px-3 py-2 font-medium"><Link className="hover:underline" href={`/projects/${p.project_id}?tab=decisions`}>{p.name}</Link></th>)}</tr></thead><tbody>
            {([["Priority score", (p: any) => <span className="num font-semibold">{number(p.score)}</span>], ["Recommendation", (p: any) => <Recommendation value={p.recommendation} />], ...d.criteria.map((c: any) => [`${c.name} (${percent(c.weight * 100)})`, (p: any) => { const best = Math.max(...d.projects.map((x: any) => x.scores[c.key] ?? 0)); return <span title={c.rubric[p.scores[c.key]]} className={`num ${p.scores[c.key] === best ? "font-medium text-good" : ""}`}>{p.scores[c.key] ? `${p.scores[c.key]} of 5` : "Not scored"}</span>; }]), ["Status", (p: any) => <Status value={p.status} />], ["Objective", (p: any) => p.objective ?? "None"], ["Further cost", (p: any) => money(p.forward_cost)], ["Remaining work", (p: any) => hours(p.remaining_hours)], ["Needed a week", (p: any) => hours(p.weekly_hours)], ["Target", (p: any) => day(p.target)]] as [string, (p: any) => React.ReactNode][]).map(([label, render]) => <tr key={label} className="border-b last:border-0"><th scope="row" className="px-5 py-2 text-left font-normal text-muted">{label}</th>{d.projects.map((p: any) => <td key={p.project_id} className="num px-3 py-2">{render(p)}</td>)}</tr>)}
          </tbody></table></div></Section>
          <Section title="Why one ranks higher"><ul className="space-y-4">{d.pairs.map((p: any) => <li key={p.a + p.b}><p className="max-w-3xl">{p.explanation}</p></li>)}</ul></Section>
        </>)}</Load>}
    </div>
  );
}

function Sensitivity() {
  const [change, setChange] = useState(0.5);
  const q = useApi<any>("/prioritization/sensitivity", { change });
  return (
    <Load q={q}>{(d) => { const firm = d.stability.filter((s: any) => s.top_share >= 0.9).length; return (
      <div className="space-y-6">
        <Section flush title="How stable is the top five?" note={d.stability.length ? `${firm} of the top ${d.top_n} stay in the top ${d.top_n} in at least 90% of ${d.draws} random variations of the weights` : undefined}>
          <DataTable caption="Ranking stability" rows={d.stability} rowKey={(r: any) => r.project_id} pageSize={15} empty={d.note ?? "Not enough scored projects"} columns={[{ key: "rank", label: "Rank", numeric: true, className: "w-16" }, { key: "name", label: "Project", render: (r: any) => <Link className="font-medium hover:underline" href={`/projects/${r.project_id}?tab=decisions`}>{r.name}</Link> }, { key: "best_rank", label: "Range of ranks", numeric: true, render: (r: any) => r.best_rank === r.worst_rank ? r.best_rank : `${r.best_rank} to ${r.worst_rank}` }, { key: "top_share", label: `In the top ${d.top_n}`, numeric: true, render: (r: any) => percent(r.top_share * 100) }]} />
        </Section>
        <Section flush title="Which weight matters most?" note="Each weight is raised and lowered on its own while the others are scaled to keep the total at 100%" actions={<Select aria-label="Size of change" className="h-8 w-44 text-[13px]" value={change} onChange={(e) => setChange(Number(e.target.value))}><option value={0.2}>Change by 20%</option><option value={0.5}>Change by 50%</option><option value={1}>Change by 100%</option></Select>}>
          <DataTable caption="Weight sensitivity" rows={d.criteria} rowKey={(r: any) => `${r.key}${r.to}`} columns={[{ key: "name", label: "Criterion" }, { key: "to", label: "Weight", numeric: true, render: (r: any) => `${percent(r.from * 100)} to ${percent(r.to * 100, 1)}` }, { key: "average_rank_change", label: "Average rank change", numeric: true, render: (r: any) => number(r.average_rank_change, 1) }, { key: "largest_change", label: "Largest change", numeric: true }, { key: "most_affected", label: "Most affected" }, { key: "top_group_changes", label: `Changes in top ${d.top_n}`, numeric: true }]} />
        </Section>
      </div>); }}</Load>
  );
}

export default function Prioritization() {
  useTitle("Strategic Prioritization");
  const simple = useSimple(), focus = useFocus(), url = useUrlState(), me = useMe().data, tab = url.get("tab") || "ranking";
  const [draft, setDraft] = useState<Record<string, number> | null>(null), [picked, setPicked] = useState<number[]>([]);
  const [evaluating, setEvaluating] = useState<RankedProject | null>(null), [overriding, setOverriding] = useState<RankedProject | null>(null), [open, setOpen] = useState<number | null>(null);
  const valid = draft && Object.values(draft).reduce((s, v) => s + v, 0) === 100;
  const q = useApi<Ranking>("/prioritization", valid ? { weights: Object.entries(draft).map(([k, v]) => `${k}:${v / 100}`).join(",") } : undefined);
  const ids = useMemo(() => url.get("ids").split(",").map(Number).filter(Boolean), [url]);
  const canOptimize = me?.permissions.includes("optimizer.run") && me.finance_scope === "all";
  return (
    <>
      <PageHeader title="Strategic Prioritization" description="Six weighted criteria, scored 1 to 5, give each project a score out of 100. Scores inform decisions and never make them." />
      <div className="mb-6"><Tabs label="Prioritization sections" value={tab} onChange={(v) => url.set({ tab: v === "ranking" ? null : v })} items={[{ key: "ranking", label: "Ranking" }, { key: "matrix", label: "Matrices", extra: true }, { key: "compare", label: "Compare" }, { key: "sensitivity", label: "Sensitivity", extra: true }, ...(canOptimize ? [{ key: "optimizer", label: "Portfolio optimizer", extra: true }] : [])]} /></div>
      {tab === "sensitivity" ? <Sensitivity /> : <Load q={q}>{(d) => {
        if (tab === "matrix") return d.projects.length ? <Matrices data={d} /> : <Section><Empty title="No scored projects yet" /></Section>;
        if (tab === "compare") return <Compare ids={ids} all={d.projects} setIds={(i) => url.set({ ids: i.join(",") })} />;
        if (tab === "optimizer" && canOptimize) return <Optimizer candidates={d.projects} />;
        const within = (p: RankedProject) => !focus.on || focus.area(p.department_id, p.name) !== null, projects = d.projects.filter(within), unscored = d.unscored.filter(within);
        const names = Object.fromEntries(d.criteria.map((c) => [c.key, c.name]));
        const weights = draft ?? Object.fromEntries(d.criteria.map((c) => [c.key, Math.round(c.saved_weight * 100)]));
        const columns: Column<RankedProject>[] = [
          { key: "_pick", detail: true, label: "", sortable: false, className: "w-8", render: (p) => <input type="checkbox" aria-label={`Select ${p.name} to compare`} className="size-4 accent-brand" checked={picked.includes(p.project_id)} disabled={!picked.includes(p.project_id) && picked.length >= 5} onChange={(e) => setPicked(e.target.checked ? [...picked, p.project_id] : picked.filter((i) => i !== p.project_id))} /> },
          { key: "rank", label: "Rank", numeric: true, render: (p) => <>{p.rank}{d.preview && p.rank_change !== 0 && <span className={`ml-1 text-xs ${p.rank_change > 0 ? "text-good" : "text-critical"}`}>{p.rank_change > 0 ? `up ${p.rank_change}` : `down ${-p.rank_change}`}</span>}</> },
          { key: "name", label: "Project", render: (p) => (
            <div className="min-w-60"><Link href={`/projects/${p.project_id}?tab=decisions`} className="font-medium hover:underline">{p.name}</Link><span className="block text-xs text-muted">{p.department}, {p.status.toLowerCase()}</span>
              {open === p.project_id && <ul className="mt-2 max-w-md space-y-1.5 border-t pt-2">{p.breakdown.map((b) => <li key={b.key} className="text-xs"><span className="flex justify-between gap-3"><span>{names[b.key]}</span><span className="num text-muted">{b.score} of 5, {number(b.points, 1)} of {number(b.max_points, 1)}</span></span><span aria-hidden className="mt-0.5 block h-1.5 rounded-[2px] bg-[#e6ebf2]"><span className="block h-full rounded-[2px] bg-series-1" style={{ width: `${b.max_points ? ((b.points ?? 0) / b.max_points) * 100 : 0}%` }} /></span></li>)}</ul>}
            </div>) },
          { key: "score", label: "Score", numeric: true, render: (p) => <span className="text-base font-semibold">{number(p.score)}</span> },
          { key: "recommendation", label: "Recommendation", render: (p) => <><Recommendation value={p.recommendation} />{p.override && <span className="mt-0.5 block text-xs text-muted">Set by leadership, score says {p.calculated}</span>}</> },
          { key: "effort_hours", label: "Effort left", detail: true, numeric: true, render: (p) => hours(p.effort_hours) },
          { key: "_menu", label: "", sortable: false, className: "text-right whitespace-nowrap", render: (p) => <><Button size="sm" variant="ghost" aria-expanded={open === p.project_id} onClick={() => setOpen(open === p.project_id ? null : p.project_id)}>{open === p.project_id ? "Hide" : "Details"}</Button><Menu trigger={<Button size="sm" variant="ghost" aria-label={`More actions for ${p.name}`}><Ellipsis /></Button>} items={[...(me?.permissions.includes("evaluation.write") && (me.scope === "all" || me.department_id === p.department_id) ? [{ label: "Evaluate again", onSelect: () => setEvaluating(p) }] : []), ...(me?.permissions.includes("override.write") ? [{ label: "Override recommendation", onSelect: () => setOverriding(p) }] : []), { label: "Open project", onSelect: () => window.location.assign(`/projects/${p.project_id}`) }]} /></> },
        ];
        return (
          <div className={simple ? "space-y-6" : "grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_270px]"}>
            <div className="min-w-0 space-y-6">
              {d.preview && <Notice tone="info" title="Preview with changed weights">Rank changes are shown against the saved weights.</Notice>}
              <Section flush title="Ranked portfolio" note={focus.on ? `Marketing, MOREtv and Youth. The rank is among all ${d.projects.length} projects.` : `${plural(d.projects.length, "project")}. ${GROUPS.map((g) => `${d.projects.filter((p) => p.status === g).length} ${g.toLowerCase()}`).join(", ")}.`} actions={!simple && <Button size="sm" variant="outline" disabled={picked.length < 2} onClick={() => url.set({ tab: "compare", ids: picked.join(",") })}>Compare selected{picked.length > 0 && ` (${picked.length})`}</Button>}>
                <DataTable caption="Ranked projects" columns={columns} rows={projects} rowKey={(p) => p.project_id} empty="No scored projects yet" emptyText="Propose a project and evaluate it to start the ranking." />
              </Section>
              {unscored.length > 0 && <Section flush title="Not ranked yet" note="Every criterion needs a score"><ul className="divide-y border-t">{unscored.map((p) => <li key={p.project_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3"><span><Link href={`/projects/${p.project_id}`} className="font-medium hover:underline">{p.name}</Link><span className="block text-[13px] text-muted">{p.department}, missing {p.missing.length} of {d.criteria.length} scores</span></span><span className="flex items-center gap-2"><Badge>{p.status}</Badge>{me?.permissions.includes("evaluation.write") && (me.scope === "all" || me.department_id === p.department_id) && <Button size="sm" variant="outline" onClick={() => setEvaluating(p)}>Evaluate</Button>}</span></li>)}</ul></Section>}
            </div>
            <Detail label="Change how much each part of the score counts"><WeightPanel data={d} draft={weights} setDraft={setDraft} /></Detail>
          </div>
        );
      }}</Load>}
      {evaluating && <EvaluateDialog projectId={evaluating.project_id} name={evaluating.name} open onClose={() => setEvaluating(null)} />}
      {overriding && <OverrideDialog projectId={overriding.project_id} name={overriding.name} open onClose={() => setOverriding(null)} />}
    </>
  );
}
