import "./server";
import * as React from "react";
import { createRoot } from "react-dom/client";
import { toast } from "sonner";
import "./preview.css";
import { Providers } from "@/components/providers";
import { Shell } from "@/components/shell";
import Assistant from "@/app/(app)/assistant/page";
import Data from "@/app/(app)/data/page";
import Department from "@/app/(app)/departments/[code]/page";
import Departments from "@/app/(app)/departments/page";
import Finance from "@/app/(app)/finance/page";
import MyWorkspace from "@/app/(app)/my-workspace/page";
import Overview from "@/app/(app)/page";
import Performance from "@/app/(app)/performance/page";
import Prioritization from "@/app/(app)/prioritization/page";
import Project from "@/app/(app)/projects/[id]/page";
import Projects from "@/app/(app)/projects/page";
import Reports from "@/app/(app)/reports/page";
import Resources from "@/app/(app)/resources/page";
import Scenarios from "@/app/(app)/scenarios/page";
import Settings from "@/app/(app)/settings/page";
import Tasks from "@/app/(app)/tasks/page";
import ErrorPage from "@/app/error";
import Login from "@/app/login/page";
import { usePathname } from "./shim/router";

const PAGES: Record<string, React.ComponentType> = { "/": Overview, "/assistant": Assistant, "/data": Data, "/departments": Departments, "/finance": Finance, "/my-workspace": MyWorkspace, "/performance": Performance, "/prioritization": Prioritization, "/projects": Projects, "/reports": Reports, "/resources": Resources, "/scenarios": Scenarios, "/settings": Settings, "/tasks": Tasks };

class Guard extends React.Component<{ children: React.ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  render() { return this.state.error ? <ErrorPage error={this.state.error} reset={() => this.setState({ error: null })} /> : this.props.children; }
}

function App() {
  const path = usePathname(), [, section, id] = path.split("/");
  const params = React.useMemo(() => { const v = { code: id, id }; return Object.assign(Promise.resolve(v), { status: "fulfilled", value: v }); }, [id]); // Already settled, so the page does not blink.
  if (path === "/login") return <Login />;
  const Page = PAGES[path] ?? Overview;
  return <Shell><Guard key={path}>{id && section === "projects" ? <Project key={id} params={params} /> : id && section === "departments" ? <Department key={id} params={params} /> : <Page key={path} />}</Guard></Shell>;
}

document.addEventListener("click", (e) => { const a = (e.target as Element).closest?.('a[href^="/api/"]'); if (a) { e.preventDefault(); toast.info("File downloads work in the installed app, not in this preview."); } }, true);
createRoot(document.getElementById("root")!).render(<Providers><React.Suspense fallback={null}><App /></React.Suspense></Providers>);
