"use client";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { toast } from "sonner";
import { Wordmark } from "@/components/brand";
import { Button, Field, Input } from "@/components/ui/controls";
import { LookupSelect } from "@/components/records";
import { Empty, Load, PageHeader, Section } from "@/components/ui/layout";
import { query } from "@/lib/api";
import { day, money, number, percent } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";

interface Table { columns: { label: string; type: string }[]; rows: any[][] }
interface Report { key: string; title: string; scope: string; from: string; to: string; prepared_on: string; prepared_by: string; data_note: string; sections: { title: string; text: string; metrics: { label: string; value: any; type: string }[]; table: Table | null }[] }
interface Catalogue { reports: { key: string; title: string; description: string; days: number }[]; history: { id: number; report_key: string; title: string; by: string; date: string; params: Record<string, any> }[] }

function show(v: any, type: string): string {
  if (v === null || v === undefined || v === "") return "Not available";
  return type === "money" ? money(v) : type === "percent" ? percent(v, 1) : type === "date" ? day(v) : typeof v === "number" ? number(v, type === "integer" ? 0 : 1) : String(v);
}

export default function Reports() {
  useTitle("Reports");
  const url = useUrlState(), client = useQueryClient(), list = useApi<Catalogue>("/reports"), key = url.get("report") || "weekly_briefing";
  const { on, ready, view, teams } = useFocus(), team = on && view !== "lead" ? teams[0].id : ""; // A team starts on its own figures.
  const other = !team ? /^$/ : teams[0].code === "YOUTH" ? /^marketing_/ : /^youth_/; // The report about the other team is left out.
  const params = { date_from: url.get("from"), date_to: url.get("to"), department_id: url.get("department") || (url.get("project") ? "" : team), project_id: url.get("project") };
  const report = useApi<Report>(ready ? `/reports/${key}` : null, params), [busy, setBusy] = useState("");
  const download = async (format: string) => {
    setBusy(format);
    try {
      const res = await fetch(`/api/reports/${key}${query({ ...params, format })}`);
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? "The export failed.");
      const link = document.createElement("a"); link.href = URL.createObjectURL(await res.blob());
      link.download = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? `${key}.${format}`; link.click(); URL.revokeObjectURL(link.href);
      client.invalidateQueries({ queryKey: ["/reports"] }); toast.success("Report exported");
    } catch (e) { toast.error((e as Error).message); }
    setBusy("");
  };
  return (
    <>
      <PageHeader title="Reports" />
      <div className="grid items-start gap-6 xl:grid-cols-[280px_minmax(0,1fr)]">
        <div className="no-print space-y-6">
          <Section flush title="Choose a report"><Load q={list}>{(d) => <ul className="border-t pb-1">{d.reports.filter((r) => !other.test(r.key)).map((r) => <li key={r.key}><button type="button" aria-current={r.key === key} onClick={() => url.set({ report: r.key })} className={cn("block w-full border-l-2 border-transparent px-5 py-2 text-left hover:bg-cloud", r.key === key && "border-brand bg-brand-soft")}><span className="block font-medium">{r.title}</span><span className="block text-xs text-muted">{r.description}</span></button></li>)}</ul>}</Load></Section>
          <Section title="Period and scope"><div className="space-y-3"><div className="grid grid-cols-2 gap-2"><Field label="From"><Input type="date" value={params.date_from} onChange={(e) => url.set({ from: e.target.value })} /></Field><Field label="To"><Input type="date" value={params.date_to} onChange={(e) => url.set({ to: e.target.value })} /></Field></div><Field label="Department"><LookupSelect table="departments" placeholder="All departments" value={Number(params.department_id) || null} onChange={(v) => url.set({ department: v })} /></Field><Field label="Project"><LookupSelect table="projects" placeholder="All projects" value={Number(params.project_id) || null} onChange={(v) => url.set({ project: v })} /></Field></div></Section>
        </div>
        <div className="min-w-0 space-y-6">
          <Load q={report} label="Preparing the report">{(r) => (
            <Section>
              <div className="flex flex-wrap items-start justify-between gap-4 border-b pb-4"><div><Wordmark className="mb-4" /><h2 className="text-xl font-semibold tracking-tight">{r.title}</h2><p className="mt-1 text-[13px] text-muted">{r.scope}, {day(r.from)} to {day(r.to)}. Prepared {day(r.prepared_on)} for {r.prepared_by}.</p><p className="mt-0.5 text-xs font-medium text-warn-ink">{r.data_note}</p></div><div className="no-print flex gap-1.5">{[["pdf", "PDF"], ["xlsx", "Excel"], ["csv", "CSV"]].map(([f, l]) => <Button key={f} size="sm" variant={f === "pdf" ? "primary" : "outline"} disabled={!!busy} onClick={() => download(f)}><Download />{busy === f ? "Preparing" : l}</Button>)}</div></div>
              <div className="divide-y">{r.sections.map((s, n) => (
                <section key={n} className="py-5 last:pb-0"><h3 className="font-semibold">{s.title}</h3>{s.text && <p className="mt-1 max-w-3xl whitespace-pre-line">{s.text}</p>}
                  {s.metrics.length > 0 && <dl className="mt-3 flex flex-wrap gap-x-10 gap-y-3">{s.metrics.map((m) => <div key={m.label}><dt className="text-[13px] text-muted">{m.label}</dt><dd className="num text-lg font-semibold">{show(m.value, m.type)}</dd></div>)}</dl>}
                  {s.table && (s.table.rows.length ? <div className="relative mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label={s.title}><table className="w-full text-[13px]"><thead><tr className="border-b text-left text-muted">{s.table.columns.map((c) => <th key={c.label} scope="col" className={cn("py-1.5 pr-4 font-medium", ["money", "percent", "integer", "number"].includes(c.type) && "text-right")}>{c.label}</th>)}</tr></thead><tbody>{s.table.rows.map((row, i) => <tr key={i} className="border-b align-top last:border-0">{row.map((v, j) => { const t = s.table!.columns[j].type; return <td key={j} className={cn("num py-1.5 pr-4", ["money", "percent", "integer", "number"].includes(t) && "text-right whitespace-nowrap", t === "date" && "whitespace-nowrap")}>{show(v, t)}</td>; })}</tr>)}</tbody></table></div> : <p className="mt-2 text-[13px] text-muted">Nothing to list in this period.</p>)}
                </section>))}</div>
            </Section>)}</Load>
          <Section flush className="no-print" title="Recently exported"><Load q={list}>{(d) => d.history.length ? <ul className="divide-y border-t">{d.history.map((h) => <li key={h.id} className="flex justify-between gap-4 px-5 py-2 text-[13px]"><span>{h.title} <span className="text-muted">({String(h.params.format).toUpperCase()}, {h.params.scope})</span></span><span className="num text-muted">{h.by}, {day(h.date)}</span></li>)}</ul> : <Empty title="No exports yet" />}</Load></Section>
        </div>
      </div>
    </>
  );
}
