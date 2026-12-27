"""Shared by the overview, assistant, reports and scenario pages, so they always give the same answer."""
from datetime import date, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, insights, optimizer, scenarios
from ..analytics.portfolio import COMMITTED, Portfolio, ProjectFacts, safe_div
from ..core.security import CurrentUser
from ..core.util import clean


def default_rules(pf: Portfolio, **changes) -> optimizer.Rules:
    budget = pf.settings.get("forward_budget")
    values = {"budget": float(budget) if budget is not None else None, "min_score": float(pf.settings["threshold_reassess"]), "capacity_percent": float(pf.settings["planning_percent"])} | changes
    return optimizer.Rules(**values)


def full_view(user: CurrentUser) -> bool:
    return user.finance_scope == "all"


def position(pf: Portfolio) -> dict:
    return optimizer.current_position(pf, default_rules(pf), pf.weeks())


def blocked_proposals(pf: Portfolio) -> list[dict]:
    """Evaluated proposals that cannot be staffed and funded on top of current commitments."""
    out = []
    rules = default_rules(pf)
    pool = [p for p in pf.projects if p.status == "Under Evaluation" and p.score is not None]
    if not pf.people:
        return out
    for p in sorted(pool, key=lambda p: -p.score):
        model = optimizer.PortfolioModel(pf, pf.weeks(), rules, candidates=[*pf.committed, p])
        if p.id not in model.index:
            continue
        trial = model.solve({d.project.id: 1 for d in model.demands}, elastic=True)
        lines = optimizer.describe_shortage(model, trial)
        if lines:
            out.append({"project_id": p.id, "name": p.name, "department_id": p.department_id, "score": p.score, "reason": lines[0]})
    return out


def pending_decisions(db: Session) -> list[dict]:
    names = dict(db.execute(select(m.Project.id, m.Project.name)).all())
    return [{"id": d.id, "title": d.title, "context": d.context, "recommendation": d.recommendation, "project_id": d.project_id, "project": names.get(d.project_id), "scenario_id": d.scenario_id, "raised_on": d.raised_on, "due_date": d.due_date}
            for d in db.scalars(select(m.Decision).where(m.Decision.status == "Pending").order_by(m.Decision.due_date.nulls_last()))]


def current_insights(db: Session, user: CurrentUser, pf: Portfolio, department_id: int | None = None) -> list[dict]:
    leadership = full_view(user)
    where = position(pf) if leadership and department_id is None and pf.committed else None
    fit = where is not None and where["feasible"]
    return insights.build_insights(pf, decisions=pending_decisions(db), position=where, proposals_blocked=blocked_proposals(pf) if fit else None, department_id=department_id)


# ---------------------------------------------------------------- headline numbers for a period
def was_active(p: ProjectFacts, day: date) -> bool:
    """Whether the project was under way on `day`, judged from its dates."""
    if p.start is None or p.start > day or p.status in ("Proposed", "Under Evaluation"):
        return False
    if p.completed:
        return p.completed > day
    if p.status in ("Cancelled", "Archived", "Completed"):
        return p.target is not None and p.target > day and p.status != "Cancelled"
    return p.status == "Active"


def headline(db: Session, pf: Portfolio, projects: list[ProjectFacts], start: date, end: date, department_id: int | None = None) -> dict:
    current = end >= pf.today
    active = [p for p in projects if (p.status == "Active" if current else was_active(p, end))]
    finished = [p for p in projects if p.completed and start <= p.completed <= end and p.target]
    on_time = [p for p in finished if p.completed <= p.target]
    funded = [p for p in active if p.finance_visible and p.approved_budget is not None]
    ids = [p.id for p in funded]
    spent = 0.0
    if ids:
        spent = float(db.execute(text("SELECT coalesce(sum(amount), 0) FROM analytics.fact_expense WHERE status = 'Actual' AND project_key = ANY(:ids) AND date_key <= :end"), {"ids": ids, "end": end}).scalar_one())
    budget = sum(p.approved_budget for p in funded)
    # Current view looks at the next six weeks, a past period looks at the weeks inside it.
    if current:
        weeks, basis = pf.weeks(6), "next 6 weeks"
    else:
        count = max((end - start).days // 7, 1)
        weeks, basis = pf.weeks(min(count, 26), end - timedelta(weeks=min(count, 26) - 1)), "selected period"
    scope = {p.id for p in projects}
    rows = capacity.capacity_table(pf, weeks, department_id)
    load = capacity.summarize(rows)
    attention = [p for p in projects if p.status in ("Active", "On Hold", "Approved") and insights.health(p, pf.today, pf.settings) in ("At risk", "Needs attention")]
    ratio = safe_div(len(on_time), len(finished))
    used = safe_div(spent, budget)
    return {
        "active_projects": len(active), "active_ids": [p.id for p in active], "completed": len(finished), "completed_on_time": len(on_time), "on_time_rate": None if ratio is None else ratio * 100,
        "budget_utilization": None if used is None else used * 100, "budget": budget if funded else None, "spent": spent if funded else None, "resource_utilization": load["utilization"], "resource_basis": basis,
        "overallocated_hours": load["overallocated"], "attention": len(attention), "at_risk": sum(1 for p in attention if insights.health(p, pf.today, pf.settings) == "At risk"), "is_current": current, "scope": len(scope),
    }


def performance_trend(pf: Portfolio, projects: list[ProjectFacts], monthly_spend: dict[date, float], end: date, months: int = 12) -> list[dict]:
    out = []
    first = end.replace(day=1)
    for i in range(months - 1, -1, -1):
        y, mo = divmod(first.year * 12 + first.month - 1 - i, 12)
        a = date(y, mo + 1, 1)
        b = (a + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        upto = min(b, end)
        window = [p for p in projects if p.completed and p.target and upto - timedelta(days=182) < p.completed <= upto]
        rate = safe_div(sum(p.completed <= p.target for p in window), len(window))
        out.append({"month": a, "active": sum(1 for p in projects if (p.status == "Active" if upto >= pf.today else was_active(p, upto))), "completed": sum(1 for p in projects if p.completed and a <= p.completed <= upto),
                    "on_time_rate": None if rate is None else rate * 100, "spend": monthly_spend.get(a, 0.0)})
    return out


# ---------------------------------------------------------------- scenarios
def run_scenario(pf: Portfolio, assumptions: list[dict], weights: dict[str, float], settings: dict | None = None) -> dict:
    rules = default_rules(pf, **{k: v for k, v in (settings or {}).items() if k in ("budget", "capacity_percent") and v is not None})
    copy, changed, hire = scenarios.apply(pf, rules, assumptions, weights)
    return clean(scenarios.evaluate(copy, changed, hire))


__all__ = ["COMMITTED", "current_insights", "headline", "run_scenario"]
