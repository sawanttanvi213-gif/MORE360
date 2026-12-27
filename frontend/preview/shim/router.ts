"use client";
/** Stands in for the Next.js router in the browser preview. The page lives in the hash as a plain name; filters stay in memory. */
import { useSyncExternalStore } from "react";

const listeners = new Set<() => void>(), remembered = new Map<string, string>();
const toHash = (url: string) => { const p = url.split("?")[0]; return p === "/" ? "#overview" : `#view-${p.slice(1).replaceAll("/", "-")}`; };
const fromHash = (hash: string) => {
  const name = decodeURIComponent(hash.replace(/^#/, ""));
  if (!name.startsWith("view-")) return "/";
  const m = /^(projects|departments)-(.+)$/.exec(name.slice(5));
  return m ? `/${m[1]}/${m[2]}` : `/${name.slice(5)}`;
};
let current = fromHash(location.hash);
const emit = () => listeners.forEach((f) => f());
const target = (href: string) => (href.startsWith("?") ? current.split("?")[0] + href : href.split("#")[0] || current);

export function go(href: string, replace = false) {
  const next = target(href), hash = toHash(next), moved = next.split("?")[0] !== current.split("?")[0];
  current = next; remembered.set(hash, next);
  if (location.hash !== hash) { if (replace) history.replaceState(null, "", hash); else location.hash = hash; }
  if (moved) window.scrollTo(0, 0);
  emit();
}
window.addEventListener("hashchange", () => {
  if (location.hash === toHash(current) || document.getElementById(location.hash.slice(1))) return;
  current = remembered.get(location.hash) ?? fromHash(location.hash); emit();
});

export const useLocation = () => useSyncExternalStore((f) => { listeners.add(f); return () => { listeners.delete(f); }; }, () => current);
const router = { push: (h: string) => go(h), replace: (h: string) => go(h, true), back: () => history.back(), refresh: () => {}, prefetch: () => {} };
export const useRouter = () => router;
export const usePathname = () => useLocation().split("?")[0];
export const useSearchParams = () => new URLSearchParams(useLocation().split("?")[1] ?? "");
export const hashFor = (href: string) => toHash(target(href));
