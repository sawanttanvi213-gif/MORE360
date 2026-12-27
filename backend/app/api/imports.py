"""CSV and Excel import: read, map columns, validate, preview, confirm."""
import csv
import io
import json
import re
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.config import get_settings
from ..core.security import CurrentUser, get_db, require
from ..core.util import clean
from ..services import records as rec
from ..services.audit import audit

router = APIRouter(prefix="/imports", tags=["imports"])
SYNTHETIC_MARKER = re.compile(r"\bsynthetic\b|\bdemo[- ]?(data|record|workspace)\b", re.IGNORECASE)
EXAMPLES = {"date": "2026-01-31", "integer": "10", "number": "12.5", "boolean": "yes"}


def allowed(user: CurrentUser) -> list[str]:
    out = []
    for key, res in rec.RESOURCES.items():
        if not res.importable or not user.can(res.permission) or (res.finance and user.finance_scope == "none") or (key in ("participants", "attendance", "surveys") and not user.sees_participants):
            continue
        out.append(key)
    return out


def resource(user: CurrentUser, key: str) -> rec.Resource:
    res = rec.get_resource(key)
    if key not in allowed(user):
        raise HTTPException(403, "Your role cannot import this record type.")
    return res


@router.get("/types")
def types(db: Session = Depends(get_db), user: CurrentUser = Depends(require("data.import"))):
    """Record types that belong to one department are offered only when the workspace has that department."""
    present = set(db.scalars(select(m.Department.code)))
    return [{"key": k, "label": rec.RESOURCES[k].label, "fields": rec.fields_of(rec.RESOURCES[k])} for k in allowed(user) if rec.RESOURCES[k].department in (None, *present)]


@router.get("/template/{key}")
def template(key: str, format: str = "xlsx", user: CurrentUser = Depends(require("data.import"))):
    res = resource(user, key)
    fields = rec.fields_of(res)
    if format == "csv":
        out = io.StringIO()
        csv.writer(out).writerow([f["name"] for f in fields])
        return Response(out.getvalue().encode("utf-8-sig"), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="more360-{key}-template.csv"'})
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    guide = wb.create_sheet("Guide")
    guide.append(["Column", "Required", "Type", "Allowed values or example"])
    for i, f in enumerate(fields, 1):
        c = ws.cell(1, i, f["name"])
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="365FB0")
        ws.column_dimensions[c.column_letter].width = max(14, len(f["name"]) + 4)
        hint = ", ".join(f["options"]) if f["options"] else f"Name or code of an existing {f['ref'].rstrip('s').replace('_', ' ')}" if f["ref"] else f["help"] or EXAMPLES.get(f["type"], "Text")
        guide.append([f["name"], "Yes" if f["required"] else "No", "reference" if f["ref"] else f["type"], hint])
    for c, w in zip("ABCD", (28, 10, 12, 70), strict=True):
        guide.column_dimensions[c].width = w
    ws.freeze_panes = "A2"
    out = io.BytesIO()
    wb.save(out)
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="more360-{key}-template.xlsx"'})


