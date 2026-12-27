"use client";
import { useRef, useState } from "react";
import { Upload } from "lucide-react";
import { RecordManager } from "@/components/records";
import { DataTable } from "@/components/table";
import { Button, Field, Select } from "@/components/ui/controls";
import { Empty, Figures, Load, Notice, PageHeader, Section, Status } from "@/components/ui/layout";
import { Tabs } from "@/components/ui/overlays";
import { api } from "@/lib/api";
import { day, number, plural } from "@/lib/format";
import { useApi, useMe, useSave, useTitle, useUrlState } from "@/lib/hooks";
import type { FieldMeta } from "@/lib/types";

type R = Record<string, any>;
interface Type { key: string; label: string; fields: FieldMeta[] }
interface Preview { id: number; label: string; header: string[]; mapping: Record<string, string>; fields: FieldMeta[]; row_count: number; valid_count: number; error_count: number; duplicate_count: number; errors: { row: number | null; errors: string[]; duplicate?: boolean }[]; sample: R[] }

function ImportTab() {
  const me = useMe().data, types = useApi<Type[]>("/imports/types"), history = useApi<R[]>("/imports");
  const [key, setKey] = useState(""), [file, setFile] = useState<File | null>(null), [preview, setPreview] = useState<Preview | null>(null), [mapping, setMapping] = useState<Record<string, string>>({}), [done, setDone] = useState<number | null>(null), picker = useRef<HTMLInputElement>(null);
  const check = useSave((m: Record<string, string> | null) => { const f = new FormData(); f.set("resource_key", key); f.set("file", file!); if (m) f.set("mapping", JSON.stringify(m)); return api.post<Preview>("/imports/preview", f); }, { done: (p) => { setPreview(p); setMapping(p.mapping); setDone(null); } });
  const reset = () => { setPreview(null); setFile(null); if (picker.current) picker.current.value = ""; };
  const commit = useSave(() => api.post<{ imported: number }>(`/imports/${preview!.id}/commit`), { success: (r) => `${plural(r.imported, "record")} imported`, done: (r) => { setDone(r.imported); reset(); } });
  const discard = useSave(() => api.post(`/imports/${preview!.id}/discard`), { success: "Import discarded", done: reset });
  const type = types.data?.find((t) => t.key === key), changed = preview && JSON.stringify(mapping) !== JSON.stringify(preview.mapping);
  return (
    <div className="space-y-6">
      {me && !me.workspace.is_demo && <Notice title="Participant records">These are refused until the Executive Director records a completed privacy and security review in Settings.</Notice>}
      {done !== null && <Notice tone="good" title={`${plural(done, "record")} imported`}>Every page now includes them.</Notice>}
      <Section title="Import a file" note="CSV or Excel. Nothing is saved until you confirm the preview.">
        <div className="grid items-end gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto]">
          <Field label="Record type"><Select value={key} onChange={(e) => { setKey(e.target.value); reset(); }}><option value="">Choose</option>{types.data?.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}</Select></Field>
          <Field label="File"><input ref={picker} type="file" accept=".csv,.xlsx" disabled={!key} onChange={(e) => { setFile(e.target.files?.[0] ?? null); setPreview(null); }} className="block w-full text-[13px] file:mr-3 file:h-9 file:rounded-[5px] file:border file:border-solid file:border-line-strong file:bg-paper file:px-3" /></Field>
          <Button disabled={!file || check.isPending} onClick={() => check.mutate(null)}><Upload />{check.isPending ? "Checking" : "Check file"}</Button>
        </div>
        {type && <p className="mt-3 text-[13px] text-muted">Start from a template: <a className="text-brand underline" href={`/api/imports/template/${key}?format=xlsx`}>Excel with a guide</a> or <a className="text-brand underline" href={`/api/imports/template/${key}?format=csv`}>CSV</a>. Required: {type.fields.filter((f) => f.required).map((f) => f.label).join(", ") || "none"}.</p>}
        {check.error && <p role="alert" className="mt-3 text-[13px] text-critical">{check.error.message}</p>}
      </Section>
      {preview && <>
        <Figures items={[{ label: "Rows in file", value: number(preview.row_count) }, { label: "Ready to import", value: number(preview.valid_count), tone: "good" }, { label: "With errors", value: number(preview.error_count), tone: preview.error_count ? "critical" : undefined }, { label: "Duplicates skipped", value: number(preview.duplicate_count) }]} />
        <Section title="Match columns" note="Columns with the same name are matched for you" actions={changed && <Button size="sm" disabled={check.isPending} onClick={() => check.mutate(mapping)}>Check again</Button>}><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{preview.fields.map((f) => <Field key={f.name} label={f.label} required={f.required}><Select className="h-8 text-[13px]" value={mapping[f.name] ?? ""} onChange={(e) => setMapping({ ...mapping, [f.name]: e.target.value })}><option value="">Not in the file</option>{preview.header.filter(Boolean).map((h) => <option key={h}>{h}</option>)}</Select></Field>)}</div></Section>
        {preview.errors.length > 0 && <Section flush title="Rows that will not be imported" note="Correct them in the file and check it again, or continue without them"><DataTable caption="Import errors" rows={preview.errors} rowKey={(r) => `${r.row}${r.errors[0]}`} pageSize={15} columns={[{ key: "row", label: "Row", numeric: true, className: "w-20", render: (r) => r.row ?? "File" }, { key: "errors", label: "Reason", sortable: false, render: (r) => r.errors.join(". ") }]} /></Section>}
        {preview.sample.length > 0 && <Section flush title="Preview" note={`First ${preview.sample.length} valid rows. Linked records show their internal number.`}><DataTable caption="Preview" rows={preview.sample} rowKey={(r) => JSON.stringify(r)} columns={preview.fields.filter((f) => preview.sample.some((r) => r[f.name] != null && r[f.name] !== "")).slice(0, 9).map((f) => ({ key: f.name, label: f.label, sortable: false, render: (r: R) => f.type === "date" ? day(r[f.name]) : String(r[f.name] ?? "") }))} /></Section>}
        <div className="flex justify-end gap-2"><Button variant="outline" disabled={discard.isPending} onClick={() => discard.mutate(undefined)}>Discard</Button><Button disabled={!preview.valid_count || !!changed || commit.isPending} onClick={() => commit.mutate(undefined)}>Import {plural(preview.valid_count, "record")}</Button></div>
      </>}
      <Section flush title="Import history"><Load q={history}>{(h) => <DataTable caption="Import history" rows={h} rowKey={(r) => r.id} empty="No imports yet" columns={[{ key: "at", label: "Date", render: (r) => <span className="num">{day(r.at)}</span> }, { key: "label", label: "Type" }, { key: "file_name", label: "File" }, { key: "valid", label: "Valid rows", numeric: true, render: (r) => `${r.valid} of ${r.rows}` }, { key: "duplicates", label: "Duplicates", numeric: true }, { key: "status", label: "Status", render: (r) => <Status value={r.status} /> }, { key: "by", label: "By" }]} />}</Load></Section>
    </div>
  );
}

