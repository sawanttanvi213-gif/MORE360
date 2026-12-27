"use client";
import { useEffect, useId, useState } from "react";
import Link from "next/link";
import { Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, LabelList, Line, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { cn } from "@/lib/utils";
import { Button } from "./ui/controls";
import { Section } from "./ui/layout";

export const SERIES = ["var(--color-series-1)", "var(--color-series-2)", "var(--color-series-3)", "var(--color-series-4)"];
const AXIS = { tick: { fontSize: 12, fill: "#55617a" }, tickLine: false, axisLine: false } as const;
const GRID = <CartesianGrid vertical={false} stroke="#e6ebf2" />;
export interface SeriesDef { key: string; label: string; color?: string; dashed?: boolean }

/** Chart region with a table of the same numbers behind one button. */
export function ChartSection({ title, note, legend, table, children, actions, className }: { title: string; note?: React.ReactNode; legend?: SeriesDef[]; table?: { head: string[]; rows: (string | number)[][] }; children: React.ReactNode; actions?: React.ReactNode; className?: string }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Section title={title} note={note} className={className} actions={<>{actions}{table && <Button size="sm" variant="ghost" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>{asTable ? "Show chart" : "Show table"}</Button>}</>}>
      {asTable && table ? (
        <div className="relative max-h-80 overflow-auto" tabIndex={0} role="region" aria-label={`${title}, table`}>
          <table className="w-full text-[13px]"><thead><tr className="border-b text-muted">{table.head.map((h, i) => <th key={h} scope="col" className={cn("py-1.5 font-medium", i ? "text-right" : "text-left")}>{h}</th>)}</tr></thead>
            <tbody>{table.rows.map((r, n) => <tr key={n} className="border-b last:border-0">{r.map((c, i) => <td key={i} className={cn("num py-1.5", i ? "text-right" : "text-left")}>{c}</td>)}</tr>)}</tbody></table>
        </div>
      ) : <>{legend && legend.length > 1 && <Legend items={legend} />}{children}</>}
    </Section>
  );
}

export const Legend = ({ items }: { items: SeriesDef[] }) => (
  <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted">{items.map((s, i) => <li key={s.key} className="flex items-center gap-1.5"><span aria-hidden className={s.dashed ? "inline-block w-4 border-t-2 border-dashed" : "inline-block size-2.5 rounded-[2px]"} style={s.dashed ? { borderColor: s.color ?? SERIES[i] } : { background: s.color ?? SERIES[i] }} />{s.label}</li>)}</ul>
);

function TipBox({ active, payload, label, series, format, labelFormat }: any) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <div className="rounded border bg-paper px-3 py-2 text-xs shadow-md">
      <p className="mb-1 font-medium">{labelFormat ? labelFormat(label, row) : label}</p>
      {series.map((s: SeriesDef, i: number) => { const v = row[s.key]; return v == null ? null : <p key={s.key} className="num flex justify-between gap-4"><span className="flex items-center gap-1.5 text-muted"><span className="size-2 rounded-[2px]" style={{ background: s.color ?? SERIES[i] }} />{s.label}</span><span>{Array.isArray(v) ? v.map(format).join(" to ") : format(v)}</span></p>; })}
    </div>
  );
}

/** Category labels are slanted on narrow screens so that they stay readable. */
function useCategoryAxis(count: number) {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const q = window.matchMedia("(max-width: 640px)"), update = () => setNarrow(q.matches);
    update();
    q.addEventListener("change", update);
    return () => q.removeEventListener("change", update);
  }, []);
  return narrow && count > 3 ? { interval: 0, angle: -40, textAnchor: "end" as const, height: 78 } : {};
}
const Reference = ({ label }: { label: string }) => <p className="mt-2 text-xs text-muted">Dashed line: {label.charAt(0).toLowerCase() + label.slice(1)}</p>;

const Frame = ({ height, label, children }: { height: number; label: string; children: React.ReactElement }) => <div role="img" aria-label={label} style={{ height }}><ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 480, height }}>{children}</ResponsiveContainer></div>;

