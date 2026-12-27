"use client";
import { useCallback, useEffect } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, query } from "./api";
import type { Lookup, Me, Meta } from "./types";

type Params = Record<string, string | number | boolean | null | undefined>;

export function useApi<T>(path: string | null, params?: Params) {
  return useQuery<T>({ queryKey: [path, query(params)], queryFn: () => api.get<T>(path!, params), enabled: path !== null, placeholderData: keepPreviousData });
}
export const useMe = () => useQuery<Me>({ queryKey: ["me"], queryFn: () => api.get<Me>("/auth/me"), staleTime: 300_000 });
export const useLookup = (table: string | null, params?: Params) => useApi<Lookup[]>(table ? `/lookups/${table}` : null, params);
export const useMeta = (key: string | null) => useApi<Meta>(key ? `/meta/${key}` : null);

/** Any change can affect any calculated page, so everything on screen is refreshed after a save. */
export function useSave<V, R = unknown>(fn: (v: V) => Promise<R>, options: { success?: string | ((r: R) => string); done?: (r: R) => void } = {}) {
  const client = useQueryClient();
  return useMutation<R, Error, V>({
    mutationFn: fn,
    onSuccess: async (r) => {
      await client.invalidateQueries();
      const text = typeof options.success === "function" ? options.success(r) : options.success;
      if (text) toast.success(text);
      options.done?.(r);
    },
    onError: (e) => { toast.error(e.message); },
  });
}

/** Page state kept in the address, so every filtered view can be linked to and restored. */
export function useUrlState() {
  const router = useRouter(), path = usePathname(), search = useSearchParams();
  const set = useCallback((changes: Params) => {
    const next = new URLSearchParams(search.toString());
    for (const [k, v] of Object.entries(changes)) if (v === null || v === undefined || v === "") next.delete(k); else next.set(k, String(v));
    const s = next.toString();
    router.replace(s ? `${path}?${s}` : path, { scroll: false });
  }, [router, path, search]);
  return { get: (k: string) => search.get(k) ?? "", set, all: Object.fromEntries(search.entries()) };
}

export function useTitle(title: string | undefined) {
  useEffect(() => { if (title) document.title = `${title} | MORE360`; }, [title]);
}
