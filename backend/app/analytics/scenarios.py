"""What-if analysis. Assumptions change a copy of the portfolio, then the optimizer evaluates the copy."""
from copy import deepcopy
from datetime import date, timedelta

from . import capacity
from .optimizer import PortfolioModel, Rules, brief, current_position, describe_shortage, totals
from .portfolio import Assignment, Leave, Person, Portfolio, ProjectFacts
from .prioritization import classify, priority_score

KINDS = {
    "add_project": "Add a project",
    "postpone_project": "Postpone a project",
    "pause_project": "Pause a project",
    "budget_change": "Change the available budget",
    "add_employee": "Add an employee or contractor",
    "availability_change": "Change weekly availability",
    "deadline_change": "Change a deadline",
    "reallocate_staff": "Reallocate staff",
    "priority_change": "Change a priority score",
    "cost_change": "Change expected cost",
}


class AssumptionError(ValueError):
    pass


def _date(v) -> date | None:
    return v if isinstance(v, date) or v is None else date.fromisoformat(v)


def _project(pf: Portfolio, params: dict, key: str = "project_id") -> ProjectFacts:
    p = pf.project(int(params.get(key) or 0))
    if p is None:
        raise AssumptionError("A project used in this scenario no longer exists.")
    return p


def _person(pf: Portfolio, params: dict) -> Person:
    p = pf.person(int(params.get("employee_id") or 0))
    if p is None:
        raise AssumptionError("A person used in this scenario is no longer available.")
    return p


def apply(pf: Portfolio, rules: Rules, assumptions: list[dict], weights: dict[str, float]) -> tuple[Portfolio, Rules, float]:
    """Returns a changed copy, its rules, and the extra cost of new hires within the horizon."""
    pf, rules = deepcopy(pf), deepcopy(rules)
    hire_cost, next_id = 0.0, -1
    for item in assumptions:
        kind, p = item["kind"], item["params"]
        if kind == "add_project":
            if p.get("project_id"):
                project = _project(pf, p)
                project.status, project.must_include = "Approved", True
                if p.get("start_date"):
                    project.start = _date(p["start_date"])
                if p.get("target_date"):
                    project.target = _date(p["target_date"])
            else:
                scores = {k: int(v) for k, v in (p.get("scores") or {}).items() if v}
                score = priority_score(scores, weights)
                pf.projects.append(ProjectFacts(
                    id=next_id, code="NEW", name=p["name"], department_id=int(p.get("department_id") or 0), department=p.get("department", ""),
                    status="Approved", start=_date(p["start_date"]), target=_date(p["target_date"]), estimated_hours=float(p["estimated_hours"]),
                    requested_budget=float(p["cost"]), remaining_cost=float(p["cost"]), skills={k: float(v) for k, v in (p.get("skills") or {}).items()},
                    scores=scores, score=score, recommendation=classify(score, pf.settings), hypothetical=True, must_include=True))
                next_id -= 1
        elif kind == "postpone_project":
            project, shift = _project(pf, p), timedelta(weeks=int(p["weeks"]))
            old_start = project.start
            project.start = max(project.start or pf.today, pf.today) + shift
            project.target = project.target + shift if project.target else None
            for a in pf.assignments:
                if a.project_id == project.id and a.end >= pf.today:
                    a.start, a.end = max(a.start, pf.today) + shift, a.end + shift
            if old_start and project.target and project.target < project.start:
                project.target = project.start + timedelta(weeks=4)
        elif kind == "pause_project":
            project = _project(pf, p)
            if project.mandatory:
                raise AssumptionError(f"{project.name} is mandatory and cannot be paused.")
            project.status = "On Hold"
        elif kind == "budget_change":
            if rules.budget is None:
                raise AssumptionError("Set the available budget in Settings before testing a budget change.")
            rules.budget = max(rules.budget + float(p["amount"]), 0)
        elif kind == "add_employee":
            start = _date(p.get("start_date")) or pf.today
            person = Person(id=next_id, name=p.get("name") or "New hire", title=p.get("title") or "New hire", department_id=int(p.get("department_id") or 0),
                            department=p.get("department", ""), weekly_hours=float(p["weekly_hours"]), employment_type=p.get("employment_type", "Contractor"),
                            skills={s: 3 for s in p.get("skills", [])}, start=start, hourly_cost=float(p.get("hourly_cost") or 0))
            pf.people.append(person)
            next_id -= 1
            hire_cost += sum(person.scheduled(w) for w in pf.weeks()) * (person.hourly_cost or 0)
        elif kind == "availability_change":
            _person(pf, p).weekly_hours = float(p["weekly_hours"])
        elif kind == "deadline_change":
            project = _project(pf, p)
            old, project.target = project.target, _date(p["target_date"])
            for a in pf.assignments:
                # Assignments that ran to the old deadline follow it. Shorter time means more hours a week.
                if a.project_id == project.id and old and a.end == old and a.end >= pf.today:
                    before = max((a.end - max(a.start, pf.today)).days, 7)
                    a.end = max(project.target, max(a.start, pf.today) + timedelta(days=7))
                    a.weekly_hours *= before / max((a.end - max(a.start, pf.today)).days, 7)
        elif kind == "reallocate_staff":
            person, hours = _person(pf, p), float(p["weekly_hours"])
            target, source = _project(pf, p, "to_project_id"), _project(pf, p, "from_project_id")
            held = [a for a in pf.assignments if a.employee_id == person.id and a.project_id == source.id and a.end >= pf.today]
            if sum(a.weekly_hours for a in held) + 0.01 < hours:
                raise AssumptionError(f"{person.name} does not have {hours:g} hours a week on {source.name} to move.")
            left = hours
            for a in held:
                moved = min(a.weekly_hours, left)
                a.weekly_hours -= moved
                left -= moved
            end = target.target if target.target and target.target > pf.today else pf.weeks()[-1]
            pf.assignments.append(Assignment(target.id, person.id, hours, max(target.start or pf.today, pf.today), end, "Reallocated"))
        elif kind == "priority_change":
            project = _project(pf, p)
            project.score = float(p["score"])
            project.recommendation = classify(project.score, pf.settings)
        elif kind == "cost_change":
            project, factor = _project(pf, p), 1 + float(p["percent"]) / 100
            if project.forward_cost is None:
                raise AssumptionError(f"{project.name} has no cost estimate to change.")
            project.remaining_cost = project.forward_cost * factor
            project.eac = project.actual_cost + project.remaining_cost
        else:
            raise AssumptionError(f"Unknown assumption: {kind}")
    if rules.budget is not None:
        rules.budget -= hire_cost
    return pf, rules, hire_cost