function Browse() {
  const types = useApi<Type[]>("/imports/types"), url = useUrlState(), key = url.get("type"), list = types.data?.filter((t) => !["projects", "tasks"].includes(t.key));
  return <div className="space-y-6"><Field label="Record type" className="max-w-xs"><Select value={key} onChange={(e) => url.set({ type: e.target.value })}><option value="">Choose</option>{list?.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}</Select></Field>{key ? <RecordManager key={key} resource={key} search /> : <Section><Empty title="Choose a record type to view and edit its records" /></Section>}</div>;
}

export default function DataManagement() {
  useTitle("Data Management");
  const url = useUrlState(), me = useMe().data, tab = url.get("tab") || "import";
  if (me && !me.permissions.includes("data.import")) return <Section><Empty title="Data Management is not available for your role" /></Section>;
  return (
    <>
      <PageHeader title="Data Management" description={me && (me.workspace.is_demo ? "Imports go to the demonstration workspace. Organization records live in a separate workspace and never mix with these." : "Imports go to the organization workspace. Demonstration records cannot be added here.")} />
      <div className="mb-6"><Tabs label="Data sections" value={tab} onChange={(v) => url.set({ tab: v === "import" ? null : v })} items={[{ key: "import", label: "Import" }, { key: "records", label: "Records" }]} /></div>
      {tab === "records" ? <Browse /> : <ImportTab />}
    </>
  );
}
