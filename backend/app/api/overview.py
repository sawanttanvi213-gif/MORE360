from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, finance, insights
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, current_user, get_db, require
from ..core.util import clean
from ..services import decision_support as ds
from ..services import records as rec
from ..services.audit import audit
from .context import Filters, get_filters, get_portfolio

router = APIRouter(tags=["overview"])


@router.get("/overview")
def overview(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio), f: Filters = Depends(get_filters)):
    projects = f.projects(pf)
    ids = {p.id for p in projects}
    health = Counter(insights.health(p, pf.today, pf.settings) for p in projects if p.status in ("Active", "On Hold", "Approved"))
    spend: dict = {}
    if user.finance_scope != "none" and ids:
        for month, amount in db.execute(text("SELECT month_start, sum(amount) FROM analytics.v_monthly_expenditure WHERE project_id = ANY(:ids) GROUP BY 1"), {"ids": list(ids)}):
            spend[month] = float(amount)
    departments = []
    for d in db.scalars(select(m.Department).order_by(m.Department.name)):
        if not user.sees_finance(d.id) or (f.department_id and d.id != f.department_id):
            continue
        roll = finance.rollup([p for p in projects if p.department_id == d.id and p.status in ("Active", "Approved", "On Hold")])
        if roll["approved_budget"]:
            departments.append({"department_id": d.id, "department": d.name, "budget": roll["approved_budget"], "spent": roll["actual_cost"], "committed": roll["committed_cost"], "forecast": roll["estimate_at_completion"], "utilization": roll["budget_utilization"]})
    rows = capacity.capacity_table(pf, pf.weeks(6), f.department_id)
    items = ds.current_insights(db, user, pf, f.department_id)
    if f.project_id or f.owner_id or f.status:
        items = [i for i in items if set(i["project_ids"]) & ids]
    names = {p.id: p for p in pf.projects}
    milestones = [{"id": x.id, "name": x.name, "due_date": x.due_date, "project_id": x.project_id, "project": names[x.project_id].name, "days": (x.due_date - pf.today).days, "is_critical": x.is_critical}
                  for x in db.scalars(select(m.Milestone).where(m.Milestone.completed_date.is_(None), m.Milestone.project_id.in_(ids or {0})).order_by(m.Milestone.due_date)) if names[x.project_id].status in ("Active", "Approved")]
    horizon = pf.settings["milestone_window_days"]
    idle = [{"project_id": p.id, "name": p.name, "owner": p.owner, "days": p.days_since_update(pf.today), "last_update": p.last_update} for p in projects if p.status == "Active" and (p.days_since_update(pf.today) or 0) >= pf.settings["inactive_days"]]
    top = sorted((p for p in projects if p.score is not None and p.status in ("Active", "Approved", "Under Evaluation")), key=lambda p: -p.score)[:6]
    return clean({
        "period": {"from": f.date_from, "to": f.date_to}, "kpis": ds.headline(db, pf, projects, f.date_from, f.date_to, f.department_id),
        "health": [{"health": h, "count": health.get(h, 0)} for h in ("On track", "Needs attention", "At risk", "On Hold")], "departments": sorted(departments, key=lambda d: -d["budget"]),
        "trend": ds.performance_trend(pf, projects, spend, min(f.date_to, pf.today)), "insights": items, "milestones": [x for x in milestones if x["days"] <= horizon][:8], "capacity": capacity.department_load(rows),
        "inactive": sorted(idle, key=lambda i: -i["days"]), "priorities": [{"project_id": p.id, "name": p.name, "score": p.score, "recommendation": p.recommendation, "status": p.status, "health": insights.health(p, pf.today, pf.settings)} for p in top],
        "decisions": [d for d in ds.pending_decisions(db) if d["project_id"] is None or d["project_id"] in ids], "finance_visible": user.finance_scope != "none", "has_data": bool(pf.projects),
    })


class DecisionIn(BaseModel):
    status: str
    outcome: str = Field(min_length=5)


@router.post("/decisions/{decision_id}")
def decide(decision_id: int, body: DecisionIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("decisions.approve"))):
    d = db.get(m.Decision, decision_id)
    if d is None:
        raise HTTPException(404, "Decision not found.")
    if d.status not in ("Pending", "Deferred"):
        raise HTTPException(409, "This decision has already been made.")
    if body.status not in ("Approved", "Rejected", "Deferred"):
        raise HTTPException(422, "Choose Approved, Rejected or Deferred.")
    d.status, d.outcome, d.decided_by, d.decided_on = body.status, body.outcome, user.name, user.today
    audit(db, user, "decided", "decisions", d.id, f"{body.status}: {d.title}", project_id=d.project_id)
    rec.commit(db)
    return {"ok": True}
