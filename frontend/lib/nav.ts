import { Banknote, Bell, Building2, ChartNoAxesCombined, ClipboardList, Database, FileText, FolderKanban, GitCompareArrows, LayoutDashboard, ListOrdered, Settings, UserRound, Users } from "lucide-react";
import { viewOf } from "./focus";
import type { Me } from "./types";

export interface NavItem { href: string; label: string; /** Everyday name for the simple view. */ plain?: string; /** Listed under "More tools" in the simple view. */ tool?: boolean; /** Left out for the assistant, which has its own mark. */ icon?: typeof Bell; show?: (me: Me) => boolean }
const can = (p: string) => (me: Me) => me.permissions.includes(p);
export const NAV: { label: string; items: NavItem[] }[] = [
  { label: "Overview", items: [{ href: "/", label: "Executive Overview", plain: "Overview", icon: LayoutDashboard }, { href: "/my-workspace", label: "My Workspace", plain: "My work", icon: UserRound, show: (me) => me.employee_id !== null }] },
  { label: "Operations", items: [{ href: "/projects", label: "Project Portfolio", plain: "Projects", icon: FolderKanban }, { href: "/tasks", label: "Tasks & Milestones", plain: "Tasks", icon: ClipboardList }, { href: "/resources", label: "Teams & Resources", plain: "People", icon: Users }] },
  { label: "Business intelligence", items: [{ href: "/prioritization", label: "Strategic Prioritization", plain: "Project ranking", tool: true, icon: ListOrdered }, { href: "/finance", label: "Financial Analytics", plain: "Money", icon: Banknote, show: (me) => me.finance_scope !== "none" }, { href: "/performance", label: "Performance Analytics", plain: "Results", tool: true, icon: ChartNoAxesCombined }, { href: "/scenarios", label: "Scenario Planner", plain: "Try a decision", tool: true, icon: GitCompareArrows, show: can("scenarios.write") }] },
  { label: "Departments", items: [{ href: "/departments", label: "Department Workspaces", plain: "Teams", icon: Building2 }] },
  { label: "Intelligence", items: [{ href: "/assistant", label: "AI Business Assistant", plain: "Ask a question" }, { href: "/reports", label: "Reports", icon: FileText, show: can("reports.read") }] },
  { label: "Administration", items: [{ href: "/settings", label: "Settings", tool: true, icon: Settings }, { href: "/data", label: "Data Management", plain: "Import data", tool: true, icon: Database, show: can("data.import") }] },
];

const OWN = ["/", "/projects", "/tasks", "/assistant"];
/** The pages listed for one person. While only the focus areas are open, a team gets its own team page in place of the list of teams, and an intern gets their work only. */
export function navFor(me: Me, items: NavItem[]): NavItem[] {
  const view = viewOf(me), allowed = items.filter((i) => !i.show || i.show(me));
  if (view === "lead") return allowed;
  if (view === "own") return allowed.filter((i) => OWN.includes(i.href)).map((i) => i.href === "/" ? { ...i, plain: "My work", icon: UserRound } : i);
  return allowed.filter((i) => i.href !== "/scenarios").map((i) => i.href === "/departments" ? { ...i, href: `/departments/${me.department_code!.toLowerCase()}`, plain: "My team" } : i);
}