def read_file(name: str, raw: bytes) -> tuple[list[str], list[list]]:
    s = get_settings()
    if len(raw) > s.max_import_bytes:
        raise HTTPException(413, f"The file is larger than {s.max_import_bytes // 1_000_000} MB.")
    if name.lower().endswith(".csv"):
        for enc in ("utf-8-sig", "cp1252"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise HTTPException(422, "The file's text could not be read. Save it as CSV UTF-8.")
        rows = [list(r) for r in csv.reader(io.StringIO(text))]
    elif name.lower().endswith(".xlsx"):
        try:
            sheet = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
            rows = []
            for i, r in enumerate(sheet.iter_rows(values_only=True)):
                if i > s.max_import_rows + 1:
                    break
                rows.append(list(r))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(422, "This Excel file could not be opened. Save it again as .xlsx and retry.") from exc
    else:
        raise HTTPException(422, "Upload a .csv or .xlsx file.")
    rows = [r for r in rows if any(v not in (None, "") for v in r)]
    if not rows:
        raise HTTPException(422, "The file is empty.")
    header = [str(h or "").strip() for h in rows[0]]
    if len(rows) - 1 > s.max_import_rows:
        raise HTTPException(422, f"Import at most {s.max_import_rows:,} rows at a time.")
    return header, rows[1:]


def norm(v: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(v).lower())


def guess_mapping(header: list[str], fields: list[dict]) -> dict[str, str]:
    """Field name to file column."""
    columns = {norm(h): h for h in header if h}
    out = {}
    for f in fields:
        for candidate in (f["name"], f["label"], f["name"].removesuffix("_id")):
            if norm(candidate) in columns:
                out[f["name"]] = columns[norm(candidate)]
                break
    return out


def convert(value, f: dict, refs: dict):
    """Raw cell to a value the validator accepts. Raises ValueError with a readable reason."""
    if isinstance(value, str):
        value = value.strip()
    if value in (None, ""):
        return None
    if f["ref"]:
        found = refs[f["name"]].get(norm(value))
        if not found:
            raise ValueError(f"no {f['label'].lower()} called '{value}' exists in this workspace")
        if len(found) > 1:
            raise ValueError(f"'{value}' matches {len(found)} records. Use the code instead")
        return next(iter(found))
    if f["type"] == "date":
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError as exc:
            raise ValueError(f"'{value}' is not a date (use YYYY-MM-DD)") from exc
    if f["type"] == "boolean":
        t = str(value).lower()
        if t in ("yes", "true", "1", "y"):
            return True
        if t in ("no", "false", "0", "n"):
            return False
        raise ValueError(f"'{value}' is not yes or no")
    if f["type"] in ("number", "integer"):
        try:
            n = float(str(value).replace(",", "").replace("$", ""))
        except ValueError as exc:
            raise ValueError(f"'{value}' is not a number") from exc
        if n != n or n in (float("inf"), float("-inf")):
            raise ValueError(f"'{value}' is not a number")
        if f["type"] == "integer":
            if n != int(n):
                raise ValueError(f"'{value}' is not a whole number")
            return int(n)
        return n
    if f["options"]:
        return next((o for o in f["options"] if norm(o) == norm(value)), str(value))
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


def reference_index(db: Session, fields: list[dict]) -> dict:
    out = {}
    for f in fields:
        if f["ref"]:
            model = rec.RESOURCES[f["ref"]].model if f["ref"] in rec.RESOURCES else rec.LOOKUP_ONLY[f["ref"]]
            index: dict[str, set] = {}
            for o in db.scalars(select(model)):
                for label in {rec.label_of(o), *(str(getattr(o, c)) for c in ("code", "name", "title", "pseudonym", "reference", "cohort", "path") if getattr(o, c, None))}:
                    index.setdefault(norm(label), set()).add(o.id)
            out[f["name"]] = index
    return out


@router.post("/preview")
async def preview(resource_key: str = Form(), file: UploadFile = File(), mapping: str = Form(""), db: Session = Depends(get_db), user: CurrentUser = Depends(require("data.import"))):
    res = resource(user, resource_key)
    rec.check_review(db, user, res)
    header, rows = read_file(file.filename or "", await file.read(get_settings().max_import_bytes + 1))
    fields = rec.fields_of(res)
    try:
        chosen = {k: v for k, v in json.loads(mapping).items() if v} if mapping else guess_mapping(header, fields)
    except (ValueError, AttributeError) as exc:
        raise HTTPException(422, "The column mapping is not readable.") from exc
    unknown = [v for v in chosen.values() if v not in header]
    if unknown:
        raise HTTPException(422, f"The file has no column called '{unknown[0]}'.")
    missing = [f["label"] for f in fields if f["required"] and f["name"] not in chosen]
    position = {h: i for i, h in enumerate(header)}
    by_name, refs = {f["name"]: f for f in fields}, reference_index(db, fields)
    errors, valid, duplicates = [], [], 0
    if missing:
        errors.append({"row": None, "errors": [f"Map a column to: {', '.join(missing)}"]})
    else:
        keyed = [k for k in res.natural_key if k in by_name]
        existing = set()
        if keyed:
            for o in db.execute(select(*(res.model.__table__.c[k] for k in keyed))):
                existing.add(tuple(norm(clean(v)) for v in o))
        for n, row in enumerate(rows, 2):
            problems, data = [], {}
            if user.data_origin == "operational" and any(isinstance(v, str) and SYNTHETIC_MARKER.search(v) for v in row):
                errors.append({"row": n, "errors": ["This row is labelled as synthetic or demo data, which cannot enter the organization workspace"]})
                continue
            for name, column in chosen.items():
                if name not in by_name:
                    continue
                cell = row[position[column]] if position[column] < len(row) else None
                try:
                    v = convert(cell, by_name[name], refs)
                    if v is not None:
                        data[name] = v
                except ValueError as exc:
                    problems.append(f"{by_name[name]['label']}: {exc}")
            if not problems:
                values, problems = rec.validate(res, data)
                if not problems:
                    try:
                        rec.check_write(db, user, res, values)
                    except HTTPException as exc:
                        problems = [exc.detail]
            else:
                values = {}
            if problems:
                errors.append({"row": n, "errors": problems})
                continue
            key = tuple(norm(clean(values.get(k))) for k in keyed)
            if keyed and key in existing:
                duplicates += 1
                errors.append({"row": n, "errors": ["Duplicate: this record already exists or appears earlier in the file"], "duplicate": True})
                continue
            existing.add(key)
            valid.append(values)
    batch = m.ImportBatch(resource=resource_key, file_name=(file.filename or "file")[:200], mapping=chosen, valid_rows=clean(valid), errors=errors[:500], row_count=len(rows), valid_count=len(valid), duplicate_count=duplicates, created_by=user.name)
    db.add(batch)
    rec.commit(db)
    return clean({"id": batch.id, "resource": resource_key, "label": res.label, "header": header, "mapping": chosen, "fields": fields, "row_count": len(rows), "valid_count": len(valid), "error_count": len(errors) - duplicates, "duplicate_count": duplicates, "errors": errors[:100], "sample": valid[:10]})


@router.post("/{batch_id}/commit")
def commit(batch_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("data.import"))):
    """Adds every valid row, or none if any of them fails."""
    b = db.scalar(select(m.ImportBatch).where(m.ImportBatch.id == batch_id).with_for_update())
    if b is None:
        raise HTTPException(404, "Import not found.")
    if b.status != "Previewed":
        raise HTTPException(409, f"This import was already {b.status.lower()}.")
    if not b.valid_rows:
        raise HTTPException(422, "There are no valid rows to import.")
    res = resource(user, b.resource)
    rec.check_review(db, user, res)
    for i, row in enumerate(b.valid_rows, 1):
        values, problems = rec.validate(res, row)
        if problems:
            raise HTTPException(422, f"Row {i} is no longer valid: {'; '.join(problems)}. Preview the file again.")
        rec.check_write(db, user, res, values)
        rec.before_save(db, user, res, values)
        obj = res.model(**values)
        if b.resource == "projects":
            obj.last_update = user.today
        if b.resource == "documents":
            obj.added_by, obj.added_on = user.name, user.today
        if b.resource in ("projects", "tasks") and values.get("status") in ("Completed", "Done"):
            obj.completed_date = values.get("target_date") or values.get("due_date") or user.today
        db.add(obj)
        try:
            rec.flush(db)
        except HTTPException as exc:
            raise HTTPException(exc.status_code, f"Row {i}: {exc.detail} Nothing was imported.") from exc
    b.status, b.committed_at, b.valid_rows = "Committed", datetime.now(UTC), []
    audit(db, user, "imported", b.resource, None, f"Imported {b.valid_count} {res.label.lower()} records from {b.file_name}")
    rec.commit(db)
    return {"imported": b.valid_count}


@router.post("/{batch_id}/discard")
def discard(batch_id: int, db: Session = Depends(get_db), _user: CurrentUser = Depends(require("data.import"))):
    b = db.get(m.ImportBatch, batch_id)
    if b is None or b.status != "Previewed":
        raise HTTPException(409, "Only a previewed import can be discarded.")
    b.status, b.valid_rows = "Discarded", []
    rec.commit(db)
    return {"ok": True}


@router.get("")
def history(db: Session = Depends(get_db), _user: CurrentUser = Depends(require("data.import"))):
    return clean([{"id": b.id, "resource": b.resource, "label": rec.RESOURCES[b.resource].label, "file_name": b.file_name, "status": b.status, "rows": b.row_count, "valid": b.valid_count, "duplicates": b.duplicate_count, "by": b.created_by, "at": b.created_at, "errors": b.errors[:20]} for b in db.scalars(select(m.ImportBatch).order_by(m.ImportBatch.id.desc()).limit(50))])
