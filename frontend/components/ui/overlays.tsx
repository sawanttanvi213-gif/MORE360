"use client";
import * as React from "react";
import { Dialog as D, DropdownMenu as M, Tabs as T, Tooltip as TT } from "radix-ui";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSimple } from "@/lib/view";

/** `side` opens as a sheet from the right for longer forms. */
export function Dialog({ open, onOpenChange, title, description, children, side, wide }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: React.ReactNode; side?: boolean; wide?: boolean }) {
  // Dialogs are opened from ordinary buttons, so remember which one to return focus to.
  const opener = React.useRef<HTMLElement | null>(null);
  React.useLayoutEffect(() => { if (open) opener.current = document.activeElement as HTMLElement | null; }, [open]);
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="animate-appear fixed inset-0 z-40 bg-ink/30" />
        <D.Content onCloseAutoFocus={(e) => { e.preventDefault(); if (opener.current?.isConnected) opener.current.focus(); }} aria-describedby={description ? undefined : ""} className={cn("fixed z-50 flex flex-col bg-paper shadow-xl", side ? "animate-slide inset-y-0 right-0 w-full max-w-xl border-l" : cn("animate-appear top-1/2 left-1/2 max-h-[90dvh] w-[calc(100vw-2rem)] -translate-x-1/2 -translate-y-1/2 rounded-md border", wide ? "max-w-3xl" : "max-w-lg"))}>
          <div className="flex items-start justify-between gap-4 border-b px-6 py-4">
            <div><D.Title className="text-lg font-semibold">{title}</D.Title>{description && <D.Description className="mt-0.5 text-[13px] text-muted">{description}</D.Description>}</div>
            <D.Close aria-label="Close" className="rounded p-1 text-muted hover:bg-cloud"><X className="size-4" /></D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}

export function Tabs({ value, onChange, items, label }: { value: string; onChange: (v: string) => void; items: { key: string; label: string; count?: number; /** Kept behind "More" in the simple view. */ extra?: boolean }[]; label: string }) {
  const simple = useSimple(), [all, setAll] = React.useState(false);
  const shown = simple && !all ? items.filter((i) => !i.extra || i.key === value) : items, hidden = items.length - shown.length;
  const list = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => { const el = list.current?.querySelector<HTMLElement>("[data-state=active]"); if (el && list.current) list.current.scrollLeft = el.offsetLeft - 24; }, [value]);
  return (
    <T.Root value={value} onValueChange={onChange} className={hidden ? "flex items-end border-b" : undefined}>
      <T.List ref={list} aria-label={label} className={cn("no-print relative flex gap-x-[18px] overflow-x-auto overflow-y-hidden", hidden ? "min-w-0" : "border-b")}>
        {shown.map((i) => (
          <T.Trigger key={i.key} value={i.key} aria-controls="main" className="shrink-0 border-b-2 border-transparent pt-1 pb-2.5 text-[13.5px] text-muted transition-colors hover:text-ink data-[state=active]:border-brand data-[state=active]:font-medium data-[state=active]:text-ink">
            {i.label}{i.count !== undefined && <span className="num ml-1.5 text-xs text-muted">{i.count}</span>}
          </T.Trigger>
        ))}
      </T.List>
      {hidden > 0 && <button type="button" className="no-print ml-[18px] shrink-0 pt-1 pb-3 text-[13.5px] text-brand hover:underline" onClick={() => setAll(true)}>{hidden} more</button>}
    </T.Root>
  );
}

export const TooltipProvider = TT.Provider;
export function Tip({ text, children }: { text: React.ReactNode; children: React.ReactNode }) {
  return (
    <TT.Root><TT.Trigger asChild>{children}</TT.Trigger>
      <TT.Portal><TT.Content sideOffset={6} className="animate-appear z-50 max-w-72 rounded bg-ink px-2.5 py-1.5 text-xs leading-relaxed text-white">{text}</TT.Content></TT.Portal>
    </TT.Root>
  );
}

export function Menu({ trigger, items }: { trigger: React.ReactNode; items: { label: string; onSelect: () => void; danger?: boolean; disabled?: boolean }[] }) {
  return (
    <M.Root><M.Trigger asChild>{trigger}</M.Trigger>
      <M.Portal><M.Content align="end" sideOffset={4} className="animate-appear z-50 min-w-44 rounded-md border bg-paper p-1 shadow-lg">
        {items.map((i) => <M.Item key={i.label} disabled={i.disabled} onSelect={i.onSelect} className={cn("cursor-pointer rounded px-2.5 py-1.5 text-sm outline-none data-disabled:cursor-default data-disabled:opacity-40 data-highlighted:bg-cloud", i.danger && "text-critical")}>{i.label}</M.Item>)}
      </M.Content></M.Portal>
    </M.Root>
  );
}
