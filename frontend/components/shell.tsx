"use client";
import { useEffect, useLayoutEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Bell, ChevronDown, Menu as MenuIcon, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { api } from "@/lib/api";
import { dayShort } from "@/lib/format";
import { useApi, useMe, useSave } from "@/lib/hooks";
import { NAV, navFor, type NavItem } from "@/lib/nav";
import type { Me } from "@/lib/types";
import { cn } from "@/lib/utils";
import { onlySimple, setView, useSimple } from "@/lib/view";
import { InsightsIcon, Wordmark } from "./brand";
import { Button } from "./ui/controls";
import { Dialog, Menu, Tip } from "./ui/overlays";
import { Empty, Load, SeverityIcon } from "./ui/layout";

const inside = (href: string, path: string) => (href === "/" ? path === "/" : path.startsWith(href));

function NavLinks({ items, narrow, onNavigate }: { items: NavItem[]; narrow?: boolean; onNavigate?: () => void }) {
  const path = usePathname(), simple = useSimple();
  return (
    <ul className="space-y-0.5">
      {items.map((i) => {
        const active = inside(i.href, path), label = (simple && i.plain) || i.label;
        const link = <Link href={i.href} onClick={onNavigate} aria-label={narrow ? label : undefined} aria-current={active ? "page" : undefined} className={cn("flex items-center gap-2.5 rounded-[5px] px-2.5 py-[7px] text-[13.5px] text-ink/80 transition-colors hover:bg-cloud hover:text-ink", narrow && "justify-center px-0", active && "bg-brand-soft font-medium text-brand hover:bg-brand-soft hover:text-brand")}>{i.icon ? <i.icon className="size-4 shrink-0" aria-hidden /> : <InsightsIcon size={20} className="-mx-0.5" />}{!narrow && label}</Link>;
        return <li key={i.href}>{narrow ? <Tip text={label}>{link}</Tip> : link}</li>;
      })}
    </ul>
  );
}

function Nav({ me, narrow, onNavigate }: { me: Me; narrow?: boolean; onNavigate?: () => void }) {
  const path = usePathname(), simple = useSimple(), [more, setMore] = useState(false);
  const allowed = (items: NavItem[]) => navFor(me, items);
  const every = allowed(NAV.flatMap((g) => g.items)), tools = every.filter((i) => i.tool), open = narrow || more || tools.some((i) => inside(i.href, path));
  if (simple) return (
    <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 pt-2 pb-6">
      <NavLinks items={every.filter((i) => !i.tool)} narrow={narrow} onNavigate={onNavigate} />
      {tools.length > 0 && <div className="mt-4 border-t pt-3">
        {!narrow && <button type="button" aria-expanded={open} onClick={() => setMore(!open)} className="mb-1 flex w-full items-center justify-between rounded-[5px] px-2.5 py-[7px] text-[13.5px] text-muted hover:bg-cloud hover:text-ink">More tools<ChevronDown aria-hidden className={cn("size-3.5 transition-transform", open && "rotate-180")} /></button>}
        {open && <NavLinks items={tools} narrow={narrow} onNavigate={onNavigate} />}
      </div>}
    </nav>
  );
  return (
    <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 pb-6">
      {NAV.map((g) => {
        const items = allowed(g.items);
        return items.length > 0 && (
          <div key={g.label} className="mt-5 first:mt-2">
            {narrow ? <div className="mx-2 mb-2 border-t" /> : <p className="mb-1 px-2.5 text-xs text-muted">{g.label}</p>}
            <NavLinks items={items} narrow={narrow} onNavigate={onNavigate} />
          </div>
        );
      })}
    </nav>
  );
}

function ViewSwitch() {
  const simple = useSimple();
  return (
    <div role="group" aria-label="How much to show" className="hidden rounded-[5px] border p-0.5 text-[13px] sm:flex">
      {([["simple", "Simple"], ["full", "Full"]] as const).map(([key, label]) => { const on = simple === (key === "simple"); return <button key={key} type="button" aria-pressed={on} onClick={() => setView(key)} className={cn("rounded-[4px] px-2.5 py-1", on ? "bg-brand-soft font-medium text-brand" : "text-muted hover:text-ink")}>{label}<span className="sr-only"> view</span></button>; })}
    </div>
  );
}

const Mark = ({ narrow }: { narrow?: boolean }) => <Link href="/" aria-label="MORE360, Executive Overview" className={cn("flex h-14 shrink-0 items-center", narrow ? "justify-center" : "px-5")}><Wordmark markOnly={narrow} /></Link>;

function Notifications() {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const q = useApi<{ unread: number; items: { id: number; severity: string; title: string; body: string; link: string; date: string; read: boolean }[] }>("/notifications");
  const read = useSave((ids: number[] | null) => api.post("/notifications/read", ids ?? []));
  const unread = q.data?.unread ?? 0;
  return (
    <>
      <button type="button" aria-label={`Notifications, ${unread} unread`} onClick={() => setOpen(true)} className="relative rounded-[5px] p-2 hover:bg-brand-soft"><Bell className="size-[18px]" />{unread > 0 && <span className="num absolute top-0.5 right-0.5 min-w-4 rounded-full bg-critical px-1 text-center text-[10px] leading-4 font-medium text-white">{unread}</span>}</button>
      <Dialog side open={open} onOpenChange={setOpen} title="Notifications">
        {unread > 0 && <Button size="sm" variant="outline" className="mb-3" disabled={read.isPending} onClick={() => read.mutate(null)}>Mark all as read</Button>}
        <Load q={q}>{(d) => d.items.length === 0 ? <Empty title="No notifications">Reminders and alerts from automation rules appear here.</Empty> : (
          <ul className="divide-y">{d.items.map((n) => (
            <li key={n.id}><button type="button" onClick={() => { if (!n.read) read.mutate([n.id]); setOpen(false); if (n.link) router.push(n.link); }} className={cn("flex w-full gap-3 px-1 py-3 text-left hover:bg-cloud", n.read && "opacity-65")}>
              <SeverityIcon severity={n.severity} className="mt-0.5" /><span className="min-w-0 flex-1"><span className={cn("block", !n.read && "font-medium")}>{n.title}</span>{n.body && <span className="block text-[13px] text-muted">{n.body}</span>}</span><span className="num shrink-0 text-xs text-muted">{dayShort(n.date)}</span>
            </button></li>))}</ul>
        )}</Load>
      </Dialog>
    </>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const me = useMe(), client = useQueryClient(), path = usePathname(), simple = useSimple();
  const fixed = me.data?.workspace.more_departments === false;
  useLayoutEffect(() => onlySimple(fixed), [fixed]);
  const [narrow, setNarrow] = useState(false), [drawer, setDrawer] = useState(false);
  useEffect(() => { setNarrow(localStorage.getItem("more360-nav") === "narrow"); }, []);
  useEffect(() => { document.querySelector("main")?.scrollTo?.(0, 0); }, [path]);
  const toggle = () => { setNarrow(!narrow); localStorage.setItem("more360-nav", narrow ? "wide" : "narrow"); };
  const signOut = async () => { await api.post("/auth/logout"); client.clear(); window.location.assign("/login"); };
  return (
    <Load q={me} label="Opening your workspace">{(user) => (
      <div className="flex min-h-dvh">
        <a href="#main" className="sr-only z-50 rounded bg-paper px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2">Skip to content</a>
        <aside className={cn("no-print sticky top-0 hidden h-dvh shrink-0 flex-col border-r bg-paper lg:flex", narrow ? "w-16" : "w-60")}>
          <Mark narrow={narrow} /><Nav me={user} narrow={narrow} />
          <button type="button" onClick={toggle} aria-label={narrow ? "Expand navigation" : "Collapse navigation"} className="flex h-11 items-center gap-2 border-t px-5 text-[13px] text-muted hover:text-ink">{narrow ? <PanelLeftOpen className="size-4" /> : <><PanelLeftClose className="size-4" />Collapse</>}</button>
        </aside>
        {drawer && <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation" onKeyDown={(e) => e.key === "Escape" && setDrawer(false)}>
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-ink/40" onClick={() => setDrawer(false)} />
          <div className="relative flex h-full w-64 flex-col bg-paper"><Mark /><Nav me={user} onNavigate={() => setDrawer(false)} /></div>
        </div>}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="no-print sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-paper px-4 lg:px-8">
            <button type="button" aria-label="Open navigation" className="rounded p-2 hover:bg-brand-soft lg:hidden" onClick={() => setDrawer(true)}><MenuIcon className="size-5" /></button>
            <p className="min-w-0 flex-1 truncate text-[13px] text-muted">{user.workspace.is_demo ? <><span className="font-medium text-warn-ink">Demonstration workspace.</span><span className="hidden sm:inline"> All people, projects and figures are synthetic.</span></> : user.workspace.name}</p>
            {!fixed && <ViewSwitch />}
            <Notifications />
            <Menu trigger={<button type="button" className="flex items-center gap-2 rounded-[5px] px-2 py-1.5 text-left hover:bg-brand-soft"><span className="hidden leading-tight sm:block"><span className="block text-[13px] font-medium">{user.name}</span><span className="block text-xs text-muted">{(fixed && user.title) || user.role_name}</span></span><span className="sm:hidden"><UserInitials name={user.name} /></span><ChevronDown className="size-3.5 text-muted" /></button>} items={[...(fixed ? [] : [{ label: simple ? "Switch to full view" : "Switch to simple view", onSelect: () => setView(simple ? "full" : "simple") }]), { label: "Sign out", onSelect: signOut }]} />
          </header>
          <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 outline-none lg:px-8 lg:py-8">{children}</main>
        </div>
      </div>
    )}</Load>
  );
}
const UserInitials = ({ name }: { name: string }) => <span className="flex size-7 items-center justify-center rounded-full bg-brand text-xs font-medium text-white">{name.split(" ").map((w) => w[0]).slice(0, 2).join("")}</span>;