/** One line per series; optional forecast band given as [low, high] under `bandKey`. */
export function TrendChart({ data, x, series, format, tick, height = 220, label, reference, bandKey, tooltipSeries, domain, connect }: { connect?: boolean; data: any[]; x: string; series: SeriesDef[]; format: (v: number) => string; tick?: (v: any) => string; height?: number; label: string; reference?: { value: number; label: string }; bandKey?: string; tooltipSeries?: SeriesDef[]; domain?: [number | string, number | string] }) {
  return (
    <><Frame height={height} label={label}>
      <ComposedChart data={data} margin={{ top: 12, right: 12, left: 0, bottom: 0 }} accessibilityLayer>
        {GRID}
        <XAxis dataKey={x} tickFormatter={tick} minTickGap={24} {...AXIS} />
        <YAxis tickFormatter={format} width={58} domain={domain} {...AXIS} />
        <Tooltip content={<TipBox series={tooltipSeries ?? series} format={format} labelFormat={tick} />} cursor={{ stroke: "#c3cddc" }} />
        {reference && <ReferenceLine y={reference.value} stroke="#55617a" strokeDasharray="4 3" />}
        {bandKey && <Area dataKey={bandKey} stroke="none" fill={SERIES[0]} fillOpacity={0.14} isAnimationActive={false} connectNulls={false} />}
        {series.map((s, i) => <Line key={s.key} dataKey={s.key} stroke={s.color ?? SERIES[i]} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} dot={data.length < 9 || connect ? { r: 3, strokeWidth: 0, fill: s.color ?? SERIES[i] } : false} activeDot={{ r: 4 }} isAnimationActive={false} connectNulls={!!connect} />)}
      </ComposedChart>
    </Frame>{reference && <Reference label={reference.label} />}</>
  );
}

export function ColumnChart({ data, x, series, format, tick, height = 240, label, stacked, onPick, reference }: { data: any[]; x: string; series: SeriesDef[]; format: (v: number) => string; tick?: (v: any) => string; height?: number; label: string; stacked?: boolean; onPick?: (row: any) => void; reference?: { value: number; label: string } }) {
  const slant = useCategoryAxis(data.length);
  return (
    <><Frame height={height} label={label}>
      <BarChart data={data} margin={{ top: 12, right: 8, left: 0, bottom: 0 }} barGap={2} accessibilityLayer>
        {GRID}
        <XAxis dataKey={x} tickFormatter={tick} interval={data.length > 8 ? "preserveStartEnd" : 0} {...AXIS} {...(data.length > 8 ? {} : slant)} />
        <YAxis tickFormatter={format} width={58} {...AXIS} />
        <Tooltip content={<TipBox series={series} format={format} labelFormat={tick} />} cursor={{ fill: "#f1f5fa" }} />
        {reference && <ReferenceLine y={reference.value} stroke="#55617a" strokeDasharray="4 3" />}
        {series.map((s, i) => <Bar key={s.key} dataKey={s.key} fill={s.color ?? SERIES[i]} maxBarSize={24} stackId={stacked ? "a" : undefined} stroke={stacked ? "#fff" : undefined} strokeWidth={stacked ? 1 : 0} radius={stacked && i < series.length - 1 ? 0 : [4, 4, 0, 0]} isAnimationActive={false} onClick={onPick ? (d: any) => onPick(d.payload ?? d) : undefined} cursor={onPick ? "pointer" : undefined} />)}
      </BarChart>
    </Frame>{reference && <Reference label={reference.label} />}</>
  );
}

/** Totals sit on the axis; changes float from the running total. */
export function Waterfall({ data, format, label }: { data: { name: string; value: number; kind: string }[]; format: (v: number) => string; label: string }) {
  const slant = useCategoryAxis(data.length);
  let run = 0;
  const rows = data.map((d) => {
    if (d.kind === "total") { run = d.value; return { ...d, range: [Math.min(0, d.value), Math.max(0, d.value)] }; }
    const from = run; run += d.value;
    return { ...d, range: [Math.min(from, run), Math.max(from, run)] };
  });
  return (
    <Frame height={260} label={label}>
      <BarChart data={rows} margin={{ top: 24, right: 8, left: 0, bottom: 0 }} accessibilityLayer>
        {GRID}
        <XAxis dataKey="name" interval={0} {...AXIS} {...slant} /><YAxis tickFormatter={format} width={58} {...AXIS} />
        <ReferenceLine y={0} stroke="#c3cddc" />
        <Tooltip content={<TipBox series={[{ key: "value", label: "Amount" }]} format={format} />} cursor={{ fill: "#f1f5fa" }} />
        <Bar dataKey="range" maxBarSize={56} radius={4} isAnimationActive={false}>
          {rows.map((r) => <Cell key={r.name} fill={r.kind === "total" ? "#101d3b" : r.value < 0 ? "#d08a1d" : "#365fb0"} />)}
          <LabelList dataKey="value" position="top" formatter={(v: any) => format(v)} style={{ fontSize: 12, fill: "#101d3b" }} />
        </Bar>
      </BarChart>
    </Frame>
  );
}