def evaluate(pf: Portfolio, rules: Rules, hire_cost: float = 0) -> dict:
    """Can every commitment be kept? If not, which ones give way at the least loss of priority value?"""
    weeks = pf.weeks()
    now = current_position(pf, rules, weeks)
    rows = capacity.capacity_table(pf, weeks)
    named = capacity.summarize(rows)
    model = PortfolioModel(pf, weeks, rules, candidates=pf.committed)
    by_id = {d.project.id: d for d in model.demands}

    slip: dict[int, float] = {}
    for u in now["unmet"]:
        d = by_id[u["project_id"]]
        need = sum(d.needs.values()) * float(d.share.sum())
        slip[u["project_id"]] = slip.get(u["project_id"], 0) + u["hours"] / need
    timeline = []
    for d in model.demands:
        p, missing = d.project, min(slip.get(d.project.id, 0), 0.95)
        start, end = p.window(pf.today)
        delay = (end - start).days / 7 * (1 / (1 - missing) - 1)
        timeline.append(brief(p) | {"target": p.target, "projected": end + timedelta(weeks=round(delay)), "delay_weeks": round(delay), "staffed_share": 1 - missing})
    timeline.sort(key=lambda t: (-t["delay_weeks"], t["projected"]))

    plan, postponed, message = None, [], "Every commitment can be staffed and funded."
    kept = {d.project.id for d in model.demands}
    if not now["feasible"]:
        must = {d.project.id: 1 for d in model.demands if d.project.mandatory or d.project.must_include}
        plan = model.solve(must)
        if plan.status == "optimal":
            postponed = [brief(by_id[i].project) | {"weekly_hours": sum(by_id[i].needs.values()), "forward_cost": by_id[i].cost} for i in kept - plan.chosen]
            postponed.sort(key=lambda r: r["score"] or 0)
            kept = plan.chosen
            message = f"Not every commitment fits. Postponing {len(postponed)} project{'s' if len(postponed) != 1 else ''} makes the rest achievable."
        else:
            message = "Not achievable, even if every optional project were postponed. " + " ".join(describe_shortage(model, model.solve(must | {i: 0 for i in kept if i not in must}, elastic=True))[:2])
    after = totals(model, kept)
    committed = now["totals"]
    return {
        "feasible": now["feasible"], "message": message, "shortages": now["shortages"], "postponed": postponed, "timeline": timeline,
        "skills": now["skills"],
        "metrics": {
            "projects": committed["projects"],
            "total_cost": committed["forward_cost"] + hire_cost,
            "hire_cost": hire_cost,
            "budget_remaining": committed["budget_remaining"],
            "hours_available": committed["hours_available"],
            "hours_needed": committed["hours_needed"],
            "utilization": committed["utilization"],
            "unmet_hours": committed["unmet_hours"],
            "named_overallocated_hours": named["overallocated"],
            "achievable_value": after["value"] if plan is None or plan.status == "optimal" else None,
            "committed_value": committed["value"],
            "projects_postponed": len(postponed),
            "projects_delayed": sum(1 for t in timeline if t["delay_weeks"] > 0),
        },
    }


__all__ = ["KINDS", "AssumptionError", "apply", "evaluate", "Leave"]
