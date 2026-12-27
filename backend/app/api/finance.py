from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import finance, forecasting
from ..analytics.portfolio import Portfolio, safe_div
from ..core.security import CurrentUser, get_db, require_finance
from ..core.util import clean
from .context import Filters, get_filters, get_portfolio

router = APIRouter(prefix="/finance", tags=["finance"])
IN_PORTFOLIO = ("Active", "Approved", "On Hold", "Completed")


def month_range(end: date, count: int) -> list[date]:
    base = end.year * 12 + end.month - 1
    return [date((base - i) // 12, (base - i) % 12 + 1, 1) for i in range(count - 1, -1, -1)]


def monthly_spend(db: Session, ids: list[int]) -> dict[date, float]:
    if not ids:
        return {}
    return {d: float(a) for d, a in db.execute(text("SELECT month_start, sum(amount) FROM analytics.v_monthly_expenditure WHERE project_id = ANY(:ids) GROUP BY 1"), {"ids": ids})}


@router.get("")
def financial_overview(db: Session = Depends(get_db), user: CurrentUser = Depends(require_finance), pf: Portfolio = Depends(get_portfolio), f: Filters = Depends(get_filters)):
    projects = [p for p in f.projects(pf) if p.finance_visible and p.status in ((f.status,) if f.status else IN_PORTFOLIO)]
    current = [p for p in projects if p.status != "Completed"] if not f.status else projects
    ids = [p.id for p in projects]
    spend = monthly_spend(db, ids)
    end = min(f.date_to, pf.today)
    months = month_range(end, 24)
    # The current month is incomplete, so it never enters the burn rate or the forecast.
    closed = [x for x in month_range(end, 25) if (x + timedelta(days=32)).replace(day=1) <= end + timedelta(days=1)]
    started = min(spend, default=None)
    history = [spend.get(x, 0.0) for x in closed if started and x >= started]
    forecast = forecasting.forecast_series(history, 3)
    if forecast["available"]:
        nxt = closed[-1]
        for point in forecast["points"]:
            nxt = (nxt + timedelta(days=32)).replace(day=1)
            point["month"] = nxt
    burn = safe_div(sum(history[-3:]), min(len(history), 3))
    period = {"from": f.date_from, "to": f.date_to, "spent": 0.0}
    if ids:
        period["spent"] = float(db.scalar(select(func.coalesce(func.sum(m.Expense.amount), 0)).where(m.Expense.project_id.in_(ids), m.Expense.status == "Actual", m.Expense.expense_date.between(f.date_from, f.date_to))))
    totals = finance.rollup(current)
    departments = []
    for dept_id, name in sorted({(p.department_id, p.department) for p in current}, key=lambda d: d[1]):
        departments.append({"department_id": dept_id, "department": name, **finance.rollup([p for p in current if p.department_id == dept_id])})
    categories = [{"category": c, "amount": float(a)} for c, a in db.execute(select(m.Expense.category, func.sum(m.Expense.amount)).where(m.Expense.project_id.in_(ids or [0]), m.Expense.status == "Actual", m.Expense.expense_date.between(f.date_from, f.date_to)).group_by(m.Expense.category).order_by(func.sum(m.Expense.amount).desc()))]
    funding = []
    used = dict(db.execute(select(m.Expense.funding_source_id, func.sum(m.Expense.amount)).where(m.Expense.status == "Actual").group_by(m.Expense.funding_source_id)).all())
    allocated = dict(db.execute(select(m.Budget.funding_source_id, func.sum(m.Budget.amount)).join(m.Project, m.Project.id == m.Budget.project_id).where(m.Project.status != "Cancelled").group_by(m.Budget.funding_source_id)).all())
    if user.finance_scope == "all":
        for s in db.scalars(select(m.FundingSource).order_by(m.FundingSource.total_amount.desc())):
            a = float(allocated.get(s.id) or 0)
            funding.append({"id": s.id, "name": s.name, "type": s.source_type, "total": s.total_amount, "allocated": a, "spent": float(used.get(s.id) or 0), "unallocated": s.total_amount - a, "end_date": s.end_date})
    rows = [{"project_id": p.id, "code": p.code, "name": p.name, "department": p.department, "status": p.status, "progress": p.progress, **finance.project_measures(p)} for p in projects]
    rows.sort(key=lambda r: -(r["forecast_overrun"] or 0))
    return clean({
        "totals": totals, "waterfall": finance.waterfall(totals), "departments": departments, "monthly": [{"month": x, "amount": spend.get(x, 0.0), "partial": x not in closed} for x in months if started and x >= started], "forecast": forecast,
        "burn_rate": burn, "months_of_runway": safe_div(totals["remaining_budget"], burn), "categories": categories, "funding": funding, "projects": rows, "period": period, "scope": user.finance_scope,
    })


@router.get("/cost-effectiveness")
def cost_effectiveness(db: Session = Depends(get_db), _user: CurrentUser = Depends(require_finance), pf: Portfolio = Depends(get_portfolio)):
    """Cost per participant and per outcome. No money value is placed on social results."""
    out = []
    cost = {p.id: p for p in pf.projects if p.finance_visible}
    for r in db.execute(text("SELECT * FROM analytics.v_program_outcomes ORDER BY start_date")).mappings():
        p = cost.get(r["project_id"])
        if p is None:
            continue
        out.append({"project_id": p.id, "name": f"{r['name']}, {r['cohort']}", "unit": "participant", "count": r["enrolled"], "cost": p.actual_cost, "cost_per_unit": safe_div(p.actual_cost, r["enrolled"]), "outcome_unit": "completed participant",
                    "outcomes": r["completed"], "cost_per_outcome": safe_div(p.actual_cost, r["completed"]), "note": "In progress" if p.status == "Active" else ""})
    for pid, people in db.execute(select(m.CommunityEvent.project_id, func.sum(m.CommunityEvent.beneficiaries)).where(m.CommunityEvent.project_id.is_not(None), m.CommunityEvent.status == "Held").group_by(m.CommunityEvent.project_id)):
        p = cost.get(pid)
        if p:
            out.append({"project_id": pid, "name": p.name, "unit": "person reached at events", "count": people, "cost": p.actual_cost, "cost_per_unit": safe_div(p.actual_cost, people), "outcome_unit": None, "outcomes": None, "cost_per_outcome": None, "note": "Event attendance is not unique people."})
    return clean(out)
