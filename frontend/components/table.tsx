"use client";
import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSimple } from "@/lib/view";
import { Button } from "./ui/controls";
import { Empty } from "./ui/layout";

export interface Column<T> { key: string; label: string; render?: (r: T) => React.ReactNode; value?: (r: T) => string | number | null | undefined; numeric?: boolean; sortable?: boolean; className?: string; /** Left out of the simple view. */ detail?: boolean }

/** Sortable table. Rows without a value always sort last. `sort` can be controlled so it can live in the address. */
export function DataTable<T>({ columns: every, rows, rowKey, caption, sort: controlled, onSort, empty = "Nothing to show", emptyText, pageSize = 50, onRow, footer }: {
  columns: Column<T>[]; rows: T[]; rowKey: (r: T) => string | number; caption: string; sort?: string; onSort?: (s: string) => void; empty?: string; emptyText?: string; pageSize?: number; onRow?: (r: T) => void; footer?: React.ReactNode;
}) {
  const simple = useSimple(), columns = simple ? every.filter((c) => !c.detail) : every, step = simple ? Math.min(pageSize, 10) : pageSize;
  const [own, setOwn] = useState("");
  const [extra, setExtra] = useState(0), shown = step + extra;
  const sort = controlled ?? own, setSort = onSort ?? setOwn;
  const desc = sort.startsWith("-"), key = desc ? sort.slice(1) : sort;
  const sorted = useMemo(() => {
    const col = every.find((c) => c.key === key);
    if (!col) return rows;
    const get = col.value ?? ((r: T) => (r as Record<string, any>)[col.key]);
    return [...rows].sort((a, b) => {
      const x = get(a), y = get(b);
      if (x == null || x === "") return y == null || y === "" ? 0 : 1;
      if (y == null || y === "") return -1;
      const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "en", { numeric: true });
      return desc ? -c : c;
    });
  }, [rows, key, desc, every]);
  if (!rows.length) return <Empty title={empty}>{emptyText}</Empty>;
  return (
    <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full text-left text-[13px]">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-y bg-cloud/70">
            {columns.map((c, i) => {
              const active = key === c.key, can = c.sortable !== false && c.label !== "";
              return (
                <th key={c.key} scope="col" aria-sort={active ? (desc ? "descending" : "ascending") : undefined} className={cn("px-3 py-2 font-medium whitespace-nowrap text-muted", i === 0 && "pl-5", i === columns.length - 1 && "pr-5", c.numeric && "text-right")}>
                  {can ? <button type="button" onClick={() => setSort(active && !desc ? `-${c.key}` : active ? "" : c.key)} className={cn("inline-flex items-center gap-1 hover:text-ink", active && "text-ink")}>{c.label}{active && (desc ? <ArrowDown className="size-3" /> : <ArrowUp className="size-3" />)}</button> : c.label || <span className="sr-only">Actions</span>}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.slice(0, shown).map((r) => (
            <tr key={rowKey(r)} onClick={onRow ? (e) => { if (!(e.target as HTMLElement).closest("a,button,input,select,label")) onRow(r); } : undefined} className={cn("border-b last:border-0 hover:bg-cloud/60", onRow && "cursor-pointer")}>
              {columns.map((c, i) => <td key={c.key} className={cn("px-3 py-2.5 align-middle", i === 0 && "pl-5", i === columns.length - 1 && "pr-5", c.numeric && "num text-right whitespace-nowrap", c.className)}>{c.render ? c.render(r) : ((r as Record<string, any>)[c.key] ?? <span className="text-muted">None</span>)}</td>)}
            </tr>
          ))}
        </tbody>
        {footer && <tfoot className="border-t font-medium">{footer}</tfoot>}
      </table>
      {sorted.length > shown && <div className="flex items-center justify-between border-t px-5 py-3 text-[13px] text-muted"><span>Showing {shown} of {sorted.length}</span><Button size="sm" variant="outline" onClick={() => setExtra(extra + (simple ? 20 : pageSize))}>Show more</Button></div>}
    </div>
  );
}
