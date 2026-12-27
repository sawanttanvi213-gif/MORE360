"""Builds the in-memory portfolio from the rows the current user may see."""
from collections import defaultdict
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..analytics import prioritization
from ..analytics.portfolio import DEFAULT_SETTINGS, Assignment, Leave, Person, PlannedTask, Portfolio, ProjectFacts
from ..models import (
    Department,
    Employee,
    EmployeeRate,
    EmployeeSkill,
    EvaluationCriterion,
    EvaluationScore,
    Milestone,
    OrgSetting,
    Project,
    ProjectAssignment,
    ProjectDependency,
    ProjectEvaluation,
    ProjectSkillNeed,
    ResourceAvailability,
    ScoreOverride,
    Skill,
    StrategicObjective,
    Task,
)


def load_settings(db: Session) -> dict:
    row = db.scalar(select(OrgSetting).where(OrgSetting.key == "analysis"))
    return DEFAULT_SETTINGS | (row.value if row else {})


def load_criteria(db: Session) -> list[EvaluationCriterion]:
    return list(db.scalars(select(EvaluationCriterion).order_by(EvaluationCriterion.position)))


def load_weights(db: Session) -> dict[str, float]:
    return {c.key: c.weight for c in load_criteria(db)}


def load_portfolio(db: Session, today: date, *, finance_scope: str = "all", department_id: int | None = None) -> Portfolio:
    settings, weights = load_settings(db), load_weights(db)
    departments = {d.id: d.name for d in db.scalars(select(Department))}
    objectives = {o.id: o.name for o in db.scalars(select(StrategicObjective))}
    skills = {s.id: s.name for s in db.scalars(select(Skill))}

    progress = {r.project_id: r for r in db.execute(text("SELECT * FROM analytics.v_project_progress"))}
    money = {r.project_id: r for r in db.execute(text("SELECT * FROM analytics.v_project_financials"))}
    hours = dict(db.execute(text("SELECT project_id, actual_hours FROM analytics.v_project_hours")).all())
    late_tasks = dict(db.execute(text(
        "SELECT project_id, count(*) FROM tasks WHERE status <> 'Done' AND due_date < :today GROUP BY 1"), {"today": today}).all())
    missed: dict[int, int] = defaultdict(int)
    for (pid,) in db.execute(select(Milestone.project_id).where(Milestone.completed_date.is_(None), Milestone.due_date < today)):
        missed[pid] += 1

    scores: dict[int, dict[str, int]] = defaultdict(dict)
    for pid, key, score in db.execute(
        select(ProjectEvaluation.project_id, EvaluationScore.criterion_key, EvaluationScore.score)
        .join(EvaluationScore, EvaluationScore.evaluation_id == ProjectEvaluation.id).where(ProjectEvaluation.is_current)
    ):
        scores[pid][key] = score
    overrides = {o.project_id: o.recommendation for o in db.scalars(select(ScoreOverride).where(ScoreOverride.is_active))}
    needs: dict[int, dict[str, float]] = defaultdict(dict)
    for n in db.scalars(select(ProjectSkillNeed)):
        needs[n.project_id][skills[n.skill_id]] = n.effort_share
    depends: dict[int, list[int]] = defaultdict(list)
    for d in db.scalars(select(ProjectDependency)):
        depends[d.project_id].append(d.depends_on_id)

    def as_float(v):
        return None if v is None else float(v)

    projects = []
    for p in db.scalars(select(Project).order_by(Project.code)):
        g, m = progress.get(p.id), money.get(p.id)
        visible = finance_scope == "all" or (finance_scope == "department" and p.department_id == department_id)
        score = prioritization.priority_score(scores[p.id], weights) if weights else None
        override = overrides.get(p.id)
        projects.append(ProjectFacts(
            id=p.id, code=p.code, name=p.name, department_id=p.department_id, department=departments[p.department_id], status=p.status,
            owner_id=p.owner_id, owner=p.owner.name if p.owner else None, objective_id=p.objective_id, objective=objectives.get(p.objective_id),
            start=p.start_date, target=p.target_date, completed=p.completed_date, last_update=p.last_update, next_action=p.next_action,
            success_metrics=p.success_metrics, blockers=p.blockers, mandatory=p.is_mandatory, estimated_hours=p.estimated_hours,
            actual_hours=float(hours.get(p.id) or 0), progress=as_float(g.progress), tasks=g.tasks, tasks_done=g.tasks_done,
            tasks_overdue=late_tasks.get(p.id, 0), milestones=g.milestones, milestones_missed=missed.get(p.id, 0),
            approved_budget=as_float(m.approved_budget) if visible else None, requested_budget=as_float(m.requested_budget) if visible else None,
            actual_cost=float(m.actual_cost) if visible else 0, committed_cost=float(m.committed_cost) if visible else 0,
            remaining_cost=as_float(m.remaining_cost) if visible else None, eac=as_float(m.estimate_at_completion) if visible and m.remaining_cost is not None else None,
            revenue=as_float(m.revenue) if visible else None, revenue_expected=m.revenue_expected if visible else False,
            scores=dict(scores[p.id]), score=score, recommendation=override or prioritization.classify(score, settings), override=override,
            skills=dict(needs[p.id]), depends_on=depends[p.id], finance_visible=visible,
        ))

    rates = dict(db.execute(select(EmployeeRate.employee_id, EmployeeRate.hourly_cost)).all())
    held: dict[int, dict[str, int]] = defaultdict(dict)
    for s in db.scalars(select(EmployeeSkill)):
        held[s.employee_id][skills[s.skill_id]] = s.level
    leave: dict[int, list[Leave]] = defaultdict(list)
    for v in db.scalars(select(ResourceAvailability)):
        leave[v.employee_id].append(Leave(v.start_date, v.end_date, v.hours_per_week))
    people = [
        Person(id=e.id, name=e.name, title=e.title, department_id=e.department_id, department=departments[e.department_id], weekly_hours=e.weekly_hours,
               employment_type=e.employment_type, skills=held[e.id], leave=leave[e.id], start=e.start_date, end=e.end_date, hourly_cost=rates.get(e.id))
        for e in db.scalars(select(Employee).where(Employee.is_active).order_by(Employee.name))
    ]
    active_ids = {p.id for p in people}
    assignments = [Assignment(a.project_id, a.employee_id, a.weekly_hours, a.start_date, a.end_date, a.role)
                   for a in db.scalars(select(ProjectAssignment)) if a.employee_id in active_ids]

    logged = dict(db.execute(text("SELECT task_id, sum(hours) FROM time_entries WHERE task_id IS NOT NULL GROUP BY 1")).all())
    tasks = [
        PlannedTask(t.id, t.project_id, t.assignee_id, t.title, max((t.estimated_hours or 0) - float(logged.get(t.id) or 0), 0), t.start_date, t.due_date)
        for t in db.scalars(select(Task).where(Task.status != "Done", Task.assignee_id.is_not(None))) if t.assignee_id in active_ids
    ]
    return Portfolio(today, projects, people, assignments, tasks, settings)


__all__ = ["load_portfolio", "load_settings", "load_weights", "load_criteria"]
