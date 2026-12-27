from datetime import date, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, current_user, get_db
from ..core.util import clean, find_cycle
from ..services import records as rec
from ..services.audit import audit
from .context import get_portfolio

router = APIRouter(tags=["tasks"])
CLOSED = ("Completed", "Cancelled", "Archived")  # tasks left in closed projects are history, not open work
OWN_FIELDS = {"status", "blocker", "link"}  # what someone without tasks.write may change on their own tasks


def view(db: Session, rows: list[m.Task], today: date) -> list[dict]:
    if not rows:
        return []
    ids = [t.id for t in rows]
    projects = {p.id: p for p in db.scalars(select(m.Project).where(m.Project.id.in_({t.project_id for t in rows})))}
    people = dict(db.execute(select(m.Employee.id, m.Employee.name)).all())
    hours = dict(db.execute(select(m.TimeEntry.task_id, func.sum(m.TimeEntry.hours)).where(m.TimeEntry.task_id.in_(ids)).group_by(m.TimeEntry.task_id)).all())
    deps: dict[int, list] = {}
    for tid, dep_id, title, status in db.execute(select(m.TaskDependency.task_id, m.Task.id, m.Task.title, m.Task.status).join(m.Task, m.Task.id == m.TaskDependency.depends_on_id).where(m.TaskDependency.task_id.in_(ids))):
        deps.setdefault(tid, []).append({"id": dep_id, "title": title, "done": status == "Done"})
    children: dict[int, list] = {}
    for _cid, parent, status in db.execute(select(m.Task.id, m.Task.parent_id, m.Task.status).where(m.Task.parent_id.in_(ids))):
        children.setdefault(parent, []).append(status == "Done")
    return clean([{
        "id": t.id, "title": t.title, "description": t.description, "project_id": t.project_id, "project": projects[t.project_id].name, "department_id": projects[t.project_id].department_id, "parent_id": t.parent_id,
        "meeting_id": t.meeting_id, "assignee_id": t.assignee_id, "assignee": people.get(t.assignee_id), "status": t.status, "priority": t.priority, "start_date": t.start_date, "due_date": t.due_date, "completed_date": t.completed_date,
        "estimated_hours": t.estimated_hours, "actual_hours": float(hours.get(t.id) or 0), "recurrence": t.recurrence, "blocker": t.blocker, "link": t.link, "depends_on": deps.get(t.id, []),
        "waiting": any(not d["done"] for d in deps.get(t.id, [])), "overdue": t.status != "Done" and projects[t.project_id].status not in CLOSED and t.due_date is not None and t.due_date < today, "subtasks": len(children.get(t.id, [])), "subtasks_done": sum(children.get(t.id, [])),
    } for t in rows])


@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), project_id: int | None = None, department_id: int | None = None, assignee_id: int | None = None, status: str | None = None,
               overdue: bool = False, search: str = "", due_from: date | None = None, due_to: date | None = None, limit: int = 300, offset: int = 0):
    where = []
    if project_id:
        where.append(m.Task.project_id == project_id)
    if department_id:
        where.append(m.Task.project_id.in_(select(m.Project.id).where(m.Project.department_id == department_id)))
    if assignee_id:
        where.append(m.Task.assignee_id == assignee_id)
    if not project_id and (overdue or status == "open"):
        where.append(m.Task.project_id.not_in(select(m.Project.id).where(m.Project.status.in_(CLOSED))))
    if status == "open":
        where.append(m.Task.status != "Done")
    elif status:
        where.append(m.Task.status == status)
    if overdue:
        where += [m.Task.status != "Done", m.Task.due_date < user.today]
    if search:
        where.append(m.Task.title.ilike(f"%{search}%"))
    if due_from:
        where.append(m.Task.due_date >= due_from)
    if due_to:
        where.append(m.Task.due_date <= due_to)
    total = db.scalar(select(func.count(m.Task.id)).where(*where))
    rows = list(db.scalars(select(m.Task).where(*where).order_by(m.Task.due_date.nulls_last(), m.Task.id).limit(max(1, min(limit, 1000))).offset(max(offset, 0))))
    return {"items": view(db, rows, user.today), "total": total}


