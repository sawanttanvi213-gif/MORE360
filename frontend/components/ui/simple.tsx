"use client";
import { useState } from "react";
import { ChevronDown, ChevronUp, SlidersHorizontal } from "lucide-react";
import { useSimple } from "@/lib/view";
import { Button } from "./controls";

/** Shown at once in the full view. In the simple view it waits behind one button that says what is inside. */
export function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  const simple = useSimple(), [open, setOpen] = useState(false);
  if (!simple) return <>{children}</>;
  return (
    <>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="no-print flex w-full items-center justify-between gap-4 rounded-md border bg-paper px-5 py-3 text-left hover:border-brand">
        <span><span className="block font-medium">{open ? "Hide more detail" : "Show more detail"}</span><span className="block text-[13px] text-muted">{label}</span></span>
        {open ? <ChevronUp className="size-4 shrink-0 text-brand" aria-hidden /> : <ChevronDown className="size-4 shrink-0 text-brand" aria-hidden />}
      </button>
      {open && children}
    </>
  );
}

/** Filters stay out of the way in the simple view until they are wanted or already in use. */
export function Filters({ active, children, className }: { active: boolean; children: React.ReactNode; className?: string }) {
  const simple = useSimple(), [open, setOpen] = useState(false);
  if (!simple || active || open) return <>{children}</>;
  return <div className={className ?? "no-print mb-4"}><Button size="sm" variant="outline" onClick={() => setOpen(true)}><SlidersHorizontal />Filter</Button></div>;
}
