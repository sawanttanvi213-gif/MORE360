from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import scenarios as engine
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, get_db, require
from ..core.util import clean
from ..services import records as rec
from ..services.audit import audit
from ..services.decision_support import run_scenario
from ..services.portfolio_loader import load_weights
from .context import get_portfolio

router = APIRouter(prefix="/scenarios", tags=["scenarios"])
REQUIRED = {
    "add_project": (), "postpone_project": ("project_id", "weeks"), "pause_project": ("project_id",), "budget_change": ("amount",), "add_employee": ("weekly_hours", "skills"), "availability_change": ("employee_id", "weekly_hours"),
    "deadline_change": ("project_id", "target_date"), "reallocate_staff": ("employee_id", "from_project_id", "to_project_id", "weekly_hours"), "priority_change": ("project_id", "score"), "cost_change": ("project_id", "percent"),
}
NEW_PROJECT = ("name", "department_id", "start_date", "target_date", "estimated_hours", "cost")


class Assumption(BaseModel):
    kind: str
    params: dict


class ScenarioIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    assumptions: list[Assumption] = []


def check(items: list[Assumption]) -> list[dict]:
    for a in items:
        if a.kind not in REQUIRED:
            raise HTTPException(422, f"Unknown assumption: {a.kind}")
        need = NEW_PROJECT if a.kind == "add_project" and not a.params.get("project_id") else REQUIRED[a.kind]
        missing = [k for k in need if a.params.get(k) in (None, "", [])]
        if missing:
            raise HTTPException(422, f"{engine.KINDS[a.kind]}: fill in {', '.join(k.removesuffix('_id').replace('_', ' ') for k in missing)}.")
    return [a.model_dump() for a in items]


def compute(pf: Portfolio, db: Session, items: list[dict]) -> dict:
    if not pf.people:
        raise HTTPException(422, "Add people and their skills first. Without them there is no capacity to plan with.")
    try:
        return run_scenario(pf, items, load_weights(db))
    except engine.AssumptionError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, "One of the assumptions has a value that cannot be used. Check dates and numbers.") from exc


def same_plan(a: dict | None, b: dict | None) -> bool:
    """True when two baselines describe the same live plan. Rounded, so that storage precision does not matter."""
    flat = lambda r: {k: round(v, 1) if isinstance(v, (int, float)) else v for k, v in ((r or {}).get("metrics") or {}).items()}  # noqa: E731
    return flat(a) == flat(b)


def view(db: Session, s: m.Scenario, live: dict | None = None) -> dict:
    items = db.scalars(select(m.ScenarioAssumption).where(m.ScenarioAssumption.scenario_id == s.id).order_by(m.ScenarioAssumption.position))
    return clean({"id": s.id, "name": s.name, "description": s.description, "status": s.status, "results": s.results, "calculated_at": s.calculated_at, "created_by": s.created_by, "created_at": s.created_at, "approved_by": s.approved_by, "approved_on": s.approved_on,
                  "outdated": live is not None and s.status == "Draft" and s.results is not None and not same_plan(s.settings.get("baseline"), live),
                  "assumptions": [{"kind": a.kind, "label": engine.KINDS.get(a.kind, a.kind), "params": a.params} for a in items]})


