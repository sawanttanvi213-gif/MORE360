"""Early warnings and decisions that need attention. Rules only, no model.

Every insight states what happened, the evidence, the possible impact, a recommended action and a link to the
records it came from.
"""
from collections import defaultdict
from datetime import date

from .capacity import capacity_table, conflicts, department_load
from .portfolio import OPEN_FOR_WORK, Portfolio, ProjectFacts

SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def money(v: float | None) -> str:
    return "not available" if v is None else f"${v:,.0f}"


def project_flags(p: ProjectFacts, today: date, settings: dict) -> list[dict]:
    """Problems on one project. `critical` flags make its health red."""
    flags = []

    def add(key, level, text):
        flags.append({"key": key, "severity": level, "text": text})

    if p.status in ("Active", "On Hold", "Approved"):
        if p.is_overdue(today):
            add("overdue", "critical", f"{(today - p.target).days} days past its target date")
        if p.owner_id is None:
            add("no_owner", "warning", "No owner")
    if p.status == "On Hold" and p.tasks_overdue:
        add("paused_late", "warning", f"On hold with {plural(p.tasks_overdue, 'overdue task')}")
    if p.status == "Active":
        idle = p.days_since_update(today)
        if idle is None or idle >= settings["inactive_days"]:
            add("inactive", "warning", "Never updated" if idle is None else f"No update for {idle} days")
        if not p.next_action:
            add("no_next_action", "warning", "No next action")
        if p.blockers:
            add("blocked", "warning", f"Blocked: {p.blockers}")
        planned = p.planned_progress(today)
        if planned is not None and p.progress is not None and not p.is_overdue(today):
            gap = (planned - p.progress) * 100
            if gap >= settings["schedule_slip_points"]:
                add("behind", "critical" if gap >= 2 * settings["schedule_slip_points"] else "warning", f"{gap:.0f} points behind plan")
        if p.milestones_missed:
            add("missed_milestone", "warning", f"{plural(p.milestones_missed, 'milestone')} missed")
    if p.status in ("Active", "Approved", "Proposed", "Under Evaluation") and not p.success_metrics:
        add("no_metrics", "info", "No success metrics")
    if p.status in OPEN_FOR_WORK and p.finance_visible and p.approved_budget is not None:
        if p.actual_cost > p.approved_budget:
            add("over_budget", "critical", f"Spent {money(p.actual_cost - p.approved_budget)} more than approved")
        elif p.eac is not None and p.eac > p.approved_budget * (1 + settings["overrun_tolerance_percent"] / 100):
            add("forecast_overrun", "warning", f"Forecast to exceed budget by {money(p.eac - p.approved_budget)}")
        elif p.approved_budget and p.actual_cost / p.approved_budget * 100 >= settings["budget_warning_percent"] and (p.progress or 0) < 0.9:
            add("near_budget", "warning", f"{p.actual_cost / p.approved_budget * 100:.0f}% of budget used")
    return flags


def health(p: ProjectFacts, today: date, settings: dict) -> str:
    """On track, Needs attention or At risk. A paused project without a problem is On Hold, because nothing is moving that could be on track."""
    if p.status not in OPEN_FOR_WORK:
        return p.status
    levels = [f["severity"] for f in project_flags(p, today, settings)]
    if "critical" in levels:
        return "At risk"
    if "warning" in levels:
        return "Needs attention"
    return "On Hold" if p.status == "On Hold" else "On track"


def open_dependencies(pf: Portfolio) -> list[tuple[ProjectFacts, ProjectFacts]]:
    """Active or approved projects waiting on a project that is late, paused or stopped."""
    out = []
    for p in pf.committed:
        for k in p.depends_on:
            other = pf.project(k)
            if other and other.status != "Completed" and (other.is_overdue(pf.today) or other.status not in ("Active", "Approved")):
                out.append((p, other))
    return out


