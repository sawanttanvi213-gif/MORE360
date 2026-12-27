"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { addDays, dayShort, daysBetween, monthLong, percent } from "@/lib/format";
import type { ProjectRow } from "@/lib/types";
import { Button } from "./ui/controls";
import { Empty, Health } from "./ui/layout";

const BOARD = ["Proposed", "Under Evaluation", "Approved", "Active", "On Hold", "Completed"];

export function Board({ rows }: { rows: ProjectRow[] }) {
  return (
    <div className="relative flex gap-3 overflow-x-auto p-4" tabIndex={0} role="region" aria-label="Projects by status">
      {BOARD.map((s) => {
        const items = rows.filter((r) => r.status === s), shown = s === "Completed" ? [...items].sort((a, b) => (b.completed_date ?? "").localeCompare(a.completed_date ?? "")).slice(0, 8) : items;
        return (
          <section key={s} aria-label={s} className="w-64 shrink-0 rounded-md bg-cloud">
            <h3 className="flex justify-between px-3 py-2.5 text-[13px] font-medium">{s}<span className="num text-muted">{items.length}</span></h3>
            <ul className="space-y-2 px-2 pb-2">
              {shown.map((r) => <li key={r.id}><Link href={`/projects/${r.id}`} className="block rounded-[5px] border bg-paper p-3 hover:border-line-strong"><span className="block leading-snug font-medium">{r.name}</span><span className="mt-1 block text-xs text-muted">{r.department}, {r.owner ?? "no owner"}</span><span className="mt-2 flex items-center justify-between gap-2">{["Active", "Approved", "On Hold"].includes(s) ? <Health value={r.health} /> : <span className="num text-xs text-muted">{r.score !== null ? `Score ${Math.round(r.score)}` : s === "Completed" ? dayShort(r.completed_date) : "Not scored"}</span>}{s === "Active" && <span className="num text-xs">{percent((r.progress ?? 0) * 100)}</span>}</span></Link></li>)}
              {items.length === 0 && <li className="px-1 py-3 text-[13px] text-muted">None</li>}
              {items.length > shown.length && <li className="px-1 text-xs text-muted">and {items.length - shown.length} earlier</li>}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

export function Timeline({ rows, today }: { rows: ProjectRow[]; today: string }) {
  const [offset, setOffset] = useState(0);
  const start = useMemo(() => { const d = new Date(`${today}T00:00:00Z`); return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - 2 + offset, 1)).toISOString().slice(0, 10); }, [today, offset]);
  const months = Array.from({ length: 9 }, (_, i) => { const d = new Date(`${start}T00:00:00Z`); return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + i, 1)).toISOString().slice(0, 10); });
  const end = (() => { const d = new Date(`${start}T00:00:00Z`); return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 9, 1)).toISOString().slice(0, 10); })();
  const span = daysBetween(start, end), at = (d: string) => Math.max(0, Math.min(100, (daysBetween(start, d) / span) * 100));
  const inView = rows.filter((r) => r.start_date && r.target_date && r.start_date < end && (r.completed_date ?? r.target_date) >= start).sort((a, b) => a.start_date!.localeCompare(b.start_date!));
  return (
    <div>
      <div className="flex items-center justify-between px-5 py-3 text-[13px]"><div className="flex items-center gap-1"><Button size="iconSm" variant="ghost" aria-label="Earlier" onClick={() => setOffset(offset - 3)}><ChevronLeft /></Button><Button size="sm" variant="ghost" onClick={() => setOffset(0)}>Today</Button><Button size="iconSm" variant="ghost" aria-label="Later" onClick={() => setOffset(offset + 3)}><ChevronRight /></Button><span className="ml-2 text-muted">{monthLong(start)} to {monthLong(months[8])}</span></div><span className="hidden text-muted sm:block">Dark part shows progress. The vertical line is today.</span></div>
      {inView.length === 0 ? <Empty title="No dated projects in this period" /> : (
        <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Project timeline"><div className="min-w-[860px]">
          <div className="grid grid-cols-[240px_1fr] border-y bg-cloud/70 text-xs text-muted"><span className="px-5 py-2">Project</span><div className="grid grid-cols-9">{months.map((m) => <span key={m} className="border-l px-2 py-2">{new Date(`${m}T00:00:00Z`).toLocaleDateString("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" })}</span>)}</div></div>
          {inView.map((r) => {
            const last = r.completed_date ?? r.target_date!, left = at(r.start_date!), width = Math.max(at(addDays(last, 1)) - left, 0.8);
            const color = r.health === "At risk" ? "var(--color-critical)" : r.health === "Needs attention" ? "var(--color-warn)" : r.status === "Active" || r.status === "Completed" ? "var(--color-series-1)" : "#8b97ab";
            return (
              <Link key={r.id} href={`/projects/${r.id}`} title={`${dayShort(r.start_date)} to ${dayShort(last)}`} className="grid grid-cols-[240px_1fr] items-center border-b text-[13px] last:border-0 hover:bg-cloud/60">
                <span className="min-w-0 px-5 py-2"><span className="block truncate">{r.name}</span><span className="block truncate text-xs text-muted">{r.status}, {r.owner ?? "no owner"}</span></span>
                <span className="relative block h-full min-h-11" style={{ backgroundImage: "linear-gradient(to right, var(--color-line) 1px, transparent 1px)", backgroundSize: `${100 / 9}% 100%` }}>
                  <span className="absolute top-1/2 h-4 -translate-y-1/2 overflow-hidden rounded-[3px]" style={{ left: `${left}%`, width: `${width}%`, background: `color-mix(in srgb, ${color} 32%, white)` }}><span className="block h-full" style={{ width: `${(r.progress ?? 0) * 100}%`, background: color }} /></span>
                  {today >= start && today < end && <span className="absolute inset-y-0 w-px bg-ink/60" style={{ left: `${at(today)}%` }} />}
                </span>
              </Link>
            );
          })}
        </div></div>
      )}
    </div>
  );
}

