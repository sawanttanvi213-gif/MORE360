"use client";
import { useMemo } from "react";
import { useApi, useMe } from "./hooks";
import type { Me } from "./types";
import { useSimple } from "./view";

/** The areas the simple view concentrates on. MOREtv is run by the Marketing department, so it is told apart by project name. Edit this list to change the focus. */
export const AREAS = [
  { key: "marketing", name: "Marketing", code: "MARKETING" },
  { key: "moretv", name: "MOREtv", code: "MARKETING", project: /^MOREtv\b/i, more: { label: "See the MOREtv show ideas", href: "/departments/marketing?tab=moretv" } },
  { key: "youth", name: "Youth", code: "YOUTH", more: { label: "See the field trips and survey", href: "/departments/youth?tab=trips" } },
] as const;
/** Departments that are named but not open yet. One leaves this list by itself when the workspace gets that department. */
export const COMING_SOON = [
  { code: "REALESTATE", name: "Real Estate" },
  { code: "COMMUNITY", name: "Community Development" },
  { code: "ENERGY", name: "Green Energy" },
  { code: "DIGITAL", name: "Website & Digital Management" },
  { code: "ADMIN", name: "Administration & Business Operations" },
];
export type AreaKey = (typeof AREAS)[number]["key"];
interface Department { id: number; code: string; name: string }

/** Whose view this is while only the focus areas are open: the lead sees every area, a team sees its own, and an intern sees their own work. This decides what is shown. What someone may open or change is decided by the server. */
export type View = "lead" | "team" | "own";
export const viewOf = (me?: Me): View => me?.workspace.more_departments !== false || me.scope !== "department" || !AREAS.some((a) => a.code === me.department_code) ? "lead" : me.role === "employee" ? "own" : "team";
export const areasOf = (me?: Me): readonly (typeof AREAS)[number][] => viewOf(me) === "lead" ? AREAS : AREAS.filter((a) => a.code === me?.department_code);

/** The area a project belongs to, or null when it is outside the focus. */
export function areaOf(departmentCode: string | undefined, project: string): AreaKey | null {
  const inside = AREAS.filter((a) => a.code === departmentCode);
  return (inside.find((a) => "project" in a && a.project.test(project)) ?? inside.find((a) => !("project" in a)))?.key ?? null;
}

/** Applies in the simple view only, and not to someone who works in another department. The full view always shows everything. */
export function useFocus() {
  const simple = useSimple(), me = useMe().data, q = useApi<Department[]>(simple ? "/departments" : null);
  return useMemo(() => {
    const areas = areasOf(me), codes = new Set<string>(areas.map((a) => a.code)), teams = [...codes].flatMap((c) => (q.data ?? []).filter((d) => d.code === c)), byId = new Map(teams.map((d) => [d.id, d.code]));
    const elsewhere = me?.scope === "department" && !!me.department_code && !AREAS.some((a) => a.code === me.department_code);
    return { on: simple && !elsewhere && teams.length > 0, ready: !simple || (!!me && !q.isPending), teams, areas, view: viewOf(me), area: (departmentId: number, project: string) => areaOf(byId.get(departmentId), project) };
  }, [simple, me, q.data, q.isPending]);
}
