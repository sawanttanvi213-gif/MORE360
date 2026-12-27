"use client";
import { FIELD_TRIPS, OTHER_QUESTIONS, RISE, SAMPLE_ANSWERS, SAMPLE_INTERESTS, SAMPLE_TRIPS, SHOW_IDEAS, TRIP_QUESTIONS, TRIP_RATINGS, tripResult } from "@/lib/program-content";
import { BarRows } from "./charts";
import { percent } from "@/lib/format";
import { DataTable } from "./table";
import { Detail } from "./ui/simple";
import { Badge, Section } from "./ui/layout";

const Source = ({ children }: { children: React.ReactNode }) => <p className="text-[13px] text-muted">{children}</p>;

export function MoretvIdeas() {
  return (
    <div className="space-y-6">
      <Section title="What MOREtv is for" note="A sample mission"><dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">{RISE.map((r) => <div key={r.word}><dt className="font-medium">{r.word}</dt><dd className="mt-0.5 text-muted">{r.text}</dd></div>)}</dl></Section>
      <Section flush title="Show ideas" note={`${SHOW_IDEAS.length} ideas. None has been approved or scheduled here.`}>
        <ul className="grid border-t md:grid-cols-2">{SHOW_IDEAS.map((s) => (
          <li key={s.name} className="border-b px-5 py-4 md:odd:border-r"><div className="flex items-start justify-between gap-3"><h3 className="font-medium">{s.name}</h3><Badge>Idea</Badge></div><p className="mt-1">{s.text}</p><p className="mt-1 text-[13px] text-muted">{s.note}</p></li>))}</ul>
      </Section>
      <Source>Sample ideas, written for this demonstration. The projects and figures on the other tabs are separate.</Source>
    </div>
  );
}

const rated = () => FIELD_TRIPS.map((name) => ({ name, counts: SAMPLE_TRIPS[name], ...tripResult(SAMPLE_TRIPS[name]) })).sort((a, b) => (b.liked ?? 0) - (a.liked ?? 0));

export const TripRatings = () => <Section title="How the trips were rated" note={`Share of those who went who said very good or excellent. ${SAMPLE_ANSWERS} made-up answers.`} actions={<Badge>Sample data</Badge>}><BarRows label="Trips rated very good or excellent" format={(v) => percent(v)} max={100} items={rated().map((r) => ({ name: r.name, value: r.liked ?? 0, note: `${r.went} went` }))} /></Section>;

export function FieldTrips() {
  const results = rated();
  return (
    <div className="space-y-6">
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Section title="Field trips" note={`${FIELD_TRIPS.length} trips in the sample survey`}><ol className="space-y-2">{FIELD_TRIPS.map((t, i) => <li key={t} className="flex gap-3"><span className="num w-4 shrink-0 text-right text-muted">{i + 1}</span>{t}</li>)}</ol></Section>
        <Section title="What the survey asks"><p className="font-medium">For each trip</p><p className="mt-1 text-muted">Rate it: {TRIP_RATINGS.join(", ").toLowerCase()}.</p><ol className="mt-3 list-decimal space-y-2 pl-5">{TRIP_QUESTIONS.map((q) => <li key={q}>{q}</li>)}</ol></Section>
      </div>
      <TripRatings />
      <Section title="What young people wanted to do" note={`First choice on the interest form. ${SAMPLE_ANSWERS} made-up answers.`} actions={<Badge>Sample data</Badge>}><BarRows label="First choice of activity" format={(v) => String(v)} items={SAMPLE_INTERESTS} /></Section>
      <Detail label="Every rating for each trip"><Section flush title="Every rating" note="Made-up answers" actions={<Badge>Sample data</Badge>}><DataTable caption="Every rating for each trip" rows={results} rowKey={(r) => r.name} sort="" columns={[{ key: "name", label: "Trip" }, ...TRIP_RATINGS.map((t, i) => ({ key: t, label: t, numeric: true, sortable: false, render: (r: (typeof results)[number]) => r.counts[i] }))]} /></Section></Detail>
      <Detail label="The other questions in the exit survey"><Section flush title="Other survey questions"><DataTable caption="Other survey questions" rows={OTHER_QUESTIONS} rowKey={(r) => r.topic} sort="" columns={[{ key: "topic", label: "Topic", sortable: false, render: (r) => <span className="font-medium">{r.topic}</span> }, { key: "asks", label: "What it asks", sortable: false }]} /></Section></Detail>
      <Source>The trips, questions and answers are samples. Every answer shown is invented, and no real answers, names or registrations are used.</Source>
    </div>
  );
}
