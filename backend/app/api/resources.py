from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, current_user, get_db
from ..core.util import clean
from .context import get_portfolio

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("/capacity")
def get_capacity(weeks: int = 8, start: date | None = None, department_id: int | None = None, pf: Portfolio = Depends(get_portfolio)):
    span = pf.weeks(max(1, min(weeks, 26)), start)
    rows = capacity.capacity_table(pf, span, department_id)
    limits = pf.settings
    return clean({
        "weeks": span, "people": rows, "summary": capacity.summarize(rows), "departments": capacity.department_load(rows), "forecast": capacity.weekly_totals(rows, span), "conflicts": capacity.conflicts(rows, limits["overallocation_percent"]),
        "under": [{"employee_id": r["employee_id"], "name": r["name"], "department": r["department"], "utilization": r["utilization"], "free_per_week": r["remaining"] / len(span), "skills": r["skills"]} for r in sorted(rows, key=lambda r: r["utilization"] or 0) if r["utilization"] is not None and r["utilization"] < limits["underutilization_percent"]],
        "limits": {"over": limits["overallocation_percent"], "under": limits["underutilization_percent"]},
    })


@router.get("/people")
def people(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    leave = {}
    for v in db.scalars(select(m.ResourceAvailability).where(m.ResourceAvailability.end_date >= pf.today).order_by(m.ResourceAvailability.start_date)):
        leave.setdefault(v.employee_id, []).append({"id": v.id, "start": v.start_date, "end": v.end_date, "reason": v.reason})
    return clean([{"id": p.id, "name": p.name, "title": p.title, "department": p.department, "department_id": p.department_id, "employment_type": p.employment_type, "weekly_hours": p.weekly_hours, "skills": p.skills,
                   "hourly_cost": p.hourly_cost if user.finance_scope == "all" else None, "leave": leave.get(p.id, [])} for p in pf.people])


@router.get("/suggestions")
def suggestions(skill: str, pf: Portfolio = Depends(get_portfolio)):
    return clean(capacity.suggest_people(pf, capacity.capacity_table(pf, pf.weeks(6)), {skill: 1.0}, 8))
