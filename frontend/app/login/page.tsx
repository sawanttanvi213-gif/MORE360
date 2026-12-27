"use client";
import { useEffect, useState } from "react";
import Image from "next/image";
import { useQueryClient } from "@tanstack/react-query";
import hero from "@/public/assets/web/login-hero.webp";
import { Wordmark } from "@/components/brand";
import { Button, Field, Input } from "@/components/ui/controls";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

export default function Login() {
  const options = useApi<{ provider: string; demo_accounts: { email: string; name: string; role: string }[] }>("/auth/options");
  const client = useQueryClient();
  const [email, setEmail] = useState(""), [password, setPassword] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  useEffect(() => { document.title = "Sign in | MORE360"; }, []);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setError(""); setBusy(true);
    try { await api.post("/auth/login", { email, password }); client.clear(); window.location.assign("/"); } catch (x) { setError((x as Error).message); setBusy(false); }
  };
  const demo = options.data?.demo_accounts ?? [];
  return (
    <main className="grid min-h-dvh md:grid-cols-2 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="flex flex-col bg-paper px-6 py-8 sm:px-10 lg:px-14">
        <Wordmark large />
        <div className="my-auto w-full max-w-md py-10">
          <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
          <form onSubmit={submit} className="mt-6 space-y-4">
            <Field label="Email"><Input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
            <Field label="Password"><Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
            {error && <p role="alert" className="text-[13px] text-critical">{error}</p>}
            <Button type="submit" className="w-full" disabled={busy}>{busy ? "Signing in" : "Sign in"}</Button>
          </form>
          {demo.length > 0 && (
            <section className="mt-10 border-t pt-6">
              <h2 className="font-medium">Demonstration accounts</h2>
              <p className="mt-1 text-[13px] text-muted">Choose a role to fill in its email. The demo password is in the README. All records are synthetic.</p>
              <ul className="mt-3 divide-y rounded-md border bg-paper">{demo.map((a) => <li key={a.email}><button type="button" aria-pressed={email === a.email} onClick={() => { setEmail(a.email); document.querySelector<HTMLInputElement>("input[type=password]")?.focus(); }} className="flex w-full items-baseline justify-between gap-4 px-4 py-2.5 text-left hover:bg-cloud aria-pressed:bg-brand-soft"><span>{a.role}</span><span className="text-[13px] text-muted">{a.name}</span></button></li>)}</ul>
            </section>
          )}
          {options.data?.provider === "supabase" && <p className="mt-6 text-[13px] text-muted">Sign-in is managed by your organization.</p>}
        </div>
      </div>
      <div className="hidden items-center justify-center bg-brand-soft p-6 md:flex lg:p-12">
        <Image src={hero} alt="MORE's buildings and programs joined by one path" loading="eager" fetchPriority="high" sizes="(min-width: 1024px) 58vw, (min-width: 768px) 50vw, 1px" className="h-auto max-h-[82dvh] w-full max-w-[820px] object-contain" />
      </div>
    </main>
  );
}
