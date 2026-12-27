from collections import defaultdict

import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import forecasting, insights
from ..analytics.portfolio import Portfolio, safe_div
from ..core.security import CurrentUser, current_user, get_db
from ..core.util import clean
from ..services.kpis import load_kpis
from .context import Filters, get_filters, get_portfolio

router = APIRouter(prefix="/performance", tags=["performance"])
LEVELS = ["Input", "Activity", "Output", "Outcome", "Long-term impact"]


@router.get("/kpis")
def kpis(db: Session = Depends(get_db), f: Filters = Depends(get_filters), pf: Portfolio = Depends(get_portfolio)):
    items = load_kpis(db, f.department_id, f.date_to)
    objectives = []
    for o in db.scalars(select(m.StrategicObjective).order_by(m.StrategicObjective.code)):
        linked = [k for k in items if k["objective_id"] == o.id]
        measured = [k for k in linked if k["target_met"] is not None]
        projects = [p for p in pf.projects if p.objective_id == o.id]
        objectives.append({"id": o.id, "code": o.code, "name": o.name, "priority": o.priority, "kpis": len(linked), "met": sum(1 for k in measured if k["target_met"]), "measured": len(measured), "active_projects": sum(1 for p in projects if p.status == "Active"),
                           "at_risk": sum(1 for p in projects if p.status == "Active" and insights.health(p, pf.today, pf.settings) == "At risk")})
    return clean({"kpis": items, "objectives": objectives})


@router.get("/departments")
def departments(pf: Portfolio = Depends(get_portfolio), f: Filters = Depends(get_filters)):
    """Delivery results side by side."""
    groups = defaultdict(list)
    for p in pf.projects:
        groups[(p.department_id, p.department)].append(p)
    out = []
    for (dept_id, name), ps in sorted(groups.items(), key=lambda g: g[0][1]):
        done = [p for p in ps if p.completed and p.target and p.completed <= f.date_to]
        late = [(p.completed - p.target).days for p in done if p.completed > p.target]
        live = [p for p in ps if p.status == "Active"]
        tracked = [p.progress for p in live if p.progress is not None]
        on_time = safe_div(len(done) - len(late), len(done))
        est = [p for p in done if p.estimated_hours and p.actual_hours]
        out.append({"department_id": dept_id, "department": name, "completed": len(done), "on_time_rate": None if on_time is None else on_time * 100, "average_delay_days": safe_div(sum(late), len(late)), "active": len(live), "average_progress": safe_div(sum(tracked), len(tracked)),
                    "at_risk": sum(1 for p in live if insights.health(p, pf.today, pf.settings) == "At risk"), "effort_accuracy": safe_div(sum(p.actual_hours for p in est), sum(p.estimated_hours for p in est))})
    return clean(out)


