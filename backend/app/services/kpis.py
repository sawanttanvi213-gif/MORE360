"""KPI comparisons: previous month, quarter, year, target and benchmark."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics.portfolio import safe_div


def shift(d: date, months: int) -> date:
    y, mo = divmod(d.year * 12 + d.month - 1 + months, 12)
    return date(y, mo + 1, 1)


def kpi_view(k: m.Kpi, points: list[m.KpiObservation], people: dict, departments: dict, objectives: dict) -> dict:
    points = sorted(points, key=lambda o: o.period)
    values = {o.period.replace(day=1): o.value for o in points}
    last = points[-1] if points else None
    better = 1 if k.direction == "Higher is better" else -1

    def versus(months: int) -> dict | None:
        """Exact period only. A missing comparison is reported as missing."""
        if last is None:
            return None
        earlier = values.get(shift(last.period.replace(day=1), -months))
        if earlier is None:
            return None
        change = last.value - earlier
        pct = safe_div(change, abs(earlier))
        return {"previous": earlier, "change": change, "percent": None if pct is None else pct * 100, "improved": None if change == 0 else change * better > 0}

    def quarter() -> dict | None:
        if last is None:
            return None
        end = last.period.replace(day=1)
        now = [values.get(shift(end, -i)) for i in range(3)]
        before = [values.get(shift(end, -i)) for i in range(3, 6)]
        if None in now or None in before:
            return None
        a, b = sum(now) / 3, sum(before) / 3
        pct = safe_div(a - b, abs(b))
        return {"previous": b, "current": a, "change": a - b, "percent": None if pct is None else pct * 100, "improved": None if a == b else (a - b) * better > 0}

    achievement = None
    if last and k.target is not None and k.baseline is not None and k.target != k.baseline:
        achievement = (last.value - k.baseline) / (k.target - k.baseline) * 100
    met = None if last is None or k.target is None else (last.value - k.target) * better >= 0
    trend = None
    if len(points) >= 3:
        a, b = points[-3].value, points[-1].value
        steady = points[-3].value and abs(b - a) / abs(a) < 0.02
        trend = "Steady" if steady else "Improving" if (b - a) * better > 0 else "Declining"
    return {
        "id": k.id, "name": k.name, "definition": k.definition, "formula": k.formula, "unit": k.unit, "baseline": k.baseline, "target": k.target, "benchmark": k.benchmark, "benchmark_source": k.benchmark_source, "direction": k.direction,
        "frequency": k.frequency, "owner": people.get(k.owner_id), "data_source": k.data_source, "department_id": k.department_id, "department": departments.get(k.department_id), "objective_id": k.objective_id, "objective": objectives.get(k.objective_id), "project_id": k.project_id,
        "actual": last.value if last else None, "period": last.period if last else None, "variance": last.value - k.target if last and k.target is not None else None, "target_met": met, "progress_to_target": achievement, "trend": trend,
        "mom": versus(1) if k.frequency == "Monthly" else None, "qoq": quarter() if k.frequency == "Monthly" else None, "yoy": versus(12), "history": [{"period": o.period, "value": o.value} for o in points],
    }


def load_kpis(db: Session, department_id: int | None = None, until: date | None = None) -> list[dict]:
    query = select(m.Kpi).order_by(m.Kpi.name)
    if department_id:
        query = query.where(m.Kpi.department_id == department_id)
    kpis = list(db.scalars(query))
    people = dict(db.execute(select(m.Employee.id, m.Employee.name)).all())
    departments = dict(db.execute(select(m.Department.id, m.Department.name)).all())
    objectives = dict(db.execute(select(m.StrategicObjective.id, m.StrategicObjective.name)).all())
    obs: dict[int, list] = {}
    q = select(m.KpiObservation)
    if until:
        q = q.where(m.KpiObservation.period <= until)
    for o in db.scalars(q):
        obs.setdefault(o.kpi_id, []).append(o)
    return [kpi_view(k, obs.get(k.id, []), people, departments, objectives) for k in kpis]
