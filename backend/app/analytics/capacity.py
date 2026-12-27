"""Resource capacity.

Available capacity   = scheduled working hours - unavailable hours
Utilization          = allocated hours / available capacity x 100
Remaining capacity   = available capacity - allocated hours
Overallocated hours  = max(allocated hours - available capacity, 0)

Allocated hours for a person, project and week are the greater of
  * the weekly hours reserved by the project assignment, and
  * the remaining hours of open tasks assigned to that person, spread evenly to the due date.
Taking the greater of the two means a task already covered by an assignment is not counted twice.
"""
from collections import defaultdict
from datetime import date, timedelta

from .portfolio import Portfolio, monday, safe_div, week_share

COUNTED = ("Active", "Approved", "Completed", "Archived")
OVERDUE_SPREAD_WEEKS = 2


def allocations(pf: Portfolio, weeks: list[date]) -> dict[tuple[int, int, date], float]:
    """Hours keyed by (employee, project, week)."""
    status = {p.id: p for p in pf.projects}
    reserved: dict[tuple[int, int, date], float] = defaultdict(float)
    for a in pf.assignments:
        project = status.get(a.project_id)
        if project is None or project.status not in COUNTED:
            continue
        end = min(a.end, project.completed) if project.completed else a.end
        for w in weeks:
            share = week_share(w, a.start, end)
            if share:
                reserved[(a.employee_id, a.project_id, w)] += a.weekly_hours * share

    scheduled: dict[tuple[int, int, date], float] = defaultdict(float)
    this_week = monday(pf.today)
    for t in pf.tasks:
        project = status.get(t.project_id)
        if project is None or project.status not in COUNTED or t.remaining_hours <= 0 or t.due is None:
            continue
        if t.due < pf.today:
            span = [this_week + timedelta(weeks=i) for i in range(OVERDUE_SPREAD_WEEKS)]
        else:
            first = monday(max(t.start or pf.today, pf.today))
            last = max(monday(t.due), first)
            span = [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]
        for w in span:
            scheduled[(t.assignee_id, t.project_id, w)] += t.remaining_hours / len(span)

    wanted = set(weeks)
    keys = {k for k in [*reserved, *scheduled] if k[2] in wanted}
    return {k: max(reserved.get(k, 0), scheduled.get(k, 0)) for k in keys}


def capacity_table(pf: Portfolio, weeks: list[date], department_id: int | None = None) -> list[dict]:
    """One row per person with a cell per week and totals for the period."""
    alloc = allocations(pf, weeks)
    names = {p.id: p for p in pf.projects}
    rows = []
    for person in pf.people:
        if department_id and person.department_id != department_id:
            continue
        cells, by_project = [], defaultdict(float)
        for w in weeks:
            available = person.available(w)
            hours = 0.0
            for (emp, proj, wk), h in alloc.items():
                if emp == person.id and wk == w:
                    hours += h
                    by_project[proj] += h
            cells.append(measure(available, hours) | {"week": w, "leave": person.unavailable(w)})
        total = measure(sum(c["available"] for c in cells), sum(c["allocated"] for c in cells))
        rows.append(
            {
                "employee_id": person.id, "name": person.name, "title": person.title, "department_id": person.department_id,
                "department": person.department, "employment_type": person.employment_type, "skills": person.skills,
                "weekly_hours": person.weekly_hours, "weeks": cells, **total,
                "peak_utilization": max((c["utilization"] for c in cells if c["utilization"] is not None), default=None),
                "projects": [
                    {"project_id": pid, "code": names[pid].code, "name": names[pid].name, "hours_per_week": h / len(weeks)}
                    for pid, h in sorted(by_project.items(), key=lambda kv: -kv[1])
                ],
            }
        )
    return rows


def measure(available: float, allocated: float) -> dict:
    ratio = safe_div(allocated, available)
    return {
        "available": available,
        "allocated": allocated,
        "utilization": None if ratio is None else ratio * 100,
        "remaining": available - allocated,
        "overallocated": max(allocated - available, 0),
    }


def summarize(rows: list[dict]) -> dict:
    """Totals across people. Overallocation is summed per person, so spare time elsewhere does not hide it."""
    total = measure(sum(r["available"] for r in rows), sum(r["allocated"] for r in rows))
    total["overallocated"] = sum(c["overallocated"] for r in rows for c in r["weeks"])
    return total | {"people": len(rows)}


def department_load(rows: list[dict]) -> list[dict]:
    groups: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["department_id"]].append(r)
    out = [{"department_id": k, "department": v[0]["department"], **summarize(v)} for k, v in groups.items()]
    return sorted(out, key=lambda r: -(r["utilization"] or 0))


def weekly_totals(rows: list[dict], weeks: list[date]) -> list[dict]:
    out = []
    for i, w in enumerate(weeks):
        cells = [r["weeks"][i] for r in rows]
        out.append({"week": w, **measure(sum(c["available"] for c in cells), sum(c["allocated"] for c in cells)),
                    "overallocated": sum(c["overallocated"] for c in cells)})
    return out


def conflicts(rows: list[dict], limit_percent: float = 100) -> list[dict]:
    """People booked beyond the limit on two or more projects in the same week."""
    out = []
    for r in rows:
        over = [c for c in r["weeks"] if c["utilization"] is not None and c["utilization"] > limit_percent + 0.5]
        if over and len(r["projects"]) >= 2:
            out.append(
                {
                    "employee_id": r["employee_id"], "name": r["name"], "department_id": r["department_id"],
                    "department": r["department"], "weeks_over": len(over), "first_week": over[0]["week"],
                    "last_week": over[-1]["week"], "peak_utilization": r["peak_utilization"],
                    "excess_hours": sum(c["overallocated"] for c in over), "projects": r["projects"],
                }
            )
    return sorted(out, key=lambda c: -c["excess_hours"])


def suggest_people(pf: Portfolio, rows: list[dict], needs: dict[str, float], limit: int = 5) -> list[dict]:
    """People ranked by how many needed skills they hold, then level, then free hours per week."""
    out = []
    for r in rows:
        matched = {s: r["skills"][s] for s in needs if s in r["skills"]}
        if not matched:
            continue
        free = max(r["remaining"], 0) / max(len(r["weeks"]), 1)
        coverage = sum(needs[s] for s in matched) / (sum(needs.values()) or 1)
        out.append({"employee_id": r["employee_id"], "name": r["name"], "title": r["title"], "department": r["department"],
                    "matched_skills": matched, "coverage": coverage, "free_hours_per_week": free, "utilization": r["utilization"]})
    out.sort(key=lambda s: (-(s["free_hours_per_week"] >= 2), -s["coverage"], -sum(s["matched_skills"].values()), -s["free_hours_per_week"]))
    return out[:limit]