@router.get("")
def list_scenarios(db: Session = Depends(get_db), _u: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    live = compute(pf, db, []) if pf.people else None
    return [view(db, s, live) for s in db.scalars(select(m.Scenario).where(m.Scenario.status != "Discarded").order_by(m.Scenario.id))]


@router.get("/baseline")
def baseline(db: Session = Depends(get_db), _u: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    return compute(pf, db, [])


@router.post("/simulate")
def simulate(body: ScenarioIn, db: Session = Depends(get_db), _u: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    """Calculates without saving anything."""
    return compute(pf, db, check(body.assumptions))


def calculate(db: Session, s: m.Scenario, items: list[dict], pf: Portfolio) -> None:
    """The live plan is stored with the results, so a later reader compares like with like."""
    s.results, s.calculated_at, s.settings = compute(pf, db, items), datetime.now(UTC), {"baseline": compute(pf, db, [])}


def assumptions_of(db: Session, s: m.Scenario) -> list[dict]:
    return [{"kind": a.kind, "params": a.params} for a in db.scalars(select(m.ScenarioAssumption).where(m.ScenarioAssumption.scenario_id == s.id).order_by(m.ScenarioAssumption.position))]


def store(db: Session, s: m.Scenario, body: ScenarioIn, pf: Portfolio) -> None:
    items = check(body.assumptions)
    s.name, s.description = body.name, body.description
    calculate(db, s, items, pf)
    db.flush()
    for a in db.scalars(select(m.ScenarioAssumption).where(m.ScenarioAssumption.scenario_id == s.id)):
        db.delete(a)
    db.add_all(m.ScenarioAssumption(scenario_id=s.id, position=i, kind=a["kind"], params=a["params"]) for i, a in enumerate(items))


@router.post("", status_code=201)
def create(body: ScenarioIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    s = m.Scenario(created_by=user.name, settings={}, name=body.name)
    db.add(s)
    store(db, s, body, pf)
    audit(db, user, "created", "scenarios", s.id, f"Saved scenario: {s.name}")
    rec.commit(db)
    return view(db, s)


def draft(db: Session, scenario_id: int) -> m.Scenario:
    s = db.get(m.Scenario, scenario_id)
    if s is None:
        raise HTTPException(404, "Scenario not found.")
    if s.status != "Draft":
        raise HTTPException(409, f"This scenario is already {s.status.lower()} and can no longer change.")
    return s


@router.put("/{scenario_id}")
def update(scenario_id: int, body: ScenarioIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    s = draft(db, scenario_id)
    store(db, s, body, pf)
    audit(db, user, "updated", "scenarios", s.id, f"Recalculated scenario: {s.name}")
    rec.commit(db)
    return view(db, s)


@router.post("/{scenario_id}/recalculate")
def recalculate(scenario_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("scenarios.write")), pf: Portfolio = Depends(get_portfolio)):
    s = draft(db, scenario_id)
    calculate(db, s, assumptions_of(db, s), pf)
    audit(db, user, "updated", "scenarios", s.id, f"Recalculated scenario: {s.name}")
    rec.commit(db)
    return view(db, s)


@router.delete("/{scenario_id}", status_code=204)
def discard(scenario_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("scenarios.write"))):
    s = draft(db, scenario_id)
    s.status = "Discarded"
    audit(db, user, "discarded", "scenarios", s.id, f"Discarded scenario: {s.name}")
    rec.commit(db)


class Approval(BaseModel):
    confirm: bool
    rationale: str = Field(min_length=10)


@router.post("/{scenario_id}/apply")
def apply(scenario_id: int, body: Approval, db: Session = Depends(get_db), user: CurrentUser = Depends(require("scenarios.approve")), pf: Portfolio = Depends(get_portfolio)):
    """The only route from a scenario to live records. Everything happens in one transaction."""
    if not body.confirm:
        raise HTTPException(422, "Confirm that you want to change live records.")
    s = draft(db, scenario_id)
    items = assumptions_of(db, s)
    if not items:
        raise HTTPException(422, "This scenario has no changes to apply.")
    calculate(db, s, items, pf)
    done = [apply_one(db, user, pf, a["kind"], a["params"]) for a in items]
    s.status, s.approved_by, s.approved_on = "Applied", user.name, user.today
    db.add(m.Decision(title=f"Approved scenario: {s.name}"[:200], context=s.description or s.results["message"], recommendation=s.results["message"], outcome=f"{body.rationale.strip().rstrip('.')}. Changes: {' '.join(done)}", status="Approved", scenario_id=s.id,
                      raised_on=user.today, decided_by=user.name, decided_on=user.today))
    audit(db, user, "applied", "scenarios", s.id, f"Applied scenario {s.name}: {' '.join(done)}")
    rec.commit(db)
    return {"applied": done}


def apply_one(db: Session, user: CurrentUser, pf: Portfolio, kind: str, p: dict) -> str:
    from datetime import date as day

    from .projects import next_code

    parse = lambda v: v if v is None or isinstance(v, day) else day.fromisoformat(v)  # noqa: E731
    project = db.get(m.Project, int(p["project_id"])) if p.get("project_id") else None
    if project is not None:
        project.last_update = user.today
    if kind == "add_project":
        if project is not None:
            project.status = "Approved"
            if p.get("start_date"):
                project.start_date = parse(p["start_date"])
            if p.get("target_date"):
                project.target_date = parse(p["target_date"])
            audit(db, user, "status", "projects", project.id, "Approved through a scenario", project_id=project.id)
            return f"{project.name} approved."
        new = m.Project(code=next_code(db), name=p["name"], department_id=int(p["department_id"]), status="Approved", start_date=parse(p["start_date"]), target_date=parse(p["target_date"]), estimated_hours=float(p["estimated_hours"]),
                        business_objective=p.get("business_objective", ""), description="Created from an approved scenario.", last_update=user.today)
        db.add(new)
        db.flush()
        db.add(m.ProjectFinancial(project_id=new.id, requested_budget=float(p["cost"]), remaining_cost=float(p["cost"])))
        skills = {s.name: s.id for s in db.scalars(select(m.Skill))}
        db.add_all(m.ProjectSkillNeed(project_id=new.id, skill_id=skills[k], effort_share=float(v)) for k, v in (p.get("skills") or {}).items() if k in skills and float(v) > 0)
        scores = {k: int(v) for k, v in (p.get("scores") or {}).items() if v}
        if scores:
            from ..analytics.prioritization import priority_score
            weights = load_weights(db)
            ev = m.ProjectEvaluation(project_id=new.id, evaluator=user.name, evaluated_on=user.today, note="Scores entered in the scenario", weights=weights, priority_score=priority_score(scores, weights))
            db.add(ev)
            db.flush()
            db.add_all(m.EvaluationScore(evaluation_id=ev.id, criterion_key=k, score=v) for k, v in scores.items())
        audit(db, user, "created", "projects", new.id, f"Created {new.name} from an approved scenario", project_id=new.id)
        return f"{new.name} added as an approved project. Its budget still needs to be recorded."
    if kind == "postpone_project":
        shift = timedelta(weeks=int(p["weeks"]))
        if project.start_date and project.start_date > user.today:
            project.start_date += shift
        project.target_date = project.target_date + shift if project.target_date else None
        for a in db.scalars(select(m.ProjectAssignment).where(m.ProjectAssignment.project_id == project.id, m.ProjectAssignment.end_date >= user.today)):
            if a.start_date > user.today:
                a.start_date += shift
                a.end_date += shift
            else:  # keep the past part, move what is left
                rest = a.end_date
                a.end_date = max(user.today - timedelta(days=1), a.start_date)
                db.add(m.ProjectAssignment(project_id=a.project_id, employee_id=a.employee_id, role=a.role, weekly_hours=a.weekly_hours, start_date=user.today + shift, end_date=rest + shift))
        audit(db, user, "updated", "projects", project.id, f"Postponed by {p['weeks']} weeks through a scenario", project_id=project.id)
        return f"{project.name} moved by {p['weeks']} weeks."
    if kind == "pause_project":
        project.status = "On Hold"
        audit(db, user, "status", "projects", project.id, "Placed on hold through a scenario", project_id=project.id)
        return f"{project.name} placed on hold."
    if kind == "deadline_change":
        old, project.target_date = project.target_date, parse(p["target_date"])
        for a in db.scalars(select(m.ProjectAssignment).where(m.ProjectAssignment.project_id == project.id)):
            if old and a.end_date == old:
                a.end_date = max(project.target_date, a.start_date)
        audit(db, user, "updated", "projects", project.id, f"Target date changed to {project.target_date:%d %b %Y} through a scenario", project_id=project.id)
        return f"{project.name} now due {project.target_date:%d %b %Y}."
    if kind == "budget_change":
        row = db.scalar(select(m.OrgSetting).where(m.OrgSetting.key == "analysis"))
        row.value = row.value | {"forward_budget": max(float(row.value["forward_budget"]) + float(p["amount"]), 0)}
        return f"Available budget changed by ${float(p['amount']):,.0f}."
    if kind == "add_employee":
        codes = [int(c[1:]) for c in db.scalars(select(m.Employee.code)) if c[1:].isdigit()]
        e = m.Employee(code=f"E{max(codes, default=0) + 1:02d}", name=p.get("name") or "Open position", title=p.get("title") or "New hire", department_id=int(p.get("department_id") or db.scalar(select(m.Department.id).order_by(m.Department.id).limit(1))),
                       employment_type=p.get("employment_type", "Contractor"), weekly_hours=float(p["weekly_hours"]), start_date=parse(p.get("start_date")) or user.today)
        db.add(e)
        db.flush()
        skills = {s.name: s.id for s in db.scalars(select(m.Skill))}
        db.add_all(m.EmployeeSkill(employee_id=e.id, skill_id=skills[s], level=3) for s in p["skills"] if s in skills)
        if p.get("hourly_cost"):
            db.add(m.EmployeeRate(employee_id=e.id, hourly_cost=float(p["hourly_cost"])))
        return f"{e.name} added to the team at {e.weekly_hours:g} hours a week."
    if kind == "availability_change":
        e = db.get(m.Employee, int(p["employee_id"]))
        e.weekly_hours = float(p["weekly_hours"])
        return f"{e.name} set to {e.weekly_hours:g} hours a week."
    if kind == "reallocate_staff":
        hours, source, target = float(p["weekly_hours"]), int(p["from_project_id"]), db.get(m.Project, int(p["to_project_id"]))
        left = hours
        for a in db.scalars(select(m.ProjectAssignment).where(m.ProjectAssignment.employee_id == int(p["employee_id"]), m.ProjectAssignment.project_id == source, m.ProjectAssignment.end_date >= user.today)):
            moved = min(a.weekly_hours, left)
            left -= moved
            if a.weekly_hours - moved < 0.01:
                a.end_date = max(user.today - timedelta(days=1), a.start_date)
            else:
                a.weekly_hours -= moved
        begin = max(target.start_date or user.today, user.today)
        db.add(m.ProjectAssignment(project_id=target.id, employee_id=int(p["employee_id"]), role="Reallocated", weekly_hours=hours, start_date=begin, end_date=max(target.target_date or begin, begin + timedelta(weeks=4))))
        return f"{hours:g} hours a week of {pf.person(int(p['employee_id'])).name}'s time moved to {target.name}."
    if kind == "cost_change":
        f = db.scalar(select(m.ProjectFinancial).where(m.ProjectFinancial.project_id == project.id))
        f.remaining_cost = round((f.remaining_cost or 0) * (1 + float(p["percent"]) / 100), 2)
        return f"Cost to finish {project.name} changed by {float(p['percent']):g}%."
    if kind == "priority_change":
        return f"The test score for {pf.project(int(p['project_id'])).name} was not applied. Record a new evaluation to change it."
    raise HTTPException(422, "Unknown assumption.")