@router.get("/tasks/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    task = db.get(m.Task, task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    return view(db, [task], user.today)[0]


class TaskIn(BaseModel):
    project_id: int
    title: str = Field(min_length=2, max_length=200)
    description: str = ""
    parent_id: int | None = None
    meeting_id: int | None = None
    assignee_id: int | None = None
    status: str = "To Do"
    priority: str = "Medium"
    start_date: date | None = None
    due_date: date | None = None
    estimated_hours: float | None = Field(None, ge=0)
    recurrence: str = "None"
    blocker: str = ""
    link: str = ""
    depends_on: list[int] = []


def check(db: Session, user: CurrentUser, project_id: int, task: m.Task | None = None, fields: set[str] | None = None) -> m.Project:
    project = db.get(m.Project, project_id)
    if project is None:
        raise HTTPException(422, "The selected project does not exist in this workspace.")
    if project.status == "Archived":
        raise HTTPException(409, "Restore this project before changing its tasks.")
    if user.can("tasks.write") and user.can_edit_department(project.department_id):
        return project
    own = task is not None and user.employee_id is not None and task.assignee_id == user.employee_id
    if own and user.can("tasks.own") or own and user.can("tasks.write"):
        if fields and not fields <= OWN_FIELDS:
            raise HTTPException(403, "You can update the status, blocker and link of your own tasks.")
        return project
    raise HTTPException(403, "You can only change tasks in your own department or tasks assigned to you.")


def validate(values: dict) -> None:
    for name, column in (("status", m.Task.status), ("priority", m.Task.priority), ("recurrence", m.Task.recurrence)):
        if values.get(name) not in column.info["options"]:
            raise HTTPException(422, f"{name.capitalize()}: '{values.get(name)}' is not a valid choice.")
    if values.get("start_date") and values.get("due_date") and values["due_date"] < values["start_date"]:
        raise HTTPException(422, "Due date: must not be before the start date.")
    if values["status"] == "Blocked" and not values.get("blocker", "").strip():
        raise HTTPException(422, "Describe what is blocking this task.")
    if values.get("link") and not values["link"].startswith(("https://", "http://")):
        raise HTTPException(422, "Link: enter a full web address starting with https://")
    if values["recurrence"] != "None" and not values.get("due_date"):
        raise HTTPException(422, "A recurring task needs a due date.")


def set_dependencies(db: Session, task: m.Task, ids: list[int]) -> None:
    edges = [(a, b) for a, b in db.execute(select(m.TaskDependency.task_id, m.TaskDependency.depends_on_id)) if a != task.id]
    for other in dict.fromkeys(ids):
        target = db.get(m.Task, other)
        if target is None:
            raise HTTPException(422, "A selected dependency does not exist.")
        if other == task.id or find_cycle(edges, (task.id, other)):
            raise HTTPException(422, f"Circular dependency: '{target.title}' already depends on this task.")
        edges.append((task.id, other))
    for row in db.scalars(select(m.TaskDependency).where(m.TaskDependency.task_id == task.id)):
        db.delete(row)
    db.flush()
    db.add_all(m.TaskDependency(task_id=task.id, depends_on_id=i) for i in dict.fromkeys(ids))


def check_parent(db: Session, task_id: int | None, parent_id: int | None, project_id: int) -> None:
    if parent_id is None:
        return
    parent = db.get(m.Task, parent_id)
    if parent is None or parent.project_id != project_id or parent.id == task_id:
        raise HTTPException(422, "The parent task must be another task in the same project.")
    if parent.parent_id is not None:
        raise HTTPException(422, "Subtasks can only be one level deep.")
    if task_id and db.scalar(select(func.count(m.Task.id)).where(m.Task.parent_id == task_id)):
        raise HTTPException(422, "A task with subtasks cannot become a subtask.")


@router.post("/tasks", status_code=201)
def create_task(body: TaskIn, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    project = check(db, user, body.project_id)
    values = body.model_dump(exclude={"depends_on"})
    validate(values)
    check_parent(db, None, body.parent_id, body.project_id)
    task = m.Task(**values, completed_date=user.today if body.status == "Done" else None)
    db.add(task)
    rec.flush(db)
    set_dependencies(db, task, body.depends_on)
    project.last_update = user.today
    audit(db, user, "created", "tasks", task.id, f"Added task: {task.title}", project_id=project.id)
    rec.commit(db)
    return view(db, [task], user.today)[0]


def add_months(d: date, n: int) -> date:
    y, mo = divmod(d.year * 12 + d.month - 1 + n, 12)
    for day in range(d.day, 27, -1):
        try:
            return date(y, mo + 1, day)
        except ValueError:
            continue
    return date(y, mo + 1, min(d.day, 28))


NEXT = {"Weekly": lambda d: d + timedelta(weeks=1), "Monthly": lambda d: add_months(d, 1), "Quarterly": lambda d: add_months(d, 3), "Annually": lambda d: add_months(d, 12)}


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, data: dict = Body(), db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    task = db.get(m.Task, task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    deps = data.pop("depends_on", None)
    data = {k: v for k, v in data.items() if k in TaskIn.model_fields}
    project = check(db, user, task.project_id, task, set(data) | ({"depends_on"} if deps is not None else set()))
    current = {k: getattr(task, k) for k in TaskIn.model_fields if k != "depends_on"}
    try:
        values = TaskIn(**(current | data)).model_dump(exclude={"depends_on"})
    except ValueError as exc:
        raise HTTPException(422, "Check the values entered: " + "; ".join(f"{e['loc'][0]}: {e['msg'].lower()}" for e in exc.errors())) from exc
    validate(values)
    if values["project_id"] != task.project_id:
        check(db, user, values["project_id"])
    check_parent(db, task.id, values["parent_id"], values["project_id"])
    if deps is not None:
        set_dependencies(db, task, deps)
    was_done = task.status == "Done"
    if values["status"] == "Done" and not was_done:
        open_deps = db.scalars(select(m.Task.title).join(m.TaskDependency, m.TaskDependency.depends_on_id == m.Task.id).where(m.TaskDependency.task_id == task.id, m.Task.status != "Done")).all()
        if open_deps:
            raise HTTPException(422, f"Finish '{open_deps[0]}' first. This task depends on it.")
        if db.scalar(select(func.count(m.Task.id)).where(m.Task.parent_id == task.id, m.Task.status != "Done")):
            raise HTTPException(422, "Finish the subtasks first.")
    changes = {k: [current[k], v] for k, v in values.items() if current[k] != v}
    for k, v in values.items():
        setattr(task, k, v)
    if values["status"] != "Blocked" and "status" in changes and "blocker" not in data:
        task.blocker = ""
    follow_up = None
    if values["status"] == "Done" and not was_done:
        task.completed_date = user.today
        if task.recurrence != "None" and task.due_date:
            due = NEXT[task.recurrence](task.due_date)
            shift = due - task.due_date
            follow_up = m.Task(project_id=task.project_id, title=task.title, description=task.description, assignee_id=task.assignee_id, priority=task.priority, status="To Do", recurrence=task.recurrence,
                               start_date=task.start_date + shift if task.start_date else None, due_date=due, estimated_hours=task.estimated_hours, link=task.link)
            db.add(follow_up)
    elif values["status"] != "Done":
        task.completed_date = None
    if changes or deps is not None:
        project.last_update = user.today
        text = f"Completed task: {task.title}" if "status" in changes and task.status == "Done" else f"Updated task: {task.title}"
        audit(db, user, "updated", "tasks", task.id, text, project_id=project.id, changes=changes)
    rec.commit(db)
    return view(db, [task], user.today)[0] | {"next_occurrence": follow_up.due_date.isoformat() if follow_up else None}


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    task = db.get(m.Task, task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    if not user.can("tasks.write"):
        raise HTTPException(403, "Your role cannot delete tasks.")
    check(db, user, task.project_id)
    audit(db, user, "deleted", "tasks", task.id, f"Deleted task: {task.title}", project_id=task.project_id)
    db.delete(task)
    rec.commit(db)


@router.get("/tasks/{task_id}/comments")
def comments(task_id: int, db: Session = Depends(get_db)):
    return clean([{"id": c.id, "author": c.author, "body": c.body, "date": c.posted_on} for c in db.scalars(select(m.TaskComment).where(m.TaskComment.task_id == task_id).order_by(m.TaskComment.id))])


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.post("/tasks/{task_id}/comments", status_code=201)
def comment(task_id: int, body: CommentIn, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    task = db.get(m.Task, task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    check(db, user, task.project_id, task, set())
    db.add(m.TaskComment(task_id=task_id, author=user.name, body=body.body.strip(), posted_on=user.today))
    db.get(m.Project, task.project_id).last_update = user.today
    rec.commit(db)
    return {"ok": True}


class TimeIn(BaseModel):
    task_id: int
    hours: float = Field(gt=0, le=24)
    entry_date: date | None = None
    note: str = ""


@router.post("/time", status_code=201)
def log_time(body: TimeIn, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    """Anyone linked to an employee record can log their own time on a task they are assigned to or may manage."""
    task = db.get(m.Task, body.task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    if user.employee_id is None:
        raise HTTPException(422, "Your account is not linked to an employee record, so it cannot log time.")
    check(db, user, task.project_id, task, set())
    day = body.entry_date or user.today
    if day > user.today:
        raise HTTPException(422, "Time cannot be recorded for a future date.")
    already = db.scalar(select(func.coalesce(func.sum(m.TimeEntry.hours), 0)).where(m.TimeEntry.employee_id == user.employee_id, m.TimeEntry.entry_date == day))
    if float(already) + body.hours > 24:
        raise HTTPException(422, f"That would make more than 24 hours on {day:%d %b}.")
    db.add(m.TimeEntry(employee_id=user.employee_id, project_id=task.project_id, task_id=task.id, entry_date=day, hours=body.hours, note=body.note))
    rec.commit(db)
    return {"ok": True}


@router.get("/my-workspace")
def my_workspace(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    if user.employee_id is None:
        return {"linked": False}
    me, today = user.employee_id, user.today
    mine = view(db, list(db.scalars(select(m.Task).where(m.Task.assignee_id == me, m.Task.status != "Done", m.Task.project_id.not_in(select(m.Project.id).where(m.Project.status.in_(CLOSED)))).order_by(m.Task.due_date.nulls_last()))), today)
    soon = (today + timedelta(days=14)).isoformat()
    now = today.isoformat()
    assigned = {a.project_id for a in pf.assignments if a.employee_id == me and a.end >= today} | {p.id for p in pf.projects if p.owner_id == me}
    projects = [{"id": p.id, "code": p.code, "name": p.name, "status": p.status, "progress": p.progress, "target_date": p.target, "owner": p.owner_id == me, "next_action": p.next_action} for p in pf.projects if p.id in assigned and p.status in ("Active", "Approved", "On Hold")]
    waiting_ids = select(m.TaskDependency.task_id).join(m.Task, m.Task.id == m.TaskDependency.depends_on_id).where(m.Task.assignee_id == me, m.Task.status != "Done")
    others = view(db, list(db.scalars(select(m.Task).where(m.Task.id.in_(waiting_ids), m.Task.status != "Done", m.Task.project_id.not_in(select(m.Project.id).where(m.Project.status.in_(CLOSED))), or_(m.Task.assignee_id != me, m.Task.assignee_id.is_(None))))), today)
    row = next((r for r in capacity.capacity_table(pf, pf.weeks(6)) if r["employee_id"] == me), None)
    recent = [{"id": a.id, "summary": a.summary, "user": a.user_name, "date": a.occurred_on, "project_id": a.project_id} for a in db.scalars(select(m.AuditLog).where(m.AuditLog.project_id.in_(assigned or {0})).order_by(m.AuditLog.occurred_on.desc(), m.AuditLog.id.desc()).limit(8))]
    admin_items = [{"id": a.id, "title": a.title, "due_date": a.due_date, "type": a.item_type} for a in db.scalars(select(m.AdminItem).where(m.AdminItem.owner_id == me, m.AdminItem.status != "Done").order_by(m.AdminItem.due_date).limit(8))]
    return clean({
        "linked": True, "today": [t for t in mine if t["due_date"] == now or (t["status"] == "In Progress" and not t["overdue"] and (t["due_date"] or "9") <= soon[:10])][:8],
        "overdue": [t for t in mine if t["overdue"]], "upcoming": [t for t in mine if t["due_date"] and now < t["due_date"] <= soon], "waiting_on_others": [t for t in mine if t["waiting"]], "others_waiting_on_me": others,
        "follow_ups": [t for t in mine if t["meeting_id"]], "projects": projects, "workload": row["weeks"] if row else [], "recent": recent, "admin_items": admin_items, "open_tasks": len(mine),
    })
