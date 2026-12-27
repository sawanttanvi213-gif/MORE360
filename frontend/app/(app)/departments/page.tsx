"use client";
import Image from "next/image";
import Link from "next/link";
import { AlertTriangle, ArrowRight, Building2, CircleCheck, CircleMinus } from "lucide-react";
import { DEPARTMENT_ART } from "@/components/brand";
import { Badge, Load, PageHeader } from "@/components/ui/layout";
import { percent, plural } from "@/lib/format";
import { COMING_SOON, useFocus } from "@/lib/focus";
import { useApi, useTitle } from "@/lib/hooks";

interface DepartmentCard { id: number; code: string; name: string; description: string; active: number; people: number; utilization: number | null; attention: number }

function State({ d }: { d: DepartmentCard }) {
  if (d.attention) return <Badge tone="warning"><AlertTriangle className="size-3" aria-hidden />{d.attention} {d.attention === 1 ? "needs" : "need"} attention</Badge>;
  if ((d.utilization ?? 0) > 100) return <Badge tone="warning"><AlertTriangle className="size-3" aria-hidden />Over capacity</Badge>;
  if (!d.active) return <Badge><CircleMinus className="size-3" aria-hidden />No active work</Badge>;
  return <Badge tone="good"><CircleCheck className="size-3" aria-hidden />On track</Badge>;
}

export default function Departments() {
  useTitle("Department Workspaces");
  const q = useApi<DepartmentCard[]>("/departments"), focus = useFocus();
  return (
    <>
      <PageHeader title="Department Workspaces" description="Choose a department to see its projects, people and results" />
      <Load q={q}>{(list) => (
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{list.filter((d) => !focus.on || focus.teams.some((t) => t.id === d.id)).map((d, i) => {
          const art = DEPARTMENT_ART[d.code];
          return (
            <li key={d.id}>
              <Link href={`/departments/${d.code.toLowerCase()}`} className="group flex h-full flex-col overflow-hidden rounded-md border bg-paper transition-colors hover:border-brand">
                <span className="flex aspect-[16/10] items-center justify-center bg-brand-soft px-4 py-2">
                  {art ? <Image src={art.src} alt={art.alt} loading={i < 4 ? "eager" : "lazy"} sizes="(min-width: 1280px) 320px, (min-width: 640px) 50vw, 100vw" className="size-full object-contain" /> : <Building2 className="size-10 text-sky" aria-hidden />}
                </span>
                <span className="flex flex-1 flex-col p-4">
                  <span className="flex items-start justify-between gap-3"><span className="text-base leading-snug font-semibold group-hover:text-brand">{d.name}</span><ArrowRight aria-hidden className="mt-1 size-4 shrink-0 text-brand transition-transform group-hover:translate-x-0.5" /></span>
                  <span className="mt-0.5 text-[13px] text-muted">{d.description}</span>
                  <span className="mt-auto flex flex-wrap items-center justify-between gap-1.5 pt-4 lg:flex-col lg:items-start"><span className="num font-medium">{plural(d.active, "active project")}</span><State d={d} /></span>
                  <span className={`num mt-1 text-[13px] ${(d.utilization ?? 0) > 100 ? "text-critical" : "text-muted"}`}>{plural(d.people, "person", "people")}, {percent(d.utilization)} of hours planned</span>
                </span>
              </Link>
            </li>
          );
        })}
        {COMING_SOON.filter((s) => !list.some((d) => d.code === s.code)).map((s) => {
          const art = DEPARTMENT_ART[s.code];
          return (
            <li key={s.code} className="flex flex-col overflow-hidden rounded-md border border-dashed bg-paper">
              <span className="flex aspect-[16/10] items-center justify-center bg-cloud px-4 py-2"><Image src={art.src} alt={art.alt} loading="lazy" sizes="(min-width: 1280px) 320px, (min-width: 640px) 50vw, 100vw" className="size-full object-contain opacity-60" /></span>
              <span className="flex flex-1 flex-col items-start gap-2 p-4"><span className="text-base leading-snug font-semibold">{s.name}</span><Badge>Coming soon</Badge></span>
            </li>
          );
        })}</ul>
      )}</Load>
    </>
  );
}