export function QuadrantChart({ data, xLabel, yLabel, xMid, yMid, corners, xFormat = String, yFormat = String, xDomain, yDomain, onPick, label, height = 420, xTicks, yTicks }: {
  xTicks?: number[]; yTicks?: number[];
  data: { id: number; name: string; x: number; y: number; group: number; note: string; ring?: boolean }[]; xLabel: string; yLabel: string; xMid: number; yMid: number; corners: [string, string, string, string]; xFormat?: (v: number) => string; yFormat?: (v: number) => string; xDomain: [number, number]; yDomain: [number, number]; onPick: (id: number) => void; label: string; height?: number;
}) {
  const id = useId();
  return (
    <div className="relative">
      <Frame height={height} label={label}>
        <ScatterChart margin={{ top: 28, right: 20, left: 4, bottom: 28 }} accessibilityLayer>
          <CartesianGrid stroke="#eef2f7" />
          <XAxis type="number" dataKey="x" domain={xDomain} ticks={xTicks} tickFormatter={xFormat} allowDataOverflow {...AXIS} label={{ value: xLabel, position: "insideBottom", offset: -14, fontSize: 12, fill: "#55617a" }} />
          <YAxis type="number" dataKey="y" domain={yDomain} ticks={yTicks} tickFormatter={yFormat} width={52} allowDecimals={false} {...AXIS} label={{ value: yLabel, angle: -90, position: "insideLeft", fontSize: 12, fill: "#55617a", style: { textAnchor: "middle" } }} />
          <ZAxis range={[90, 90]} />
          <ReferenceLine x={xMid} stroke="#c3cddc" /><ReferenceLine y={yMid} stroke="#c3cddc" />
          <Tooltip cursor={false} content={({ active, payload }: any) => active && payload?.length ? <div className="max-w-64 rounded border bg-paper px-3 py-2 text-xs shadow-md"><p className="font-medium">{payload[0].payload.name}</p><p className="text-muted">{payload[0].payload.note}</p></div> : null} />
          <Scatter key={id} data={data} isAnimationActive={false} onClick={(d: any) => onPick((d.payload ?? d).id)} cursor="pointer">{data.map((d) => <Cell key={d.id} fill={SERIES[d.group]} stroke={d.ring ? "#101d3b" : "#fff"} strokeWidth={2} />)}</Scatter>
        </ScatterChart>
      </Frame>
      {(["top-1 left-16", "top-1 right-6", "bottom-14 left-16", "bottom-14 right-6"] as const).map((pos, i) => <span key={pos} className={cn("pointer-events-none absolute text-xs text-muted", pos)}>{corners[i]}</span>)}
    </div>
  );
}

/** Ranked magnitudes as plain rows. Easier to read and to click than a chart for up to about a dozen items. */
export function BarRows({ items, format, max, label, reference }: { items: { name: string; value: number; href?: string; note?: string; tone?: "critical" | "warning"; planned?: number }[]; format: (v: number) => string; max?: number; label: string; reference?: number }) {
  const top = max ?? Math.max(...items.map((i) => Math.max(i.value, i.planned ?? 0)), 1);
  return (
    <ul aria-label={label} className="space-y-3">
      {items.map((i) => {
        const body = (
          <>
            <span className="flex items-baseline justify-between gap-3 text-[13px]"><span className="truncate">{i.name}</span><span className="num shrink-0">{format(i.value)}{i.note && <span className="ml-2 text-muted">{i.note}</span>}</span></span>
            <span aria-hidden className="relative mt-1 block h-2.5 rounded-[3px] bg-[#e6ebf2]">
              <span className="block h-full rounded-[3px]" style={{ width: `${Math.max(0, Math.min(100, (i.value / top) * 100))}%`, background: i.tone === "critical" ? "var(--color-critical)" : i.tone === "warning" ? "var(--color-warn)" : "var(--color-series-1)" }} />
              {(i.planned ?? reference) !== undefined && <span className="absolute -top-0.5 h-3.5 w-0.5 bg-ink" style={{ left: `${Math.min(100, ((i.planned ?? reference)! / top) * 100)}%` }} />}
            </span>
          </>
        );
        return <li key={i.name}>{i.href ? <Link href={i.href} className="-mx-2 block rounded px-2 py-1 hover:bg-cloud">{body}</Link> : body}</li>;
      })}
    </ul>
  );
}
