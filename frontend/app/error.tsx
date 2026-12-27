"use client";
import { Button } from "@/components/ui/controls";
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return <main className="flex min-h-[60dvh] flex-col items-center justify-center gap-3 px-6 text-center"><h1 className="text-xl font-semibold">This page stopped working</h1><p className="text-muted">Your saved records are not affected.</p><Button onClick={reset}>Try again</Button></main>;
}
