from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, finance, forecasting, insights
from ..analytics.portfolio import Portfolio, ProjectFacts
from ..core.security import CurrentUser, current_user, get_db, require
from ..core.util import clean
from ..services import records as rec
from ..services.audit import audit
from .context import get_portfolio

router = APIRouter(prefix="/projects", tags=["projects"])

# Allowed moves. A proposal must be evaluated before it can be approved or started.
TRANSITIONS = {
    "Proposed": ["Under Evaluation", "Cancelled"], "Under Evaluation": ["Approved", "Proposed", "Cancelled"], "Approved": ["Active", "On Hold", "Cancelled"],
    "Active": ["On Hold", "Completed", "Cancelled"], "On Hold": ["Active", "Cancelled"], "Completed": ["Active"], "Cancelled": ["Proposed"], "Archived": [],
}


def summary(p: ProjectFacts, pf: Portfolio) -> dict:
    money = finance.project_measures(p) if p.finance_visible else {}
    return clean({
        "id": p.id, "code": p.code, "name": p.name, "department_id": p.department_id, "department": p.department, "status": p.status, "owner_id": p.owner_id, "owner": p.owner,
        "objective_id": p.objective_id, "objective": p.objective, "start_date": p.start, "target_date": p.target, "completed_date": p.completed, "last_update": p.last_update, "next_action": p.next_action,
        "progress": p.progress, "planned_progress": p.planned_progress(pf.today), "health": insights.health(p, pf.today, pf.settings), "flags": insights.project_flags(p, pf.today, pf.settings),
        "score": p.score, "recommendation": p.recommendation, "override": p.override, "estimated_hours": p.estimated_hours, "actual_hours": p.actual_hours, "tasks": p.tasks, "tasks_done": p.tasks_done,
        "tasks_overdue": p.tasks_overdue, "milestones": p.milestones, "blockers": p.blockers, "mandatory": p.mandatory, "finance_visible": p.finance_visible,
        "approved_budget": money.get("approved_budget"), "actual_cost": money.get("actual_cost"), "budget_utilization": money.get("budget_utilization"), "requested_budget": money.get("requested_budget"),
        "estimate_at_completion": money.get("estimate_at_completion"),
    })


@router.get("")
def list_projects(pf: Portfolio = Depends(get_portfolio)):
    waiting = {a.id for a, _ in insights.open_dependencies(pf)}
    out = []
    for p in pf.projects:
        row = summary(p, pf)
        if p.id in waiting:
            row["flags"].append({"key": "dependency", "severity": "warning", "text": "Waiting on another project"})
        out.append(row)
    return out


