"use client";
import { useState } from "react";
import { Bookmark, X } from "lucide-react";
import { api } from "@/lib/api";
import { useApi, useSave } from "@/lib/hooks";
import { useSimple } from "@/lib/view";
import { Button, Field, Input } from "./ui/controls";
import { Dialog } from "./ui/overlays";

export function SavedViews({ page, current, apply }: { page: string; current: Record<string, string>; apply: (f: Record<string, string>) => void }) {
  const q = useApi<{ id: number; name: string; filters: Record<string, string> }[]>(`/views/${page}`);
  const [open, setOpen] = useState(false), [name, setName] = useState("");
  const save = useSave(() => api.post("/views", { page, name, filters: current }), { success: "View saved", done: () => { setOpen(false); setName(""); } });
  const remove = useSave((id: number) => api.delete(`/views/${id}`), { success: "View deleted" });
  if (useSimple() && !q.data?.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {q.data?.map((v) => <span key={v.id} className="inline-flex h-8 items-center rounded-[5px] border bg-paper text-[13px]"><button type="button" className="pl-2.5 pr-1 hover:text-brand" onClick={() => apply(v.filters)}>{v.name}</button><button type="button" aria-label={`Delete view ${v.name}`} className="px-1.5 text-muted hover:text-critical" onClick={() => remove.mutate(v.id)}><X className="size-3.5" /></button></span>)}
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}><Bookmark />Save view</Button>
      <Dialog open={open} onOpenChange={setOpen} title="Save this view" description="Keeps the current filters, sorting and layout for you.">
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}><Field label="Name" required><Input required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></Field><div className="mt-5 flex justify-end"><Button type="submit" disabled={save.isPending}>Save</Button></div></form>
      </Dialog>
    </div>
  );
}