def build_insights(pf: Portfolio, *, decisions: list[dict] | None = None, position: dict | None = None,
                   proposals_blocked: list[dict] | None = None, department_id: int | None = None) -> list[dict]:
    today, s = pf.today, pf.settings
    out: list[dict] = []
    in_scope = [p for p in pf.projects if department_id is None or p.department_id == department_id]

    def add(key, severity, title, evidence, impact, action, link, link_label, projects=(), category="Projects", department=None):
        out.append({"key": key, "severity": severity, "title": title, "evidence": evidence, "impact": impact, "action": action, "link": link,
                    "link_label": link_label, "project_ids": [p.id for p in projects], "category": category, "department": department})

    active = [p for p in in_scope if p.status == "Active"]
    idle = [p for p in active if p.last_update is None or p.days_since_update(today) >= s["inactive_days"]]
    if idle:
        idle.sort(key=lambda p: -(p.score or 0))
        top = idle[0]
        add("inactive", "critical" if (top.score or 0) >= s["threshold_prioritize"] else "warning",
            f"{plural(len(idle), 'active project')} {'has' if len(idle) == 1 else 'have'} had no update in {s['inactive_days']} days",
            [f"{p.name}: last update {p.last_update:%d %b}" + (f", priority score {p.score:.0f}" if p.score is not None else "") if p.last_update else f"{p.name}: never updated" for p in idle],
            "Work may have stopped while people and budget are still reserved for it.",
            f"Ask each owner to post an update or move the project to On Hold. Start with {top.name}.",
            "/projects?flag=inactive", "View inactive projects", idle)

    rows = capacity_table(pf, pf.weeks(6), department_id)
    for d in department_load(rows):
        if d["utilization"] and d["utilization"] > s["overallocation_percent"] + 3:
            over = sorted((r for r in rows if r["department_id"] == d["department_id"] and (r["utilization"] or 0) > 100), key=lambda r: -r["utilization"])
            add(f"capacity-{d['department_id']}", "critical", f"{d['department']} is planned at {d['utilization']:.0f}% of its available hours",
                [f"{d['allocated'] / 6:.0f} hours a week planned against {d['available'] / 6:.0f} available over the next 6 weeks"]
                + [f"{r['name']}: {r['utilization']:.0f}%" for r in over[:3]],
                "Deadlines on this department's projects are likely to slip, starting with the busiest people.",
                "Move work to people with free time, postpone a lower-priority project, or test extra capacity in the Scenario Planner.",
                f"/resources?department={d['department_id']}", "View team capacity", category="Capacity", department=d["department"])
    for c in conflicts(rows, s["overallocation_percent"])[:3]:
        if c["excess_hours"] < 12:
            continue
        names = [p["name"] for p in c["projects"][:3]]
        add(f"conflict-{c['employee_id']}", "warning", f"{c['name']} is booked on {plural(len(c['projects']), 'project')} beyond available hours",
            [f"Peak of {c['peak_utilization']:.0f}% between {c['first_week']:%d %b} and {c['last_week']:%d %b}", f"{c['excess_hours']:.0f} hours more than available", "Largest: " + ", ".join(names)],
            "These projects overlap and compete for the same person.", f"Agree which project comes first, or reassign part of {names[0]}.",
            f"/resources?employee={c['employee_id']}", f"View {c['name'].split()[0]}'s allocation", category="Capacity", department=c["department"])

    for p in active:
        if not p.finance_visible or p.approved_budget is None:
            continue
        if p.actual_cost > p.approved_budget or (p.eac or 0) > p.approved_budget * (1 + s["overrun_tolerance_percent"] / 100):
            over = p.actual_cost > p.approved_budget
            add(f"budget-{p.id}", "critical" if over else "warning",
                f"{p.name} {'has exceeded' if over else 'is forecast to exceed'} its approved budget",
                [f"Approved {money(p.approved_budget)}, spent {money(p.actual_cost)}", f"Forecast at completion {money(p.eac)}"
                 + (f" with {p.progress * 100:.0f}% of work complete" if p.progress is not None else "")],
                f"Forecast overrun of {money((p.eac or p.actual_cost) - p.approved_budget)}, to be covered from other work or funding.",
                "Review the remaining scope with the owner and approve either a reduced scope or a budget change.",
                f"/projects/{p.id}?tab=budget", "Open budget", [p], "Finance", p.department)
        elif p.actual_cost / p.approved_budget * 100 >= s["budget_warning_percent"] and (p.progress or 0) < 0.9:
            add(f"budget-{p.id}", "warning", f"{p.name} is approaching its approved budget",
                [f"{p.actual_cost / p.approved_budget * 100:.0f}% of {money(p.approved_budget)} is spent", f"{(p.progress or 0) * 100:.0f}% of work is complete"],
                "There is little room left for the remaining work.", "Confirm the cost of the remaining work before approving new spending.",
                f"/projects/{p.id}?tab=budget", "Open budget", [p], "Finance", p.department)

    late = [p for p in in_scope if p.is_overdue(today)]
    if late:
        late.sort(key=lambda p: p.target)
        add("overdue", "critical", f"{plural(len(late), 'project')} {'is' if len(late) == 1 else 'are'} past the target date",
            [f"{p.name}: {(today - p.target).days} days late" + (f", {p.progress * 100:.0f}% complete" if p.progress is not None else "") for p in late],
            "Overdue work holds on to staff that later projects are counting on.", "Agree a new date and recovery plan for each, or close the project formally.",
            "/projects?flag=overdue", "View overdue projects", late)
    paused = sorted((p for p in in_scope if p.status == "On Hold" and p.tasks_overdue), key=lambda p: -p.tasks_overdue)
    if paused:
        add("paused_late", "warning", f"{plural(len(paused), 'paused project')} still {'has' if len(paused) == 1 else 'have'} overdue tasks",
            [f"{p.name}: {plural(p.tasks_overdue, 'overdue task')}" + (f", {p.progress * 100:.0f}% complete" if p.progress is not None else "") for p in paused],
            "People still see this work as late, and the target date assumes it is moving.", "Decide whether to restart it with new dates, or cancel it and close its tasks." if len(paused) == 1 else "For each, decide whether to restart it with new dates, or cancel it and close its tasks.",
            "/projects?flag=paused_late", "View paused projects with overdue tasks", paused)
    for p, other in open_dependencies(pf):
        if department_id is None or p.department_id == department_id:
            why = f"{(today - other.target).days} days late" if other.is_overdue(today) else other.status.lower()
            add(f"dependency-{p.id}-{other.id}", "warning", f"{p.name} is waiting on {other.name}",
                [f"{other.name} is {why}" + (f" and {other.progress * 100:.0f}% complete" if other.progress is not None else "")],
                f"{p.name} cannot finish by {p.target:%d %b} unless this is resolved." if p.target else f"{p.name} cannot finish until this is resolved.",
                f"Decide whether to speed up {other.name} or move the date for {p.name}.", f"/projects/{other.id}", f"Open {other.name}", [p, other], department=p.department)
    unowned = [p for p in in_scope if p.status in OPEN_FOR_WORK and p.owner_id is None]
    if unowned:
        add("no_owner", "warning", f"{plural(len(unowned), 'project')} {'has' if len(unowned) == 1 else 'have'} no owner", [p.name for p in unowned],
            "Nobody is accountable for progress or spending.", "Assign an owner to each project.", "/projects?flag=no_owner", "View projects without owners", unowned)
    if department_id is None and position and not position["feasible"]:
        add("feasibility", "critical", "Current commitments need more skilled time than the team has", position["shortages"],
            "Some committed work cannot be finished on time, even if tasks move between departments.", "Run the portfolio optimizer to see which projects to keep.",
            "/prioritization?tab=optimizer", "Open the optimizer", category="Capacity")
    for b in (proposals_blocked or [])[:2]:
        if department_id is None or b["department_id"] == department_id:
            add(f"proposal-{b['project_id']}", "warning", f"{b['name']} does not fit alongside current commitments", [b["reason"], f"Priority score {b['score']:.0f}"],
                "Approving it as is would delay work already promised.", "Test it in the Scenario Planner with extra capacity or a later start.",
                f"/scenarios?project={b['project_id']}", "Test in Scenario Planner", category="Decisions")
    heavy = [p for p in active if p.recommendation == "Defer" and not p.mandatory and p.weekly_need(today) and p.weekly_need(today) >= 15]
    for p in sorted(heavy, key=lambda p: -(p.weekly_need(today) or 0))[:2]:
        add(f"low-value-{p.id}", "warning", f"{p.name} uses significant time for a low priority score",
            [f"Priority score {p.score:.0f} ({p.recommendation})", f"Needs about {p.weekly_need(today):.0f} hours a week"],
            "Those hours are not available to higher-priority work.", "Reassess its scope with the owner. The score alone is not a reason to stop it.",
            f"/projects/{p.id}?tab=decisions", "Review evaluation", [p], "Decisions", p.department)
    for d in decisions or []:
        if d["due_date"] and d["due_date"] < today:
            add(f"decision-{d['id']}", "warning", f"Decision overdue: {d['title']}", [f"Due {d['due_date']:%d %b}", d["context"]][: 2 if d["context"] else 1],
                "Work that depends on this decision is waiting.", d["recommendation"] or "Record a decision.", "/projects/" + str(d["project_id"]) + "?tab=decisions" if d["project_id"] else "/#decisions", "Open decision", category="Decisions")
    out.sort(key=lambda i: SEVERITY_ORDER[i["severity"]])
    return out


def flag_counts(projects: list[ProjectFacts], today: date, settings: dict) -> dict[str, list[int]]:
    found: dict[str, list[int]] = defaultdict(list)
    for p in projects:
        for f in project_flags(p, today, settings):
            found[f["key"]].append(p.id)
    return dict(found)
