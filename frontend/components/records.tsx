"use client";
import { useEffect, useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { api } from "@/lib/api";
import { day, money, number } from "@/lib/format";
import { useApi, useLookup, useMeta, useSave } from "@/lib/hooks";
import type { FieldMeta, Row } from "@/lib/types";
import { cn } from "@/lib/utils";
import { type Column, DataTable } from "./table";
import { Button, Checkbox, Field, Input, Select, Textarea } from "./ui/controls";
import { Dialog } from "./ui/overlays";
import { Load, Section, Status } from "./ui/layout";

export function LookupSelect({ table, value, onChange, params, placeholder = "Choose", required, ...p }: { table: string; value: number | null | undefined; onChange: (v: number | null) => void; params?: Record<string, any>; placeholder?: string; required?: boolean; id?: string; "aria-label"?: string; disabled?: boolean }) {
  const q = useLookup(table, params);
  return <Select {...p} required={required} value={value ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}><option value="">{q.isPending ? "Loading" : placeholder}</option>{q.data?.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</Select>;
}

export function MetaInput({ field: f, value, onChange, params }: { field: FieldMeta; value: any; onChange: (v: any) => void; params?: Record<string, any> }) {
  const text = value ?? "";
  if (f.type === "boolean") return <Checkbox label={f.label} checked={!!value} onCheckedChange={(v) => onChange(v === true)} />;
  const input = f.type === "ref" ? <LookupSelect table={f.ref!} value={value} onChange={onChange} params={params} required={f.required} placeholder={f.required ? "Choose" : "None"} />
    : f.type === "select" ? <Select value={text} required={f.required} onChange={(e) => onChange(e.target.value || null)}>{(!f.default || !text) && <option value="">Choose</option>}{f.options!.map((o) => <option key={o}>{o}</option>)}</Select>
    : f.type === "longtext" ? <Textarea value={text} onChange={(e) => onChange(e.target.value)} />
    : <Input type={f.type === "date" ? "date" : f.type === "text" ? "text" : "number"} step={f.type === "integer" ? 1 : "any"} value={text} required={f.required} onChange={(e) => onChange(e.target.value === "" ? null : f.type === "number" || f.type === "integer" ? Number(e.target.value) : e.target.value)} />;
  return <Field label={f.label} required={f.required} hint={f.help}>{input}</Field>;
}

/** Create or edit any record type the API describes. `fixed` values are sent but not shown. */
export function RecordDialog({ resource, record, fixed = {}, open, onClose, title, path, skip, preset }: { preset?: Record<string, any> | null; resource: string; record?: Row | null; fixed?: Record<string, any>; open: boolean; onClose: () => void; title?: string; path?: string; skip?: string[] }) {
  const meta = useMeta(open ? resource : null);
  const [values, setValues] = useState<Record<string, any>>({});
  const fields = useMemo(() => meta.data?.fields.filter((f) => !(f.name in fixed) && !skip?.includes(f.name)) ?? [], [meta.data]);
  useEffect(() => { if (open && meta.data) setValues(Object.fromEntries(meta.data.fields.map((f) => [f.name, record ? record[f.name] : preset?.[f.name] ?? f.default]))); }, [open, meta.data, record]);
  const base = path ?? `/records/${resource}`;
  const save = useSave((v: Record<string, any>) => (record ? api.patch(`${base}/${record.id}`, v) : api.post(base, v)), { success: `${meta.data?.label ?? "Record"} saved`, done: onClose });
  const name = meta.data?.label.toLowerCase() ?? "record";
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()} side title={title ?? `${record ? "Edit" : "Add"} ${name}`}>
      <Load q={meta}>{() => (
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate({ ...Object.fromEntries(fields.map((f) => [f.name, f.type === "longtext" || f.type === "text" ? values[f.name] ?? "" : values[f.name] ?? null])), ...fixed }); }}>
          {fields.map((f) => <div key={f.name} className={cn(f.type === "longtext" && "sm:col-span-2")}><MetaInput field={f} value={values[f.name]} onChange={(v) => setValues((s) => ({ ...s, [f.name]: v }))} params={f.ref && fixed.project_id && ["tasks", "milestones"].includes(f.ref) ? { project_id: fixed.project_id } : undefined} /></div>)}
          {save.error && <p role="alert" className="text-[13px] text-critical sm:col-span-2">{save.error.message}</p>}
          <div className="flex justify-end gap-2 border-t pt-4 sm:col-span-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving" : "Save"}</Button></div>
        </form>
      )}</Load>
    </Dialog>
  );
}

