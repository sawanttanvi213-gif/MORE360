"use client";
import Link from "next/link";
import { day, money, number, percent, plural } from "@/lib/format";
import type { ScenarioMetrics, ScenarioResult } from "@/lib/types";
import { BarRows } from "./charts";
import { DataTable } from "./table";
import { Notice, Section } from "./ui/layout";

export const METRICS: { key: keyof ScenarioMetrics; label: string; format: (v: number | null) => string; better?: "up" | "down"; hint?: string }[] = [
  { key: "projects", label: "Projects committed", format: (v) => number(v) }, { key: "projects_postponed", label: "Projects that must wait", format: (v) => number(v), better: "down" }, { key: "projects_delayed", label: "Projects finishing late", format: (v) => number(v), better: "down" },
  { key: "utilization", label: "Share of planning hours used", format: (v) => percent(v) }, { key: "unmet_hours", label: "Hours nobody can cover", format: (v) => number(v), better: "down" }, { key: "total_cost", label: "Further cost", format: (v) => money(v), better: "down" }, { key: "hire_cost", label: "of which new hires", format: (v) => money(v), better: "down" },
  { key: "budget_remaining", label: "Budget left", format: (v) => (v === null ? "No limit set" : money(v)), better: "up" }, { key: "achievable_value", label: "Priority value delivered", format: (v) => number(v), better: "up", hint: "Sum of priority scores of the projects that can be kept" },
];

export function change(m: (typeof METRICS)[number], now: ScenarioMetrics, base: ScenarioMetrics) {
  const a = now[m.key], b = base[m.key];
  if (a === null || b === null) return null;
  const d = a - b;
  if (Math.abs(d) < 0.5) return { text: "No change", tone: "text-muted" };
  const good = m.better && (m.better === "up") === d > 0;
  return { text: `${d > 0 ? "+" : "-"}${m.key === "utilization" ? `${Math.abs(d).toFixed(0)} points` : m.format(Math.abs(d))}`, tone: !m.better ? "text-muted" : good ? "text-good" : "text-critical" };
}

export function ScenarioResults({ result, baseline, stale }: { result: ScenarioResult; baseline: ScenarioResult; stale?: boolean }) {
  const late = result.timeline.filter((t) => t.delay_weeks > 0), base = Object.fromEntries(baseline.skills.map((s) => [s.skill, s.load ?? 0]));
  return (
    <div className={`space-y-6 transition-opacity ${stale ? "opacity-60" : ""}`} aria-busy={stale}>
      <Notice tone={result.feasible ? "good" : "critical"} title={result.feasible ? "This plan fits" : "This plan does not fit"}>
        <p>{result.message}</p>{result.shortages.length > 0 && <ul className="mt-1 list-disc pl-5">{result.shortages.map((s) => <li key={s}>{s}</li>)}</ul>}
      </Notice>
      <Section flush title="Effect against today's plan"><DataTable caption="Effect against baseline" rows={METRICS} rowKey={(m) => m.key} columns={[
        { key: "label", label: "Measure", sortable: false, render: (m) => <span title={m.hint}>{m.label}</span> }, { key: "b", label: "Today", numeric: true, sortable: false, render: (m) => m.format(baseline.metrics[m.key]) }, { key: "s", label: "Scenario", numeric: true, sortable: false, render: (m) => <span className="font-medium">{m.format(result.metrics[m.key])}</span> },
        { key: "d", label: "Change", numeric: true, sortable: false, render: (m) => { const c = change(m, result.metrics, baseline.metrics); return c ? <span className={c.tone}>{c.text}</span> : ""; } },
      ]} /></Section>
      {result.postponed.length > 0 && <Section flush title="What would have to wait" note="The smallest loss of priority value that makes the rest fit"><DataTable caption="Projects to postpone" rows={result.postponed} rowKey={(r) => r.project_id} columns={[{ key: "name", label: "Project", render: (r) => r.project_id > 0 ? <Link className="font-medium hover:underline" href={`/projects/${r.project_id}`}>{r.name}</Link> : <span className="font-medium">{r.name}</span> }, { key: "department", label: "Department" }, { key: "score", label: "Score", numeric: true, render: (r) => number(r.score) }, { key: "weekly_hours", label: "Hours a week freed", numeric: true, render: (r) => number(r.weekly_hours) }]} /></Section>}
      {late.length > 0 && <Section flush title="Projected delays if nothing is postponed" note={plural(late.length, "project")}><DataTable caption="Projected delays" rows={late} rowKey={(r) => r.project_id} columns={[{ key: "name", label: "Project" }, { key: "target", label: "Target", render: (r) => <span className="num">{day(r.target)}</span> }, { key: "projected", label: "Projected", render: (r) => <span className="num text-critical">{day(r.projected)}</span> }, { key: "staffed_share", label: "Work that can be staffed", numeric: true, render: (r) => percent(r.staffed_share * 100) }]} /></Section>}
      <Section title="Pressure on skills" note="Needed hours as a share of the hours of people with each skill, averaged over the period. Busy weeks can be tighter. The dark mark is today's plan."><BarRows label="Skill load" max={100} format={(v) => percent(v)} items={[...result.skills].filter((s) => s.needed > 0).sort((a, b) => (b.load ?? 0) - (a.load ?? 0)).slice(0, 8).map((s) => ({ name: s.skill, value: s.load ?? 0, planned: base[s.skill] ?? 0, tone: (s.load ?? 0) > 95 ? "critical" as const : undefined }))} /></Section>
      {result.metrics.named_overallocated_hours > 0 && <p className="text-[13px] text-muted">Named assignments still put {number(result.metrics.named_overallocated_hours)} hours on people beyond their available time. The scenario checks whether the team as a whole can cover the work, so those assignments would need to be redistributed.</p>}
    </div>
  );
}
