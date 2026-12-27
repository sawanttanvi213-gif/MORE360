"use client";
import { useRef, useState } from "react";
import Link from "next/link";
import { InsightsIcon } from "@/components/brand";
import { Button, Input } from "@/components/ui/controls";
import { Badge, Load, PageHeader, Section, type Tone } from "@/components/ui/layout";
import { api } from "@/lib/api";
import { day } from "@/lib/format";
import { useFocus } from "@/lib/focus";
import { useApi, useMe, useTitle } from "@/lib/hooks";
import { useSimple } from "@/lib/view";

interface Answer { question: string; answer: string; metrics: { label: string; value: string; kind: string }[]; records: { label: string; link: string }[]; interpretation: string; recommendation: string; limitations: string[]; analysis_label: string | null; written_by: string; notice: string | null; data_label: string; as_of: string }
const KIND: Record<string, Tone> = { "Verified data": "good", "Calculated finding": "brand", Hypothesis: "warning" };

function Reply({ a }: { a: Answer }) {
  return (
    <article className="border-t pt-6">
      <h2 className="text-lg font-semibold">{a.question}</h2>
      <p className="mt-2 max-w-3xl text-base leading-relaxed">{a.answer}</p>
      {a.metrics.length > 0 && <dl className="mt-4 grid gap-px overflow-hidden rounded-md border bg-line sm:grid-cols-2 lg:grid-cols-3">{a.metrics.map((m) => <div key={m.label} className="bg-paper px-4 py-3"><dt className="text-[13px] text-muted">{m.label}</dt><dd className="num font-semibold">{m.value}</dd><dd className="mt-1"><Badge tone={KIND[m.kind]}>{m.kind}</Badge></dd></div>)}</dl>}
      <div className="mt-5 grid gap-6 lg:grid-cols-2">
        {a.interpretation && <div><h3 className="flex items-center gap-2 font-medium">What it may mean<Badge tone="warning">Interpretation</Badge></h3><p className="mt-1">{a.interpretation}</p></div>}
        {a.recommendation && <div><h3 className="flex items-center gap-2 font-medium">Recommended action<Badge>Recommendation</Badge></h3><p className="mt-1">{a.recommendation}</p></div>}
        {a.records.length > 0 && <div><h3 className="font-medium">Source records</h3><ul className="mt-1 space-y-1">{a.records.map((r) => <li key={r.label + r.link}><Link href={r.link} className="text-brand underline decoration-sky underline-offset-4 hover:decoration-brand">{r.label}</Link></li>)}</ul></div>}
        {a.limitations.length > 0 && <div><h3 className="font-medium">Limitations</h3><ul className="mt-1 list-disc space-y-1 pl-5 text-[13px] text-muted">{a.limitations.map((l) => <li key={l}>{l}</li>)}</ul></div>}
      </div>
      <p className="mt-4 text-xs text-muted">{a.data_label}, {day(a.as_of)}. {a.written_by === "rules" ? "Written by the built-in analysis, without a language model." : "Worded by a language model from the figures above."}{a.notice && ` ${a.notice}`}</p>
    </article>
  );
}

export default function Assistant() {
  useTitle("AI Business Assistant");
  const simple = useSimple(), focus = useFocus(), own = focus.on && focus.view !== "lead", paid = useMe().data?.finance_scope !== "none";
  // Questions about this person's own areas come first. Leadership questions are left to the lead.
  const near = !own ? /marketing|youth|campaign/i : focus.areas.some((a) => a.key === "youth") ? /youth|inactive|accomplishments/i : /moretv|campaign|inactive/i, away = focus.areas.some((a) => a.key === "youth") ? /moretv|campaign/i : /youth/i;
  const close = (x: string) => Number(focus.on && near.test(x)), fits = (x: string) => !own || !(/leadership|scenario|accommodate|variance/i.test(x) || away.test(x) || (!paid && /budget/i.test(x)));
  const info = useApi<{ mode: string; examples: string[] }>("/assistant/info");
  const [text, setText] = useState(""), [answers, setAnswers] = useState<Answer[]>([]), [busy, setBusy] = useState(false), [error, setError] = useState(""), input = useRef<HTMLInputElement>(null);
  const ask = async (question: string) => {
    if (busy || question.trim().length < 3) return;
    setBusy(true); setError(""); setText("");
    try { const a = await api.post<Answer>("/assistant/ask", { question }); setAnswers((x) => [a, ...x]); } catch (e) { setError((e as Error).message); setText(question); }
    setBusy(false); input.current?.focus();
  };
  return (
    <>
      <PageHeader icon={<InsightsIcon size={34} />} title="MORE Insights" description="Ask about projects, people, money and priorities. Every answer comes from the records you are allowed to see, and names its sources." />
      <Section>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(text); }}><Input ref={input as any} aria-label="Your question" placeholder="Why does one project rank above another?" maxLength={500} value={text} onChange={(e) => setText(e.target.value)} className="h-11 text-base" /><Button type="submit" className="h-11 px-5" disabled={busy || text.trim().length < 3}>{busy ? "Working" : "Ask"}</Button></form>
        {error && <p role="alert" className="mt-2 text-[13px] text-critical">{error}</p>}
        <Load q={info}>{(d) => <><p className="mt-4 text-[13px] text-muted">{answers.length ? "Other questions it can answer" : "Questions it can answer"}</p><ul className="mt-2 flex flex-wrap gap-2">{d.examples.filter((x) => fits(x) && !answers.some((a) => a.question === x)).sort((x, y) => close(y) - close(x)).slice(0, answers.length || simple ? 5 : 14).map((x) => <li key={x}><button type="button" disabled={busy} onClick={() => ask(x)} className="rounded-[5px] border bg-paper px-3 py-1.5 text-left text-[13px] hover:border-line-strong hover:bg-cloud">{x}</button></li>)}</ul>
          <p className="mt-4 text-xs text-muted">{d.mode === "offline" ? "Running without a language model. Questions are matched to built-in analyses." : "A language model words the answers. It receives calculated totals only, never participant records or database access."}</p></>}</Load>
      </Section>
      <div className="mt-8 space-y-8" aria-live="polite">{answers.map((a, i) => <Reply key={answers.length - i} a={a} />)}</div>
    </>
  );
}
