import "@testing-library/jest-dom/vitest";
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, vi } from "vitest";

export const navigation = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => navigation, usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));
globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
afterEach(() => { cleanup(); vi.restoreAllMocks(); navigation.push.mockClear(); });

export interface Call { method: string; path: string; body: any }
/** Answers API calls from a table of "METHOD /path" to data, and records what the interface sent. */
export function api(routes: Record<string, unknown>): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET", path = url.replace(/^\/api/, "");
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined });
    const hit = routes[`${method} ${path}`] ?? routes[`${method} ${path.split("?")[0]}`];
    const failed = hit instanceof Error;
    return new Response(JSON.stringify(failed ? { detail: hit.message } : hit ?? null), { status: hit === undefined ? 404 : failed ? 422 : 200, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}
export const show = (ui: React.ReactElement) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })}>{ui}</QueryClientProvider>);
export const ME = { id: 1, name: "Eleanor Whitfield", email: "e@demo", role: "executive", role_name: "Executive Director", department_id: null, department_code: null, employee_id: 1, today: "2026-06-15", workspace: { name: "Demo", is_demo: true }, permissions: ["projects.write", "decisions.approve", "evaluations.write"], scope: "all", finance_scope: "all", sees_participants: true };
