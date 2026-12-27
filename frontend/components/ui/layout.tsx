import * as React from "react";
import Link from "next/link";
import { AlertTriangle, CircleAlert, CircleCheck, CirclePause, Info, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { PLAIN, useSimple } from "@/lib/view";
import { Button } from "./controls";

export function PageHeader({ title, description, actions, back, icon }: { icon?: React.ReactNode; title: string; description?: React.ReactNode; actions?: React.ReactNode; back?: { href: string; label: string } }) {
  const simple = useSimple(), plain = simple && !back ? PLAIN[title] : undefined, about = plain?.about ?? description;
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        {back && <Link href={back.href} className="mb-1 inline-block text-[13px] text-muted hover:text-ink">{(simple && PLAIN[back.label]?.title) || back.label}</Link>}
        <h1 className={cn("text-[26px] leading-tight font-semibold tracking-tight", icon && "flex items-center gap-2.5")}>{icon}{plain?.title ?? title}</h1>
        {about && <p className="mt-1 max-w-3xl text-muted">{about}</p>}
      </div>
      {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

/** A titled region. `flush` removes inner padding for tables. */
export function Section({ title, note, actions, children, className, flush, id }: { title?: React.ReactNode; note?: React.ReactNode; actions?: React.ReactNode; children: React.ReactNode; className?: string; flush?: boolean; id?: string }) {
  return (
    <section id={id} className={cn("min-w-0 rounded-md border bg-paper", className)}>
      {title && (
        <div className="flex items-start justify-between gap-x-4 px-5 pt-4 pb-3 max-sm:flex-wrap">
          <div className="min-w-0 flex-1 max-sm:basis-full"><h2 className="font-semibold">{title}</h2>{note && <p className="mt-0.5 text-[13px] text-muted">{note}</p>}</div>
          {actions && <div className="no-print -my-1 flex shrink-0 flex-wrap items-center gap-2 max-sm:mt-2">{actions}</div>}
        </div>
      )}
      <div className={cn(flush ? "" : "px-5 pb-5", !title && !flush && "pt-5")}>{children}</div>
    </section>
  );
}

const TONES = { good: "bg-good-soft text-good", warning: "bg-warn-soft text-warn-ink", critical: "bg-critical-soft text-critical", neutral: "bg-[#e9edf3] text-[#465169]", brand: "bg-brand-soft text-brand" };
export type Tone = keyof typeof TONES;
export const Badge = ({ tone = "neutral", children, className }: { tone?: Tone; children: React.ReactNode; className?: string }) => <span className={cn("inline-flex items-center gap-1 rounded-[4px] px-1.5 py-0.5 text-xs font-medium whitespace-nowrap", TONES[tone], className)}>{children}</span>;

const HEALTH: Record<string, [Tone, React.ElementType]> = { "On track": ["good", CircleCheck], "Needs attention": ["warning", AlertTriangle], "At risk": ["critical", CircleAlert], "On Hold": ["neutral", CirclePause] };
export function Health({ value }: { value: string }) {
  const [tone, Icon] = HEALTH[value] ?? ["neutral", null];
  return <Badge tone={tone}>{Icon && <Icon className="size-3" aria-hidden />}{value}</Badge>;
}
const REC: Record<string, Tone> = { Prioritize: "good", "Proceed with Conditions": "brand", Reassess: "warning", Defer: "critical" };
export const Recommendation = ({ value }: { value: string | null }) => value ? <Badge tone={REC[value] ?? "neutral"}>{value}</Badge> : <Badge>Not scored</Badge>;
const STATUS: Record<string, Tone> = { Active: "brand", Approved: "brand", Completed: "good", Done: "good", Blocked: "critical", Cancelled: "neutral", "On Hold": "warning", Accepted: "good", Late: "critical", Live: "brand", Published: "good", Closed: "good" };
export const Status = ({ value }: { value: string }) => <Badge tone={STATUS[value] ?? "neutral"}>{value}</Badge>;
export const SeverityIcon = ({ severity, className }: { severity: string; className?: string }) => {
  const [Icon, color, text] = severity === "critical" ? [CircleAlert, "text-critical", "Critical"] : severity === "warning" ? [AlertTriangle, "text-warn-ink", "Warning"] : [Info, "text-muted", "Information"];
  return <Icon className={cn("size-4 shrink-0", color as string, className)} aria-label={text as string} />;
};

export function Progress({ value, planned, label }: { value: number | null; planned?: number | null; label?: string }) {
  const simple = useSimple();
  if (value === null || value === undefined) return <span className="text-[13px] text-muted">Not tracked</span>;
  const v = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2">
      <div role="progressbar" aria-label={label ?? "Progress"} aria-valuenow={v} aria-valuemin={0} aria-valuemax={100} className="relative h-1.5 w-20 rounded-full bg-line">
        <div className="h-full rounded-full bg-brand" style={{ width: `${v}%` }} />
        {!simple && planned != null && planned > 0 && planned < 1 && <span title={`Planned ${Math.round(planned * 100)}%`} className="absolute -top-0.5 h-2.5 w-0.5 bg-warn-ink" style={{ left: `${planned * 100}%` }} />}
      </div>
      <span className="num w-9 text-[13px]">{v}%</span>
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return <div className="px-5 py-10 text-center"><p className="font-medium">{title}</p>{children && <p className="mx-auto mt-1 max-w-md text-[13px] text-muted">{children}</p>}{action && <div className="mt-4 flex justify-center">{action}</div>}</div>;
}
export const Loading = ({ label = "Loading" }: { label?: string }) => <div role="status" className="flex items-center gap-2 px-5 py-10 text-muted"><Loader2 className="size-4 animate-spin" aria-hidden />{label}</div>;

/** Loading, error and content in one place. */
export function Load<T>({ q, children, label }: { q: { data?: T; error: Error | null; isPending: boolean; refetch: () => unknown }; children: (d: T) => React.ReactNode; label?: string }) {
  if (q.data !== undefined) return <>{children(q.data)}</>;
  if (q.error) return <Empty title="This could not be loaded" action={<Button variant="outline" onClick={() => q.refetch()}>Try again</Button>}>{q.error.message}</Empty>;
  return <Loading label={label} />;
}

/** `main` names the facts that the simple view shows first. The rest are one click away. */
export function Facts({ items, columns = 2, main }: { items: [string, React.ReactNode][]; columns?: 1 | 2 | 3 | 4; main?: string[] }) {
  const simple = useSimple(), [all, setAll] = React.useState(false), short = simple && !!main;
  const cols = { 1: "", 2: "sm:grid-cols-2", 3: "sm:grid-cols-2 lg:grid-cols-3", 4: "sm:grid-cols-2 lg:grid-cols-4" }[columns];
  const shown = short && !all ? items.filter(([k]) => main.includes(k)) : items;
  return <><dl className={cn("grid gap-x-8 gap-y-4", cols)}>{shown.map(([k, v]) => <div key={k} className="min-w-0"><dt className="text-[13px] text-muted">{k}</dt><dd className="mt-0.5 break-words">{v === null || v === undefined || v === "" ? <span className="text-muted">Not recorded</span> : v}</dd></div>)}</dl>{short && <Button size="sm" variant="link" className="mt-3" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show less" : "Show more"}</Button>}</>;
}

/** Headline figures in one strip, divided by hairlines. */
export function Figures({ items }: { items: { label: string; /** Everyday wording for the simple view. */ plain?: string; value: React.ReactNode; note?: React.ReactNode; href?: string; tone?: "critical" | "good" }[] }) {
  const simple = useSimple();
  const cols = ["", "", "sm:grid-cols-2", "sm:grid-cols-3", "grid-cols-2 lg:grid-cols-4", "grid-cols-2 lg:grid-cols-5 [&>*:last-child]:col-span-2 lg:[&>*:last-child]:col-span-1"][Math.min(items.length, 5)];
  return (
    <div className={cn("grid gap-px overflow-hidden rounded-md border bg-line", cols)}>
      {items.map((i) => {
        const body = <><span className="block text-[13px] text-muted">{(simple && i.plain) || i.label}</span><span className={cn("num mt-1 block text-2xl font-semibold tracking-tight", i.tone === "critical" && "text-critical", i.tone === "good" && "text-good", i.value === "Not available" && "text-base font-normal text-muted")}>{i.value}</span>{i.note && <span className="mt-1 block text-xs text-muted">{i.note}</span>}</>;
        return i.href ? <Link key={i.label} href={i.href} className="block bg-paper px-5 py-4 transition-colors hover:bg-cloud">{body}</Link> : <div key={i.label} className="bg-paper px-5 py-4">{body}</div>;
      })}
    </div>
  );
}

export function Notice({ tone = "warning", title, children, action }: { tone?: "warning" | "critical" | "good" | "info"; title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  const c = { warning: "bg-warn-soft", critical: "bg-critical-soft", good: "bg-good-soft", info: "bg-brand-soft" }[tone];
  return <div className={cn("flex flex-wrap items-start justify-between gap-3 rounded-md px-5 py-4", c)}><div className="max-w-3xl min-w-0"><p className="font-medium">{title}</p>{children && <div className="mt-1 text-[13px]">{children}</div>}</div>{action}</div>;
}
