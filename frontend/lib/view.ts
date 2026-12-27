"use client";
import { useSyncExternalStore } from "react";

const KEY = "more360-view", listeners = new Set<() => void>();
let current: "simple" | "full" | null = null, only = false;
const read = () => { if (only) return "simple"; if (current === null) { try { current = localStorage.getItem(KEY) === "full" ? "full" : "simple"; } catch { current = "simple"; } } return current; };

export function setView(view: "simple" | "full") {
  current = view;
  try { localStorage.setItem(KEY, view); } catch { /* Storage is blocked, so the choice lasts until the page is closed. */ }
  listeners.forEach((l) => l());
}

/** Keeps to the simple view, whatever was chosen before. Used while the workspace holds only the focus areas. */
export function onlySimple(value: boolean) { if (only !== value) { only = value; listeners.forEach((l) => l()); } }

/** The simple view is the starting point. It shows the essentials in plain words and never changes a figure. */
export const useSimple = () => useSyncExternalStore((l) => { listeners.add(l); return () => { listeners.delete(l); }; }, read, () => "simple") === "simple";

/** What each page is called in the simple view, and the question it answers. */
export const PLAIN: Record<string, { title?: string; about: string }> = {
  "My Workspace": { title: "My work", about: "Your own tasks and projects, with what is due first." },
  "Project Portfolio": { title: "Projects", about: "Each project, how far along it is, and whether it is on track." },
  "Tasks & Milestones": { title: "Tasks", about: "The to-do list behind the projects. A date in red is late." },
  "Teams & Resources": { title: "People", about: "Who has too much work, and who has time to help." },
  "Strategic Prioritization": { title: "Project ranking", about: "Which projects matter most. Each one gets a score out of 100. The score helps people decide and never decides for them." },
  "Financial Analytics": { title: "Money", about: "How much was approved, how much is spent, and which projects may go over." },
  "Performance Analytics": { title: "Results", about: "Whether we are reaching the targets we set." },
  "Scenario Planner": { title: "Try a decision", about: "See what would happen before you decide. Real projects stay as they are until someone approves a change." },
  "Department Workspaces": { title: "Teams", about: "Choose a team to see its projects and people." },
  "MORE Insights": { about: "Ask a question in your own words. Every answer shows where it came from." },
  "Data Management": { title: "Import data", about: "Bring projects, people and budgets in from a spreadsheet." },
};
