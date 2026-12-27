"""One engine for every simple record type: metadata, forms, validation, listing and permissions.

Department workspaces, project tabs and imports all use it, which is why seven departments do not need seven
applications.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from fastapi import HTTPException
from pydantic import ValidationError as PydanticError
from pydantic import create_model
from sqlalchemy import Boolean, Date, Float, Integer, Numeric, Text, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import finance
from ..core.db import InvalidReference
from ..core.security import CurrentUser
from ..core.util import clean, find_cycle
from .audit import audit

HIDDEN = {"id", "org_id", "data_origin", "created_at"}
LABEL_COLUMNS = ("name", "title", "pseudonym", "code")


@dataclass
class Resource:
    model: type
    label: str
    permission: str = "records.write"
    department: str | None = None  # fixed owning department code, when the table belongs to one
    finance: bool = False  # whole record is financial
    finance_fields: tuple[str, ...] = ()
    readonly: tuple[str, ...] = ()
    order: str = "id"
    descending: bool = False
    computed: Callable | None = None
    natural_key: tuple[str, ...] = ()  # for duplicate detection on import
    importable: bool = True
    search: tuple[str, ...] = ()
    notes: dict[str, str] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return self.model.__tablename__


CAMPAIGN_MONEY = ("budget", "ad_spend", "other_spend", "attributed_revenue")
RESOURCES: dict[str, Resource] = {r.key: r for r in [
    Resource(m.Employee, "Employee", "settings.write", natural_key=("code",), order="name"),
    Resource(m.EmployeeRate, "Hourly cost", "finance.write", finance=True, natural_key=("employee_id",)),
    Resource(m.EmployeeSkill, "Employee skill", "settings.write", natural_key=("employee_id", "skill_id")),
    Resource(m.Skill, "Skill", "settings.write", natural_key=("name",), order="name"),
    Resource(m.ResourceAvailability, "Planned leave", "records.write", natural_key=("employee_id", "start_date"), order="start_date", descending=True),
    Resource(m.StrategicObjective, "Strategic objective", "settings.write", natural_key=("code",), order="code"),
    Resource(m.ProjectAssignment, "Assignment", "projects.write", natural_key=("project_id", "employee_id", "start_date"), order="start_date"),
    Resource(m.ProjectSkillNeed, "Skill need", "projects.write", natural_key=("project_id", "skill_id")),
    Resource(m.ProjectDependency, "Dependency", "projects.write", natural_key=("project_id", "depends_on_id")),
    Resource(m.Milestone, "Milestone", "tasks.write", natural_key=("project_id", "name"), order="due_date"),
    Resource(m.TimeEntry, "Time entry", "tasks.write", natural_key=("employee_id", "project_id", "entry_date", "task_id"), order="entry_date", descending=True),
    Resource(m.ProjectFinancial, "Project forecast", "finance.write", finance=True, natural_key=("project_id",)),
    Resource(m.FundingSource, "Funding source", "finance.write", finance=True, natural_key=("name",), order="name"),
    Resource(m.Budget, "Budget line", "finance.write", finance=True, natural_key=("project_id", "category", "approved_on"), order="category"),
    Resource(m.Expense, "Expense", "finance.write", finance=True, natural_key=("reference",), order="expense_date", descending=True, search=("description", "reference")),
    Resource(m.Revenue, "Revenue", "finance.write", finance=True, natural_key=("project_id", "received_on", "description"), order="received_on", descending=True),
    Resource(m.Decision, "Decision", "projects.write", order="raised_on", descending=True, readonly=("status", "outcome", "decided_by", "decided_on", "scenario_id"), importable=False),
    Resource(m.Kpi, "KPI", "records.write", natural_key=("name",), order="name"),
    Resource(m.KpiObservation, "KPI value", "records.write", natural_key=("kpi_id", "period"), order="period", descending=True),
    Resource(m.ImpactRecord, "Impact record", "records.write", natural_key=("project_id", "level", "name")),
    Resource(m.Program, "Program cohort", department="YOUTH", natural_key=("name", "cohort"), order="start_date", descending=True),
    Resource(m.ProgramTeam, "Program team", department="YOUTH", natural_key=("program_id", "name"), order="name", finance_fields=("budget", "spent")),
    Resource(m.Participant, "Participant", department="YOUTH", natural_key=("pseudonym",), order="pseudonym", search=("pseudonym",), notes={"pseudonym": "Use a code such as YP-0001. Never enter a name."}),
    Resource(m.Attendance, "Attendance", department="YOUTH", natural_key=("participant_id", "week"), order="week"),
    Resource(m.Deliverable, "Deliverable", department="YOUTH", natural_key=("team_id", "week", "name"), order="week"),
    Resource(m.Survey, "Survey response", department="YOUTH", natural_key=("participant_id", "phase")),
    Resource(m.Partner, "Partner", natural_key=("name",), order="name"),
    Resource(m.CommunityEvent, "Community event", department="COMMUNITY", natural_key=("name", "event_date"), order="event_date", descending=True),
    Resource(m.Campaign, "Campaign", department="MARKETING", natural_key=("name", "start_date"), order="start_date", descending=True, finance_fields=CAMPAIGN_MONEY, computed=finance.campaign_measures),
    Resource(m.MarketingPost, "Post", department="MARKETING", natural_key=("title", "channel", "publish_date"), order="publish_date", descending=True),
    Resource(m.MarketingMetric, "Website month", department="MARKETING", natural_key=("period", "source"), order="period", descending=True),
    Resource(m.PropertyOpportunity, "Property opportunity", department="REALESTATE", finance=True, natural_key=("name",), order="name", computed=finance.property_measures),
    Resource(m.ResearchOpportunity, "Research opportunity", department="ENERGY", natural_key=("name",), order="name", computed=finance.energy_measures),
    Resource(m.WebPage, "Website page", department="DIGITAL", natural_key=("path",), order="title"),
    Resource(m.ContentRequest, "Content request", department="DIGITAL", natural_key=("page_id", "request", "requested_on"), order="requested_on", descending=True),
    Resource(m.AdminItem, "Administrative item", department="ADMIN", natural_key=("title", "due_date"), order="due_date"),
    Resource(m.Document, "Document", natural_key=("title", "url"), order="added_on", descending=True, readonly=("added_by", "added_on")),
    Resource(m.MeetingNote, "Meeting note", natural_key=("title", "held_on"), order="held_on", descending=True),
    # Used by imports only. Pages use the dedicated project and task endpoints.
    Resource(m.Project, "Project", "projects.write", natural_key=("code",), order="code", readonly=("status_before_archive", "last_update", "completed_date")),
    Resource(m.Task, "Task", "tasks.write", natural_key=("project_id", "title", "due_date"), order="due_date", readonly=("completed_date", "parent_id", "meeting_id")),
]}
LOOKUP_ONLY = {"departments": m.Department, "tasks": m.Task, "users": m.User, "project_evaluations": m.ProjectEvaluation, "scenarios": m.Scenario}


def get_resource(key: str) -> Resource:
    if key not in RESOURCES:
        raise HTTPException(404, "Unknown record type.")
    return RESOURCES[key]


def label_of(obj) -> str:
    if isinstance(obj, m.Project):
        return f"{obj.code} {obj.name}"
    if isinstance(obj, m.Program):
        return f"{obj.name}, {obj.cohort}"
    for c in LABEL_COLUMNS:
        if getattr(obj, c, None):
            return str(getattr(obj, c))
    return f"#{obj.id}"


# ---------------------------------------------------------------- metadata
def fields_of(res: Resource) -> list[dict]:
    out = []
    for col in res.model.__table__.columns:
        if col.name in HIDDEN or col.name in res.readonly:
            continue
        ref = next((fk.column.table.name for fk in col.foreign_keys if fk.column.table.name != "organizations"), None)
        options = col.info.get("options")
        if ref:
            kind = "ref"
        elif options:
            kind = "select"
        elif isinstance(col.type, Boolean):
            kind = "boolean"
        elif isinstance(col.type, Date):
            kind = "date"
        elif isinstance(col.type, (Integer, Float, Numeric)):
            kind = "integer" if isinstance(col.type, Integer) else "number"
        else:
            kind = "longtext" if isinstance(col.type, Text) else "text"
        default = col.default.arg if col.default is not None and not callable(getattr(col.default, "arg", None)) else None
        out.append({
            "name": col.name, "label": col.name.removesuffix("_id").replace("_", " ").capitalize().replace("Kpi", "KPI"), "type": kind, "options": options, "ref": ref,
            "required": not col.nullable and default is None and kind not in ("longtext", "boolean"), "default": default, "help": res.notes.get(col.name),
            "money": col.name in res.finance_fields or (res.finance and isinstance(col.type, Numeric)),
        })
    return out


_schemas: dict[str, type] = {}


def schema_for(res: Resource):
    """A Pydantic model built from the table, used for form and import validation."""
    if res.key not in _schemas:
        types = {"integer": int, "number": float, "date": date, "boolean": bool, "ref": int}
        spec = {}
        for f in fields_of(res):
            t = types.get(f["type"], str)
            if f["required"]:
                spec[f["name"]] = (t, ...)
            else:
                nullable = res.model.__table__.columns[f["name"]].nullable
                spec[f["name"]] = (t | None if nullable else t, f["default"] if f["default"] is not None else (None if nullable else {"boolean": False}.get(f["type"], "")))
        _schemas[res.key] = create_model(f"{res.model.__name__}In", **spec)
    return _schemas[res.key]


def validate(res: Resource, data: dict) -> tuple[dict, list[str]]:
    known = {f["name"]: f for f in fields_of(res)}
    data = {k: v for k, v in data.items() if k in known}
    data = {k: (None if v == "" and known[k]["type"] not in ("text", "longtext") else v) for k, v in data.items()}
    data = {k: v for k, v in data.items() if v is not None or not known[k]["required"]}
    data = {k: v for k, v in data.items() if not (v is None and not res.model.__table__.columns[k].nullable)}
    errors = []
    try:
        values = schema_for(res)(**data).model_dump()
    except PydanticError as exc:
        for e in exc.errors():
            f = known[str(e["loc"][0])]
            errors.append(f"{f['label']}: " + ("required" if e["type"] == "missing" else friendly(e)))
        return {}, errors
    for name, f in known.items():
        v = values.get(name)
        if f["required"] and isinstance(v, str) and not v.strip():
            errors.append(f"{f['label']}: required")
        if f["options"] and v is not None and v not in f["options"]:
            errors.append(f"{f['label']}: '{v}' is not one of {', '.join(f['options'])}")
        if f["type"] in ("integer", "number") and v is not None and v < 0 and name not in ("feasibility",):
            errors.append(f"{f['label']}: cannot be negative")
        if f["type"] == "text" and isinstance(v, str) and len(v) > (res.model.__table__.columns[name].type.length or 200):
            errors.append(f"{f['label']}: too long")
    for a, b in (("start_date", "end_date"), ("start_date", "target_date")):
        if values.get(a) and values.get(b) and values[b] < values[a]:
            errors.append(f"{known[b]['label']}: must not be before {known[a]['label'].lower()}")
    return values, errors


def friendly(e: dict) -> str:
    kind = e["type"]
    if kind.startswith("date"):
        return f"'{e['input']}' is not a date (use YYYY-MM-DD)"
    if kind.startswith(("int", "float")):
        return f"'{e['input']}' is not a {'whole number' if kind.startswith('int') else 'number'}"
    return e["msg"].lower()


# ---------------------------------------------------------------- permissions
def department_of(db: Session, res: Resource, values: dict) -> int | None:
    if res.department:
        return db.scalar(select(m.Department.id).where(m.Department.code == res.department))
    if values.get("department_id"):
        return values["department_id"]
    if values.get("project_id"):
        return db.scalar(select(m.Project.department_id).where(m.Project.id == values["project_id"]))
    if values.get("employee_id"):
        return db.scalar(select(m.Employee.department_id).where(m.Employee.id == values["employee_id"]))
    if values.get("kpi_id"):
        return db.scalar(select(m.Kpi.department_id).where(m.Kpi.id == values["kpi_id"]))
    return None


PARTICIPANT_RECORDS = ("participants", "attendance", "surveys")


def privacy_review(db: Session) -> dict | None:
    return db.scalar(select(m.OrgSetting.value).where(m.OrgSetting.key == "privacy_review"))


def check_review(db: Session, user: CurrentUser, res: Resource) -> None:
    """Row policy repeats this for new rows (migration 0003)."""
    if res.key in PARTICIPANT_RECORDS and user.data_origin == "operational" and privacy_review(db) is None:
        raise HTTPException(403, "Participant records are not accepted yet. An Executive Director must first record a completed privacy and security review in Settings.")


def check_write(db: Session, user: CurrentUser, res: Resource, values: dict) -> None:
    if not user.can(res.permission):
        raise HTTPException(403, f"Your role ({user.definition['name']}) cannot change this record.")
    dept = department_of(db, res, values)
    if not user.can_edit_department(dept):
        raise HTTPException(403, "You can only change records in your own department.")
    if res.finance and not user.sees_finance(dept):
        raise HTTPException(403, "Financial information is restricted for your role.")
    if res.key in ("participants", "attendance", "surveys") and not user.sees_participants:
        raise HTTPException(403, "Participant records are restricted for your role.")


def check_read(user: CurrentUser, res: Resource) -> None:
    if res.finance and user.finance_scope == "none":
        raise HTTPException(403, "Financial information is restricted for your role.")
    if res.key in ("participants", "attendance", "surveys") and not user.sees_participants:
        raise HTTPException(403, "Participant records are restricted for your role.")


# ---------------------------------------------------------------- reading
def serialize(db: Session, user: CurrentUser, res: Resource, rows: list) -> list[dict]:
    fields = [c for c in res.model.__table__.columns if c.name not in HIDDEN]
    labels: dict[str, dict[int, str]] = {}
    for col in fields:
        for fk in col.foreign_keys:
            table = fk.column.table.name
            ids = {getattr(r, col.name) for r in rows} - {None}
            model = RESOURCES[table].model if table in RESOURCES else LOOKUP_ONLY.get(table)
            if ids and model:
                labels[col.name] = {o.id: label_of(o) for o in db.scalars(select(model).where(model.id.in_(ids)))}
    dept_fixed = department_of(db, res, {}) if res.department else None
    show_money = user.sees_finance(dept_fixed) if res.department else user.finance_scope != "none"
    out = []
    for r in rows:
        item = {"id": r.id} | {c.name: getattr(r, c.name) for c in fields}
        if res.computed:
            item |= res.computed(r)
        if not show_money and res.finance_fields:
            hide = {*res.finance_fields, "spend", "cost_per_registration", "roas"}
            item = {k: None if k in hide else v for k, v in item.items()} | {"restricted": True}
        item["_labels"] = {k: v.get(getattr(r, k)) for k, v in labels.items() if getattr(r, k) is not None}
        out.append(clean(item))
    return out


def list_records(db: Session, user: CurrentUser, key: str, filters: dict, search: str = "", limit: int = 500, offset: int = 0) -> dict:
    res = get_resource(key)
    check_read(user, res)
    columns = res.model.__table__.columns
    conditions = []
    for name, value in filters.items():
        if name in columns and name not in ("org_id", "data_origin") and value not in ("", None):
            typ = columns[name].type
            try:
                value = value in ("true", "1", True) if isinstance(typ, Boolean) else int(value) if isinstance(typ, Integer) else date.fromisoformat(value) if isinstance(typ, Date) else value
            except ValueError as exc:
                raise HTTPException(422, f"Invalid filter value for {name}.") from exc
            conditions.append(columns[name] == value)
    if search:
        targets = res.search or tuple(c for c in ("name", "title", "description") if c in columns)
        if targets:
            conditions.append(or_(*(columns[c].ilike(f"%{search}%") for c in targets)))
    order = columns[res.order]
    query = select(res.model).where(*conditions).order_by(order.desc() if res.descending else order.asc(), columns["id"])
    total = db.scalar(select(func.count()).select_from(res.model).where(*conditions))
    rows = list(db.scalars(query.limit(limit).offset(offset)))
    return {"items": serialize(db, user, res, rows), "total": total}


def fetch(db: Session, res: Resource, record_id: int):
    obj = db.get(res.model, record_id)
    if obj is None:
        raise HTTPException(404, f"{res.label} not found.")
    return obj


# ---------------------------------------------------------------- writing
def as_values(obj) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


def before_save(db: Session, user: CurrentUser, res: Resource, values: dict, obj=None) -> None:
    """Rules that a column constraint cannot express."""
    if res.key == "project_dependencies":
        edges = [(a, b) for i, a, b in db.execute(select(m.ProjectDependency.id, m.ProjectDependency.project_id, m.ProjectDependency.depends_on_id)) if obj is None or i != obj.id]
        if values["project_id"] == values["depends_on_id"]:
            raise HTTPException(422, "A project cannot depend on itself.")
        if find_cycle(edges, (values["project_id"], values["depends_on_id"])):
            raise HTTPException(422, "This would create a circular dependency: the other project already depends on this one.")
    if res.key == "milestones" and values.get("completed_date") and values["completed_date"] > user.today:
        raise HTTPException(422, "Completion date cannot be in the future.")
    if res.key == "time_entries":
        if values["entry_date"] > user.today:
            raise HTTPException(422, "Time cannot be recorded for a future date.")
        if values.get("task_id") and db.scalar(select(m.Task.project_id).where(m.Task.id == values["task_id"])) != values["project_id"]:
            raise HTTPException(422, "The task belongs to a different project.")
    if res.key == "research_opportunities" and values.get("feasibility") is not None and not 1 <= values["feasibility"] <= 5:
        raise HTTPException(422, "Feasibility must be between 1 and 5.")
    if res.key == "expenses" and values["status"] == "Actual" and values["expense_date"] > user.today:
        raise HTTPException(422, "An actual expense cannot have a future date. Record it as Committed.")


TOUCHES_PROJECT = {"milestones", "meeting_notes", "project_assignments", "impact_records"}


def after_save(db: Session, user: CurrentUser, res: Resource, values: dict) -> None:
    if res.key in TOUCHES_PROJECT and values.get("project_id"):
        db.get(m.Project, values["project_id"]).last_update = user.today


def commit(db: Session) -> None:
    try:
        db.commit()
    except InvalidReference as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, explain_integrity(exc)) from exc


def flush(db: Session) -> None:
    try:
        db.flush()
    except InvalidReference as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, explain_integrity(exc)) from exc


def explain_integrity(exc: IntegrityError) -> str:
    diag = getattr(exc.orig, "diag", None)
    name = (diag.constraint_name or "") if diag else ""
    if name.startswith("uq_"):
        return "A record with the same identifying details already exists."
    if name.startswith("fk_"):
        return "This record is used by other records, so it cannot be removed. Archive it instead."
    if name.startswith("ck_"):
        return "A value is outside the allowed range."
    return "The change conflicts with existing data."


def create_record(db: Session, user: CurrentUser, key: str, data: dict, *, save: bool = True):
    res = get_resource(key)
    values, errors = validate(res, data)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    check_write(db, user, res, values)
    check_review(db, user, res)
    before_save(db, user, res, values)
    obj = res.model(**values)
    if key == "documents":
        if not values["url"].startswith(("https://", "http://")):
            raise HTTPException(422, "Url: enter a full web address starting with https://")
        obj.added_by, obj.added_on = user.name, user.today
    if key == "decisions":
        obj.status = "Pending"
    db.add(obj)
    flush(db)
    after_save(db, user, res, values)
    audit(db, user, "created", key, obj.id, f"Added {res.label.lower()}: {label_of(obj) if not res.finance else 'details restricted'}", project_id=values.get("project_id"))
    if save:
        commit(db)
    return obj


def update_record(db: Session, user: CurrentUser, key: str, record_id: int, data: dict):
    res = get_resource(key)
    obj = fetch(db, res, record_id)
    old = as_values(obj)
    check_write(db, user, res, old)
    values, errors = validate(res, {k: v for k, v in old.items() if k not in HIDDEN} | data)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    check_write(db, user, res, values)
    check_review(db, user, res)
    if key == "documents" and not values["url"].startswith(("https://", "http://")):
        raise HTTPException(422, "Url: enter a full web address starting with https://")
    before_save(db, user, res, values, obj)
    changes = {k: [old[k], v] for k, v in values.items() if old[k] != v}
    for k, v in values.items():
        setattr(obj, k, v)
    after_save(db, user, res, values)
    if key == "admin_items" and values["status"] == "Done" and old["status"] != "Done" and values["recurrence"] != "None" and values["due_date"]:
        from ..api.tasks import NEXT
        db.add(m.AdminItem(**values | {"status": "Open", "due_date": NEXT[values["recurrence"]](values["due_date"])}))
    if changes:
        audit(db, user, "updated", key, obj.id, f"Updated {res.label.lower()}: {', '.join(c.replace('_', ' ') for c in changes)}", project_id=values.get("project_id"), changes=changes)
    commit(db)
    return obj


def delete_record(db: Session, user: CurrentUser, key: str, record_id: int) -> None:
    res = get_resource(key)
    obj = fetch(db, res, record_id)
    old = as_values(obj)
    check_write(db, user, res, old)
    name = label_of(obj)
    db.delete(obj)
    audit(db, user, "deleted", key, record_id, f"Deleted {res.label.lower()}" + ("" if res.finance else f": {name}"), project_id=old.get("project_id"))
    commit(db)