@router.get("/impact")
def impact(db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    chains: dict[int, dict] = {}
    for r in db.scalars(select(m.ImpactRecord).order_by(m.ImpactRecord.id)):
        p = pf.project(r.project_id)
        chain = chains.setdefault(r.project_id, {"project_id": p.id, "project": p.name, "department": p.department, "levels": {x: [] for x in LEVELS}})
        done = safe_div(r.actual, r.target)
        chain["levels"][r.level].append({"id": r.id, "name": r.name, "target": r.target, "actual": r.actual, "unit": r.unit, "evidence": r.evidence, "evidence_type": r.evidence_type, "achievement": None if done is None else done * 100})
    out = []
    for c in chains.values():
        measured = any(x["actual"] is not None for x in c["levels"]["Outcome"])
        out.append(c | {"levels": [{"level": k, "items": v} for k, v in c["levels"].items()], "statement": "Outcomes are observed changes. Without a comparison group they do not prove that the project caused them." if measured else "No outcome has been measured yet, so only delivery can be reported."})
    return clean(out)


@router.get("/cohorts")
def cohorts(db: Session = Depends(get_db)):
    return clean(cohort_table(db))


def cohort_table(db: Session) -> list[dict]:
    out = []
    for r in db.execute(text("SELECT * FROM analytics.v_program_outcomes ORDER BY start_date")).mappings():
        pct = lambda a, b: None if (v := safe_div(a, b)) is None else v * 100  # noqa: E731
        finished = (r["completed"] or 0) + (r["withdrawn"] or 0) > 0
        out.append({"program_id": r["program_id"], "project_id": r["project_id"], "name": r["name"], "cohort": r["cohort"], "start_date": r["start_date"], "end_date": r["end_date"], "capacity": r["capacity"], "enrolled": r["enrolled"] or 0, "completed": r["completed"] or 0, "withdrawn": r["withdrawn"] or 0,
                    "attendance_rate": pct(r["sessions_attended"], r["sessions_recorded"]), "participation_rate": pct(r["sessions_participated"], r["sessions_attended"]), "completion_rate": pct(r["completed"], r["enrolled"]) if finished else None, "in_progress": not finished,
                    "paired_surveys": r["paired"] or 0, "pre_score": float(r["pre_score"]) if r["pre_score"] is not None else None, "post_score": float(r["post_score"]) if r["post_score"] is not None else None,
                    "knowledge_gain": float(r["post_score"] - r["pre_score"]) if r["post_score"] is not None else None, "satisfaction": float(r["satisfaction"]) if r["satisfaction"] is not None else None})
    return out


@router.get("/early-warnings")
def early_warnings(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    """Descriptive, diagnostic and predictive views in one place."""
    rows = []
    for p in pf.projects:
        if p.status != "Active":
            continue
        est = forecasting.completion_estimate(p, pf.today)
        cost_pace = None
        if p.finance_visible and p.progress and p.progress >= 0.15 and p.actual_cost:
            cost_pace = p.actual_cost / p.progress
        rows.append({"project_id": p.id, "name": p.name, "department": p.department, "progress": p.progress, "planned_progress": p.planned_progress(pf.today), "target": p.target, "estimate": est, "health": insights.health(p, pf.today, pf.settings),
                     "flags": insights.project_flags(p, pf.today, pf.settings), "approved_budget": p.approved_budget, "eac": p.eac if p.finance_visible else None, "cost_at_pace": cost_pace})
    order = {"At risk": 0, "Needs attention": 1, "On track": 2}
    rows.sort(key=lambda r: (order[r["health"]], -(r["estimate"].get("days_from_target") or -999)))
    return clean({"projects": rows, "factors": delay_factors(db, pf), "models": [task_model(db, user, pf), forecasting.project_delay_gate(sum(1 for p in pf.projects if p.completed))]})


def task_frame(db: Session) -> pd.DataFrame:
    rows = db.execute(text("""
        SELECT t.id, t.title, t.project_id, p.name AS project, p.status AS project_status, t.start_date, t.due_date, t.completed_date, t.estimated_hours, t.priority, t.assignee_id,
               EXISTS (SELECT 1 FROM task_dependencies d WHERE d.task_id = t.id) AS has_dependency,
               (SELECT count(*) FROM tasks o WHERE o.assignee_id = t.assignee_id AND o.id <> t.id AND o.start_date <= t.start_date AND (o.completed_date IS NULL OR o.completed_date > t.start_date)) AS open_tasks_of_assignee
        FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.start_date IS NOT NULL AND t.due_date IS NOT NULL""")).mappings().all()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        return df
    df["planned_days"] = [(a - b).days for a, b in zip(df["due_date"], df["start_date"], strict=True)]
    df["is_high_priority"] = df["priority"].isin(["High", "Critical"]).astype(float)
    df["has_dependency"] = df["has_dependency"].astype(float)
    df["late"] = [bool(c and c > d) for c, d in zip(df["completed_date"], df["due_date"], strict=True)]
    return df


def task_model(db: Session, user: CurrentUser, pf: Portfolio) -> dict:
    df = task_frame(db)
    if df.empty:
        return forecasting.task_delay_model(pd.DataFrame(columns=[*forecasting.FEATURES, "due_date", "late"]), pd.DataFrame(columns=forecasting.FEATURES), user.data_origin == "synthetic")
    done = df[df["completed_date"].notna()].copy()
    done["late"] = done["late"].astype(int)
    live = df[df["completed_date"].isna() & (df["project_status"] == "Active") & (df["due_date"] >= pf.today)]
    return forecasting.task_delay_model(done, live, user.data_origin == "synthetic")


def delay_factors(db: Session, pf: Portfolio) -> list[dict]:
    """Late rate of finished tasks with and without each characteristic. Association only."""
    df = task_frame(db)
    if df.empty:
        return []
    done = df[df["completed_date"].notna()]
    if len(done) < 40:
        return []
    median = done["estimated_hours"].median()
    tests = [("Depends on another task", done["has_dependency"] == 1), (f"Larger than {median:.0f} hours", done["estimated_hours"] > median), ("High or critical priority", done["is_high_priority"] == 1),
             ("Assignee had 4 or more other open tasks", done["open_tasks_of_assignee"] >= 4)]
    out = []
    for name, mask in tests:
        a, b = done[mask], done[~mask]
        if len(a) >= 15 and len(b) >= 15:
            out.append({"factor": name, "late_rate_with": float(a["late"].mean() * 100), "late_rate_without": float(b["late"].mean() * 100), "tasks_with": len(a), "tasks_without": len(b)})
    return sorted(out, key=lambda x: -abs(x["late_rate_with"] - x["late_rate_without"]))