class Intake(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    department_id: int
    description: str = ""
    business_objective: str = Field(min_length=5)
    objective_id: int | None = None
    owner_id: int | None = None
    sponsor_id: int | None = None
    start_date: date | None = None
    target_date: date | None = None
    estimated_hours: float | None = Field(None, ge=0)
    requested_budget: float | None = Field(None, ge=0)
    revenue_expected: bool = False
    expected_impact: str = ""
    success_metrics: str = ""
    skills: dict[int, float] = {}


def next_code(db: Session) -> str:
    codes = db.scalars(select(m.Project.code)).all()
    numbers = [int(c.split("-")[-1]) for c in codes if c.split("-")[-1].isdigit()]
    return f"PRJ-{max(numbers, default=0) + 1:03d}"


@router.post("", status_code=201)
def create_project(body: Intake, db: Session = Depends(get_db), user: CurrentUser = Depends(require("projects.write"))):
    """New work always enters as Proposed."""
    if not user.can_edit_department(body.department_id):
        raise HTTPException(403, "You can only propose projects for your own department.")
    if body.start_date and body.target_date and body.target_date < body.start_date:
        raise HTTPException(422, "Target date: must not be before the start date.")
    values = body.model_dump(exclude={"requested_budget", "revenue_expected", "skills"})
    p = m.Project(code=next_code(db), status="Proposed", last_update=user.today, **values)
    db.add(p)
    rec.flush(db)
    # A requested amount is part of the proposal, so anyone who may propose may state it. Row policy still limits who sees it.
    if user.sees_finance(body.department_id):
        db.add(m.ProjectFinancial(project_id=p.id, requested_budget=body.requested_budget, remaining_cost=body.requested_budget, revenue_expected=body.revenue_expected))
    for skill, share in body.skills.items():
        if share > 0:
            db.add(m.ProjectSkillNeed(project_id=p.id, skill_id=skill, effort_share=min(share, 1)))
    audit(db, user, "created", "projects", p.id, f"Proposed {p.name}", project_id=p.id)
    rec.commit(db)
    return {"id": p.id, "code": p.code}


EDITABLE = {"name", "description", "business_objective", "department_id", "owner_id", "sponsor_id", "objective_id", "start_date", "target_date", "estimated_hours", "expected_impact",
            "success_metrics", "blockers", "next_action", "next_action_date", "progress_method", "is_mandatory"}


def writable(db: Session, user: CurrentUser, project_id: int) -> m.Project:
    p = db.get(m.Project, project_id)
    if p is None:
        raise HTTPException(404, "Project not found.")
    if not user.can_edit_department(p.department_id):
        raise HTTPException(403, "You can only change projects in your own department.")
    return p


@router.get("/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    facts, p = pf.project(project_id), db.get(m.Project, project_id)
    if facts is None or p is None:
        raise HTTPException(404, "Project not found.")
    by_id = {x.id: x for x in pf.projects}
    names = lambda ids: [{"id": i, "code": by_id[i].code, "name": by_id[i].name, "status": by_id[i].status, "progress": by_id[i].progress, "overdue": by_id[i].is_overdue(pf.today)} for i in ids if i in by_id]  # noqa: E731
    sponsor = db.get(m.Employee, p.sponsor_id) if p.sponsor_id else None
    raw = {c: getattr(p, c) for c in EDITABLE}
    return clean(raw | summary(facts, pf) | {
        "sponsor": sponsor.name if sponsor else None, "finance": finance.project_measures(facts) if facts.finance_visible else None, "skills": facts.skills, "remaining_hours": facts.remaining_hours,
        "weekly_need": facts.weekly_need(pf.today), "depends_on": names(facts.depends_on), "required_by": names([x.id for x in pf.projects if project_id in x.depends_on]),
        "completion_estimate": forecasting.completion_estimate(facts, pf.today), "transitions": TRANSITIONS[p.status] if user.can("projects.write") else [],
        "can_edit": user.can("projects.write") and user.can_edit_department(p.department_id), "can_edit_tasks": user.can("tasks.write") and user.can_edit_department(p.department_id),
    })


@router.patch("/{project_id}")
def update_project(project_id: int, data: dict = Body(), db: Session = Depends(get_db), user: CurrentUser = Depends(require("projects.write"))):
    p = writable(db, user, project_id)
    if p.status == "Archived":
        raise HTTPException(409, "Restore this project before editing it.")
    current = rec.as_values(p)
    data = {k: v for k, v in data.items() if k in EDITABLE}
    values, errors = rec.validate(rec.RESOURCES["projects"], current | data)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    if not user.can_edit_department(values["department_id"]):
        raise HTTPException(403, "You can only assign projects to your own department.")
    changes = {}
    for k in data:
        if current[k] != values[k]:
            changes[k] = [current[k], values[k]]
            setattr(p, k, values[k])
    p.last_update = user.today
    audit(db, user, "updated", "projects", p.id, "Updated " + ", ".join(k.removesuffix("_id").replace("_", " ") for k in changes) if changes else "Confirmed no change", project_id=p.id, changes=changes)
    rec.commit(db)
    return {"ok": True}


class StatusChange(BaseModel):
    status: str
    reason: str = ""


@router.post("/{project_id}/status")
def change_status(project_id: int, body: StatusChange, db: Session = Depends(get_db), user: CurrentUser = Depends(require("projects.write")), pf: Portfolio = Depends(get_portfolio)):
    p, facts = writable(db, user, project_id), pf.project(project_id)
    old, new = p.status, body.status
    if new not in TRANSITIONS[old]:
        raise HTTPException(422, f"A project that is {old} cannot move to {new}.")
    if new == "Approved":
        if not user.can("decisions.approve"):
            raise HTTPException(403, "Only the Executive Director can approve a project.")
        if facts.score is None:
            raise HTTPException(422, "Complete the evaluation first. Every criterion needs a score.")
    if new in ("Cancelled", "On Hold") and len(body.reason.strip()) < 5:
        raise HTTPException(422, "Give a short reason so the decision is on record.")
    if new == "Completed":
        waiting = [x.name for x in pf.projects if x.id in facts.depends_on and x.status not in ("Completed", "Archived", "Cancelled")]
        if waiting:
            raise HTTPException(422, f"This project depends on {waiting[0]}, which is not complete.")
    p.status, p.completed_date, p.last_update = new, user.today if new == "Completed" else None, user.today
    audit(db, user, "status", "projects", p.id, f"Status changed from {old} to {new}" + (f": {body.reason.strip()}" if body.reason.strip() else ""), project_id=p.id, changes={"status": [old, new]})
    rec.commit(db)
    return {"status": p.status}


@router.post("/{project_id}/archive")
def archive(project_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("projects.write"))):
    p = writable(db, user, project_id)
    if p.status in ("Active", "Approved", "Archived"):
        raise HTTPException(422, "Complete, cancel or pause the project before archiving it." if p.status != "Archived" else "Already archived.")
    p.status_before_archive, p.status = p.status, "Archived"
    audit(db, user, "archived", "projects", p.id, f"Archived {p.name}", project_id=p.id)
    rec.commit(db)
    return {"status": p.status}


@router.post("/{project_id}/restore")
def restore(project_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("projects.write"))):
    p = writable(db, user, project_id)
    if p.status != "Archived":
        raise HTTPException(422, "This project is not archived.")
    p.status, p.status_before_archive = p.status_before_archive or "Proposed", None
    audit(db, user, "restored", "projects", p.id, f"Restored {p.name} to {p.status}", project_id=p.id)
    rec.commit(db)
    return {"status": p.status}