export interface CalendarItem { id: string; date: string; title: string; href: string; tone?: "critical" | "muted" }
export function Calendar({ items, today }: { items: CalendarItem[]; today: string }) {
  const [offset, setOffset] = useState(0);
  const base = new Date(`${today}T00:00:00Z`), first = new Date(Date.UTC(base.getUTCFullYear(), base.getUTCMonth() + offset, 1)).toISOString().slice(0, 10);
  const lead = (new Date(`${first}T00:00:00Z`).getUTCDay() + 6) % 7, gridStart = addDays(first, -lead), monthKey = first.slice(0, 7);
  const days = Array.from({ length: 42 }, (_, i) => addDays(gridStart, i)).filter((d, i, a) => i < 35 || a[35].startsWith(monthKey));
  const byDay = useMemo(() => { const m: Record<string, CalendarItem[]> = {}; items.forEach((i) => (m[i.date] ??= []).push(i)); return m; }, [items]);
  return (
    <div>
      <div className="flex items-center gap-1 px-5 py-3"><Button size="iconSm" variant="ghost" aria-label="Previous month" onClick={() => setOffset(offset - 1)}><ChevronLeft /></Button><Button size="iconSm" variant="ghost" aria-label="Next month" onClick={() => setOffset(offset + 1)}><ChevronRight /></Button><h3 aria-live="polite" className="ml-2 font-medium">{monthLong(first)}</h3>{offset !== 0 && <Button size="sm" variant="ghost" onClick={() => setOffset(0)}>Today</Button>}</div>
      <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Calendar"><div className="min-w-[760px]">
        <div className="grid grid-cols-7 border-y bg-cloud/70 text-xs text-muted">{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <span key={d} className="px-2 py-1.5">{d}</span>)}</div>
        <div className="grid grid-cols-7">{days.map((d) => { const list = byDay[d] ?? []; return (
          <div key={d} className={`min-h-24 border-r border-b p-1.5 ${d.startsWith(monthKey) ? "" : "bg-cloud/60 text-muted"}`}>
            <span className={`num mb-1 inline-block min-w-6 rounded px-1 text-center text-xs ${d === today ? "bg-brand font-medium text-white" : "text-muted"}`}>{Number(d.slice(8))}</span>
            {list.slice(0, 3).map((i) => <Link key={i.id} href={i.href} title={i.title} className={`mb-0.5 block truncate rounded-[3px] px-1.5 py-0.5 text-xs hover:underline ${i.tone === "critical" ? "bg-critical-soft text-critical" : i.tone === "muted" ? "bg-[#e9edf3] text-[#465169]" : "bg-brand-soft text-brand"}`}>{i.title}</Link>)}
            {list.length > 3 && <DayMore items={list.slice(3)} />}
          </div>); })}</div>
      </div></div>
    </div>
  );
}
function DayMore({ items }: { items: CalendarItem[] }) {
  const [open, setOpen] = useState(false);
  return open ? <>{items.map((i) => <Link key={i.id} href={i.href} className="mb-0.5 block rounded-[3px] bg-brand-soft px-1.5 py-0.5 text-xs text-brand hover:underline">{i.title}</Link>)}</> : <button type="button" onClick={() => setOpen(true)} className="px-1.5 text-xs text-muted hover:text-ink">{items.length} more</button>;
}
