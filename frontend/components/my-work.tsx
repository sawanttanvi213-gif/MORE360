"use client";
import { useState } from "react";
import Link from "next/link";
import { ColumnChart } from "@/components/charts";
import { TaskSheet, TaskTable } from "@/components/tasks";
import { Empty, Figures, Load, PageHeader, Progress, Section } from "@/components/ui/layout";
import { Detail } from "@/components/ui/simple";
import { Tabs } from "@/components/ui/overlays";
import { day, dayShort, hours, number } from "@/lib/format";
import { useApi, useMe, useUrlState } from "@/lib/hooks";
import type { Task, WeekCell } from "@/lib/types";

interface Mine { linked: boolean; today: Task[]; overdue: Task[]; upcoming: Task[]; waiting_on_others: Task[]; others_waiting_on_me: Task[]; follow_ups: Task[]; projects: { id: number; name: string; status: string; progress: number | null; target_date: string | null; owner: boolean; next_action: string }[]; workload: WeekCell[]; recent: { id: number; summary: string; user: string; date: string; project_id: number }[]; admin_items: { id: number; title: string; due_date: string }[]; open_tasks: number }

export function MyWork({ header = true }: { header?: boolean }) {
  const url = useUrlState(), me = useMe().data, q = useApi<Mine>("/my-workspace");
  const [draft, setDraft] = useState<any>(null);
  return (
    <>
      {header && <PageHeader title="My Workspace" description={me && `${me.name}, ${day(me.today)}`} />}
      <Load q={q}>{(d) => {
        if (!d.linked) return <Section><Empty title="Your account is not linked to a person">An administrator can link it under Settings, Users.</Empty></Section>;
        const tabs = [{ key: "today", label: "Today", rows: d.today }, { key: "overdue", label: "Overdue", rows: d.overdue }, { key: "upcoming", label: "Next 14 days", rows: d.upcoming }, { key: "waiting", label: "Waiting on others", rows: d.waiting_on_others }, { key: "blocking", label: "Others waiting on me", rows: d.others_waiting_on_me }, { key: "follow", label: "Meeting follow-ups", rows: d.follow_ups }];
        const tab = tabs.find((t) => t.key === url.get("tab")) ?? tabs.find((t) => t.rows.length) ?? tabs[0], week = d.workload[0];
        return (
          <div className="space-y-6">
            <Figures items={[{ label: "Open tasks", value: number(d.open_tasks), href: `/tasks?assignee=${me?.employee_id}` }, { label: "Overdue", value: number(d.overdue.length), tone: d.overdue.length ? "critical" : undefined }, { label: "Waiting on others", value: number(d.waiting_on_others.length) }, { label: "Planned this week", value: week ? hours(week.allocated) : "Not available", note: week && `${hours(week.available)} available`, tone: week && week.overallocated > 0 ? "critical" : undefined }]} />
            <Section flush>
              <div className="px-5 pt-3"><Tabs label="My tasks" value={tab.key} onChange={(v) => url.set({ tab: v })} items={tabs.map((t) => ({ key: t.key, label: t.label, count: t.rows.length, extra: !t.rows.length }))} /></div>
              <TaskTable rows={tab.rows} onOpen={(id) => url.set({ open: id })} empty={{ today: "Nothing due today", overdue: "Nothing overdue", upcoming: "Nothing due in the next 14 days", waiting: "No task is waiting on someone else", blocking: "Nobody is waiting on you", follow: "No meeting follow-ups" }[tab.key]} />
            </Section>
            <Detail label="Your busy weeks, your projects, recent updates and administrative items">
            <div className="grid gap-6 xl:grid-cols-2">
              <Section title="Weekly workload" note={d.workload.some((w) => w.overallocated > 0) ? `${d.workload.filter((w) => w.overallocated > 0).length} of the next ${d.workload.length} weeks are over your available hours` : "Every week is within your available hours"}>
                {d.workload.some((w) => w.allocated > 0) ? <ColumnChart label="Planned hours by week" data={d.workload} x="week" tick={dayShort} series={[{ key: "allocated", label: "Planned" }]} format={(v) => `${Math.round(v)} h`} reference={{ value: Math.max(...d.workload.map((w) => w.available)), label: "Your available hours" }} height={210} /> : <Empty title="No planned hours" />}
              </Section>
              <Section flush title="My projects">{d.projects.length ? <ul className="divide-y border-t">{d.projects.map((p) => <li key={p.id}><Link href={`/projects/${p.id}`} className="flex items-center gap-4 px-5 py-2.5 hover:bg-cloud"><span className="min-w-0 flex-1"><span className="block truncate font-medium">{p.name}</span><span className="block truncate text-[13px] text-muted">{p.owner ? "Owner" : "Team member"}{p.next_action && `, next: ${p.next_action}`}</span></span><Progress value={p.progress} label={p.name} /></Link></li>)}</ul> : <Empty title="No assigned projects" />}</Section>
              <Section flush title="Recent updates on my projects">{d.recent.length ? <ul className="divide-y border-t">{d.recent.map((r) => <li key={r.id}><Link href={`/projects/${r.project_id}?tab=activity`} className="flex justify-between gap-4 px-5 py-2.5 hover:bg-cloud"><span>{r.summary}<span className="block text-[13px] text-muted">{r.user}</span></span><span className="num shrink-0 text-[13px] text-muted">{dayShort(r.date)}</span></Link></li>)}</ul> : <Empty title="No recent updates" />}</Section>
              <Section flush title="Administrative items">{d.admin_items.length ? <ul className="divide-y border-t">{d.admin_items.map((a) => <li key={a.id} className="flex justify-between gap-4 px-5 py-2.5"><Link className="hover:underline" href="/departments/admin">{a.title}</Link><span className={`num text-[13px] ${me && a.due_date < me.today ? "text-critical" : "text-muted"}`}>{dayShort(a.due_date)}</span></li>)}</ul> : <Empty title="No administrative items" />}</Section>
            </div>
            </Detail>
          </div>
        );
      }}</Load>
      <TaskSheet openId={url.get("open") ? Number(url.get("open")) : null} draft={draft} onDraft={setDraft} onOpen={(id) => url.set({ open: id })} onClose={() => url.set({ open: null })} />
    </>
  );
}