export function ConfirmDialog({ open, onClose, title, text, confirm, onConfirm, danger, pending }: { open: boolean; onClose: () => void; title: string; text: React.ReactNode; confirm: string; onConfirm: () => void; danger?: boolean; pending?: boolean }) {
  return <Dialog open={open} onOpenChange={(o) => !o && onClose()} title={title}><div className="text-muted">{text}</div><div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button variant={danger ? "danger" : "primary"} disabled={pending} onClick={onConfirm}>{confirm}</Button></div></Dialog>;
}

export function cell(f: FieldMeta, r: Row): React.ReactNode {
  const v = r[f.name];
  if (v === null || v === undefined || v === "") return <span className="text-muted">None</span>;
  if (f.type === "ref") return r._labels?.[f.name] ?? v;
  if (f.type === "date") return <span className="num whitespace-nowrap">{day(v)}</span>;
  if (f.type === "boolean") return v ? "Yes" : "No";
  if (f.money) return money(v);
  if (f.type === "number" || f.type === "integer") return number(v, 2);
  if (f.name === "status") return <Status value={v} />;
  if (f.name === "url" && /^https?:\/\//.test(v)) return <a href={v} target="_blank" rel="noreferrer" className="text-brand underline decoration-sky underline-offset-4">Open link</a>;
  if (Array.isArray(v)) return v.length ? v.map((x) => (typeof x === "object" ? x.text ?? x.title ?? "" : x)).join(", ") : <span className="text-muted">None</span>;
  return <span className="line-clamp-2 min-w-24">{String(v)}</span>;
}

/** Searchable list of one record type with add, edit and delete where the role allows it. */
export function RecordManager({ resource, title, note, fixed, columns, params, extra, canEdit = true, search }: { resource: string; title?: string; note?: string; fixed?: Record<string, any>; columns?: string[]; params?: Record<string, any>; extra?: Column<Row>[]; canEdit?: boolean; search?: boolean }) {
  const meta = useMeta(resource);
  const [text, setText] = useState("");
  const q = useApi<{ items: Row[]; total: number }>(`/records/${resource}`, { ...fixed, ...params, search: text, limit: 500 });
  const [editing, setEditing] = useState<Row | null>(null), [open, setOpen] = useState(false), [removing, setRemoving] = useState<Row | null>(null);
  const remove = useSave((r: Row) => api.delete(`/records/${resource}/${r.id}`), { success: "Deleted", done: () => setRemoving(null) });
  const write = canEdit && !!meta.data?.can_write;
  const fields = meta.data?.fields.filter((f) => !(fixed && f.name in fixed) && (columns ? columns.includes(f.name) : f.type !== "longtext")) ?? [];
  const label = meta.data?.label ?? "Record";
  const cols: Column<Row>[] = [
    ...(columns ? columns.map((c) => fields.find((f) => f.name === c)).filter((f): f is FieldMeta => !!f) : fields.slice(0, 7)).map((f) => ({ key: f.name, label: f.label, numeric: f.type === "number" || f.type === "integer", render: (r: Row) => cell(f, r), value: (r: Row) => (f.type === "ref" ? r._labels?.[f.name] : r[f.name]) })),
    ...(extra ?? []),
    ...(write ? [{ key: "_", label: "", sortable: false, className: "text-right whitespace-nowrap", render: (r: Row) => <><Button size="sm" variant="ghost" onClick={() => { setEditing(r); setOpen(true); }}>Edit</Button><Button size="sm" variant="ghost" className="text-critical" onClick={() => setRemoving(r)}>Delete</Button></> }] : []),
  ];
  return (
    <Section flush title={title ?? `${label} records`} note={note} actions={<>{search && <Input type="search" aria-label={`Search ${label.toLowerCase()} records`} placeholder="Search" className="h-8 w-44" value={text} onChange={(e) => setText(e.target.value)} />}{write && <Button size="sm" variant="outline" onClick={() => { setEditing(null); setOpen(true); }}><Plus />Add {label.toLowerCase()}</Button>}</>}>
      <Load q={q}>{(d) => <><DataTable caption={title ?? label} columns={cols} rows={d.items} rowKey={(r) => r.id} pageSize={25} empty={text ? "No matches" : `No ${label.toLowerCase()} records yet`} emptyText={write && !text ? `Use "Add ${label.toLowerCase()}" to create the first one.` : undefined} />{d.total > d.items.length && <p className="border-t px-5 py-3 text-[13px] text-muted">The first {d.items.length} of {d.total} records are loaded. Search to narrow the list.</p>}</>}</Load>
      <RecordDialog resource={resource} record={editing} fixed={fixed} open={open} onClose={() => setOpen(false)} />
      <ConfirmDialog open={!!removing} onClose={() => setRemoving(null)} danger pending={remove.isPending} title={`Delete this ${label.toLowerCase()}?`} text="This removes the record permanently. The deletion is kept in the audit trail." confirm="Delete" onConfirm={() => removing && remove.mutate(removing)} />
    </Section>
  );
}