@router.get("/{project_id}/team")
def team(project_id: int, db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    facts = pf.project(project_id)
    if facts is None:
        raise HTTPException(404, "Project not found.")
    rows = {r["employee_id"]: r for r in capacity.capacity_table(pf, pf.weeks(6))}
    logged = dict(db.execute(select(m.TimeEntry.employee_id, func.sum(m.TimeEntry.hours)).where(m.TimeEntry.project_id == project_id).group_by(m.TimeEntry.employee_id)).all())
    members = []
    for a in db.scalars(select(m.ProjectAssignment).where(m.ProjectAssignment.project_id == project_id).order_by(m.ProjectAssignment.id)):
        person = rows.get(a.employee_id)
        members.append({"id": a.id, "employee_id": a.employee_id, "name": person["name"] if person else "Inactive person", "title": person["title"] if person else "", "role": a.role, "weekly_hours": a.weekly_hours,
                        "start_date": a.start_date, "end_date": a.end_date, "logged_hours": float(logged.get(a.employee_id) or 0), "utilization": person["utilization"] if person else None})
    assigned = {x["employee_id"] for x in members}
    suggestions = [s for s in capacity.suggest_people(pf, list(rows.values()), facts.skills, 8) if s["employee_id"] not in assigned][:5]
    return clean({"members": members, "suggestions": suggestions, "skills": facts.skills, "weekly_need": facts.weekly_need(pf.today), "assigned_hours": sum(x["weekly_hours"] for x in members if x["end_date"] >= pf.today)})


@router.get("/{project_id}/activity")
def activity(project_id: int, db: Session = Depends(get_db)):
    rows = db.scalars(select(m.AuditLog).where(or_(m.AuditLog.project_id == project_id)).order_by(m.AuditLog.occurred_on.desc(), m.AuditLog.id.desc()).limit(200))
    return clean([{"id": r.id, "user": r.user_name, "action": r.action, "summary": r.summary, "date": r.occurred_on} for r in rows])


@router.get("/{project_id}/money")
def money(project_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    facts = pf.project(project_id)
    if facts is None:
        raise HTTPException(404, "Project not found.")
    if not facts.finance_visible:
        raise HTTPException(403, "Financial information is restricted for your role.")
    lines: dict[str, dict] = defaultdict(lambda: {"budget": 0.0, "actual": 0.0, "committed": 0.0})
    for cat, amount in db.execute(select(m.Budget.category, func.sum(m.Budget.amount)).where(m.Budget.project_id == project_id).group_by(m.Budget.category)):
        lines[cat]["budget"] = float(amount)
    for cat, status, amount in db.execute(select(m.Expense.category, m.Expense.status, func.sum(m.Expense.amount)).where(m.Expense.project_id == project_id).group_by(m.Expense.category, m.Expense.status)):
        lines[cat][status.lower()] = float(amount)
    month = func.date_trunc("month", m.Expense.expense_date)
    monthly = [{"month": d.date(), "amount": float(a)} for d, a in db.execute(select(month, func.sum(m.Expense.amount)).where(m.Expense.project_id == project_id, m.Expense.status == "Actual").group_by(month).order_by(month))]
    labor = None
    if user.finance_scope == "all":
        labor = db.scalar(select(func.sum(m.TimeEntry.hours * m.EmployeeRate.hourly_cost)).join(m.EmployeeRate, m.EmployeeRate.employee_id == m.TimeEntry.employee_id).where(m.TimeEntry.project_id == project_id))
    record = db.scalar(select(m.ProjectFinancial).where(m.ProjectFinancial.project_id == project_id))
    return clean({"measures": finance.project_measures(facts, float(labor) if labor else None), "categories": [{"category": k, **v} for k, v in sorted(lines.items())], "monthly": monthly, "financial_id": record.id if record else None,
                  "can_edit": user.can("finance.write") and user.can_edit_department(facts.department_id)})


@router.get("/{project_id}/evaluations")
def evaluations(project_id: int, db: Session = Depends(get_db)):
    rows = list(db.scalars(select(m.ProjectEvaluation).where(m.ProjectEvaluation.project_id == project_id).order_by(m.ProjectEvaluation.evaluated_on, m.ProjectEvaluation.id)))
    scores = defaultdict(list)
    if rows:
        for s in db.scalars(select(m.EvaluationScore).where(m.EvaluationScore.evaluation_id.in_([r.id for r in rows]))):
            scores[s.evaluation_id].append({"key": s.criterion_key, "score": s.score, "evidence": s.evidence})
    overrides = db.scalars(select(m.ScoreOverride).where(m.ScoreOverride.project_id == project_id).order_by(m.ScoreOverride.id.desc()))
    return clean({
        "history": [{"id": r.id, "date": r.evaluated_on, "evaluator": r.evaluator, "note": r.note, "score": r.priority_score, "is_current": r.is_current, "scores": scores[r.id]} for r in rows],
        "overrides": [{"id": o.id, "recommendation": o.recommendation, "justification": o.justification, "by": o.decided_by, "date": o.decided_on, "is_active": o.is_active} for o in overrides],
    })
