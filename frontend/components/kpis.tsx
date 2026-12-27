"use client";
import { useState } from "react";
import { compact, money, month, monthLong, number, percent } from "@/lib/format";
import type { Change, Kpi } from "@/lib/types";
import { TrendChart } from "./charts";
import { DataTable } from "./table";
import { Badge, Facts, Section } from "./ui/layout";
import { Dialog } from "./ui/overlays";

export const kpiValue = (v: number | null, unit: string) => (v === null || v === undefined ? "Not available" : unit === "USD" ? money(v) : unit === "%" ? percent(v, 1) : `${v >= 1000 ? compact(v) : number(v, 1)}${unit && unit !== "count" ? ` ${unit}` : ""}`);
const Delta = ({ c }: { c: Change | null }) => c?.percent == null ? <span className="text-muted">Not enough data</span> : <span className={c.improved === null ? "" : c.improved ? "text-good" : "text-critical"}>{c.percent > 0 ? "+" : ""}{c.percent.toFixed(1)}%</span>;

export function KpiTable({ kpis, title = "Performance indicators" }: { kpis: Kpi[]; title?: string }) {
  const [open, setOpen] = useState<Kpi | null>(null), met = kpis.filter((k) => k.target_met).length, measured = kpis.filter((k) => k.target_met !== null).length;
  return (
    <>
      <Section flush title={title} note={measured ? `${met} of ${measured} measured indicators meet their target. Select one for its definition and history.` : undefined}>
        <DataTable caption={title} rows={kpis} rowKey={(k) => k.id} onRow={setOpen} empty="No indicators defined yet" columns={[
          { key: "name", label: "Indicator", render: (k) => <div className="min-w-48"><button type="button" onClick={() => setOpen(k)} className="text-left font-medium hover:underline">{k.name}</button><span className="block text-xs text-muted">{k.department ?? "Organization"}</span></div> }, { key: "actual", label: "Latest", numeric: true, sortable: false, render: (k) => kpiValue(k.actual, k.unit) }, { key: "target", label: "Target", numeric: true, sortable: false, render: (k) => kpiValue(k.target, k.unit) },
          { key: "target_met", label: "Result", value: (k) => (k.target_met === null ? null : k.target_met ? 1 : 0), render: (k) => k.target_met === null ? <Badge>Not measured</Badge> : k.target_met ? <Badge tone="good">Met</Badge> : <Badge tone="warning">Not met</Badge> }, { key: "trend", label: "Trend", render: (k) => k.trend ?? "Not enough data" },
          { key: "mom", label: "Month on month", detail: true, numeric: true, sortable: false, render: (k) => <Delta c={k.mom} /> }, { key: "qoq", label: "Quarter on quarter", detail: true, numeric: true, sortable: false, render: (k) => <Delta c={k.qoq} /> }, { key: "yoy", label: "Year on year", detail: true, numeric: true, sortable: false, render: (k) => <Delta c={k.yoy} /> },
        ]} />
      </Section>
      <Dialog side open={!!open} onOpenChange={(o) => !o && setOpen(null)} title={open?.name ?? ""} description={open?.definition}>
        {open && <div className="space-y-6">{open.history.length > 1 && <TrendChart label={`${open.name} over time`} data={open.history} x="period" tick={month} format={(v) => kpiValue(v, open.unit === "points" || open.unit === "days" ? "" : open.unit)} series={[{ key: "value", label: open.name }]} reference={open.target === null ? undefined : { value: open.target, label: "Target" }} />}
          <Facts items={[["Formula", open.formula], ["Data source", open.data_source], ["Baseline", kpiValue(open.baseline, open.unit)], ["Target", kpiValue(open.target, open.unit)], ["Latest", open.period ? `${kpiValue(open.actual, open.unit)} in ${monthLong(open.period)}` : "Not measured"], ["Progress from baseline to target", open.progress_to_target === null ? "Not available" : percent(open.progress_to_target)], ["Benchmark", open.benchmark === null ? "None available" : `${kpiValue(open.benchmark, open.unit)} (${open.benchmark_source})`], ["Good direction", open.direction], ["Frequency", open.frequency], ["Owner", open.owner], ["Strategic objective", open.objective]]} /></div>}
      </Dialog>
    </>
  );
}
