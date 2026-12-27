"""Report content. One builder per report returns sections; PDF, Excel, CSV and the screen all render the same content."""
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, finance, insights
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser
from . import decision_support as ds
from .kpis import load_kpis


@dataclass
class Ctx:
    db: Session
    user: CurrentUser
    pf: Portfolio
    start: date
    end: date
    department_id: int | None
    project_id: int | None

    @property
    def projects(self):
        return [p for p in self.pf.projects if (self.department_id is None or p.department_id == self.department_id) and (self.project_id is None or p.id == self.project_id)]

    @property
    def live(self):
        return [p for p in self.projects if p.status in ("Active", "Approved", "On Hold")]


def table(columns: list[tuple[str, str]], rows: list[list]) -> dict:
    return {"columns": [{"label": c, "type": t} for c, t in columns], "rows": rows}


def section(title: str, *, text: str = "", metrics: list | None = None, data: dict | None = None) -> dict:
    return {"title": title, "text": text, "metrics": [{"label": a, "value": b, "type": t} for a, b, t in metrics or []], "table": data}


def headline_section(c: Ctx) -> dict:
    k = ds.headline(c.db, c.pf, c.projects, c.start, c.end, c.department_id)
    rows = [("Active projects", k["active_projects"], "integer"), ("On-time delivery in the period", k["on_time_rate"], "percent"), (f"Staff utilization, {k['resource_basis']}", k["resource_utilization"], "percent"), ("Projects needing attention", k["attention"], "integer")]
    if c.user.finance_scope != "none":
        rows.insert(2, ("Budget used on active projects", k["budget_utilization"], "percent"))
    return section("Headline figures", metrics=rows)


def attention_section(c: Ctx, limit: int = 8) -> dict:
    items = ds.current_insights(c.db, c.user, c.pf, c.department_id)[:limit]
    return section("What needs attention", text="" if items else "No early-warning rule is triggered.", data=table([("Severity", "text"), ("What happened", "text"), ("Evidence", "text"), ("Recommended action", "text")],
                   [[i["severity"].capitalize(), i["title"], "; ".join(i["evidence"][:2]), i["action"]] for i in items]) if items else None)


def decisions_section(c: Ctx) -> dict:
    rows = ds.pending_decisions(c.db)
    if c.department_id is not None or c.project_id is not None:
        ids = {p.id for p in c.projects}
        rows = [d for d in rows if d["project_id"] in ids]
    return section("Decisions needed", text="" if rows else "No decision is pending.", data=table([("Decision", "text"), ("Why now", "text"), ("Recommendation", "text"), ("Due", "date")], [[d["title"], d["context"], d["recommendation"], d["due_date"]] for d in rows]) if rows else None)


def completed_section(c: Ctx) -> dict:
    ids = [p.id for p in c.projects] or [0]
    miles = c.db.execute(select(m.Milestone.project_id, m.Milestone.name, m.Milestone.completed_date).where(m.Milestone.completed_date.between(c.start, c.end), m.Milestone.project_id.in_(ids)).order_by(m.Milestone.completed_date)).all()
    tasks = c.db.scalar(select(func.count(m.Task.id)).where(m.Task.completed_date.between(c.start, c.end), m.Task.project_id.in_(ids)))
    done = [p for p in c.projects if p.completed and c.start <= p.completed <= c.end]
    rows = [[p.name, "Project completed", p.completed] for p in done] + [[c.pf.project(pid).name, n, d] for pid, n, d in miles]
    return section("Completed in the period", text=f"{len(done)} projects, {len(miles)} milestones and {tasks} tasks were completed.", data=table([("Project", "text"), ("Milestone", "text"), ("Date", "date")], rows) if rows else None)


def upcoming_section(c: Ctx, days: int = 21) -> dict:
    ids = [p.id for p in c.live] or [0]
    rows = c.db.execute(select(m.Milestone.project_id, m.Milestone.name, m.Milestone.due_date).where(m.Milestone.completed_date.is_(None), m.Milestone.due_date <= c.pf.today + timedelta(days=days), m.Milestone.project_id.in_(ids)).order_by(m.Milestone.due_date)).all()
    return section(f"Milestones due in the next {days} days", text="" if rows else "None.", data=table([("Project", "text"), ("Milestone", "text"), ("Due", "date"), ("Days", "integer")], [[c.pf.project(p).name, n, d, (d - c.pf.today).days] for p, n, d in rows]) if rows else None)


def projects_section(c: Ctx) -> dict:
    rows = [[p.code, p.name, p.department, p.status, insights.health(p, c.pf.today, c.pf.settings), None if p.progress is None else p.progress * 100, p.owner or "No owner", p.target, p.next_action] for p in c.live]
    return section("Project status", data=table([("Code", "text"), ("Project", "text"), ("Department", "text"), ("Status", "text"), ("Health", "text"), ("Progress", "percent"), ("Owner", "text"), ("Target", "date"), ("Next action", "text")], rows))


def weekly(c: Ctx):
    return [headline_section(c), attention_section(c), decisions_section(c), upcoming_section(c), completed_section(c)]


def monthly(c: Ctx):
    kpis = load_kpis(c.db, c.department_id, c.end)
    rows = [[k["name"], k["department"], k["actual"], k["unit"], k["target"], "Yes" if k["target_met"] else "No" if k["target_met"] is not None else "Not measured", k["trend"], (k["mom"] or {}).get("percent"), (k["yoy"] or {}).get("percent")] for k in kpis]
    return [headline_section(c), section("Performance measures", data=table([("Measure", "text"), ("Department", "text"), ("Latest", "number"), ("Unit", "text"), ("Target", "number"), ("Target met", "text"), ("Trend", "text"), ("Month change", "percent"), ("Year change", "percent")], rows)), completed_section(c), projects_section(c), attention_section(c)]


def project_status(c: Ctx):
    out = [projects_section(c)]
    if c.project_id and c.projects:
        p = c.projects[0]
        flags = insights.project_flags(p, c.pf.today, c.pf.settings)
        out = [section(p.name, text="; ".join(f["text"] for f in flags) or "No early-warning rule is triggered.", metrics=[("Status", p.status, "text"), ("Progress", None if p.progress is None else p.progress * 100, "percent"), ("Hours logged", p.actual_hours, "number"), ("Hours estimated", p.estimated_hours, "number"), ("Priority score", p.score, "number")])]
        if p.finance_visible:
            x = finance.project_measures(p)
            out.append(section("Budget", metrics=[("Approved", x["approved_budget"], "money"), ("Spent", x["actual_cost"], "money"), ("Forecast at completion", x["estimate_at_completion"], "money"), ("Forecast overrun", x["forecast_overrun"], "money")]))
        tasks = c.db.scalars(select(m.Task).where(m.Task.project_id == p.id, m.Task.status != "Done").order_by(m.Task.due_date.nulls_last())).all()
        out.append(section("Open tasks", data=table([("Task", "text"), ("Status", "text"), ("Priority", "text"), ("Due", "date"), ("Blocker", "text")], [[t.title, t.status, t.priority, t.due_date, t.blocker] for t in tasks])))
    return [*out, upcoming_section(c), completed_section(c)]


def financial(c: Ctx):
    ps = [p for p in c.live if p.finance_visible]
    t = finance.rollup(ps)
    rows = []
    for p in sorted(ps, key=lambda p: (p.approved_budget or 0) - (p.eac or 0)):
        x = finance.project_measures(p)
        rows.append([p.code, p.name, p.department, x["approved_budget"], x["actual_cost"], x["committed_cost"], x["estimate_at_completion"], x["variance"], x["budget_utilization"]])
    ids = [p.id for p in c.projects if p.finance_visible] or [0]
    cats = c.db.execute(select(m.Expense.category, func.sum(m.Expense.amount)).where(m.Expense.project_id.in_(ids), m.Expense.status == "Actual", m.Expense.expense_date.between(c.start, c.end)).group_by(m.Expense.category).order_by(func.sum(m.Expense.amount).desc())).all()
    return [
        section("Open project totals", metrics=[("Approved budget", t["approved_budget"], "money"), ("Spent", t["actual_cost"], "money"), ("Committed", t["committed_cost"], "money"), ("Forecast at completion", t["estimate_at_completion"], "money"), ("Forecast overruns", t["forecast_overrun"], "money")]),
        section("Variance by project", text="A negative variance means the forecast is above the approved budget.", data=table([("Code", "text"), ("Project", "text"), ("Department", "text"), ("Approved", "money"), ("Spent", "money"), ("Committed", "money"), ("Forecast", "money"), ("Variance", "money"), ("Used", "percent")], rows)),
        section("Spending in the period by category", data=table([("Category", "text"), ("Amount", "money")], [[k, float(v)] for k, v in cats])),
    ]


def resources(c: Ctx):
    weeks = c.pf.weeks(6)
    rows = capacity.capacity_table(c.pf, weeks, c.department_id)
    t = capacity.summarize(rows)
    clashes = capacity.conflicts(rows)
    return [
        section("Next six weeks", metrics=[("Utilization", t["utilization"], "percent"), ("Hours available", t["available"], "number"), ("Hours planned", t["allocated"], "number"), ("Hours beyond individual capacity", t["overallocated"], "number")]),
        section("By department", data=table([("Department", "text"), ("People", "integer"), ("Available", "number"), ("Planned", "number"), ("Utilization", "percent"), ("Over capacity", "number")], [[d["department"], d["people"], d["available"], d["allocated"], d["utilization"], d["overallocated"]] for d in capacity.department_load(rows)])),
        section("By person", data=table([("Name", "text"), ("Department", "text"), ("Available", "number"), ("Planned", "number"), ("Utilization", "percent"), ("Largest project", "text")], [[r["name"], r["department"], r["available"], r["allocated"], r["utilization"], r["projects"][0]["name"] if r["projects"] else ""] for r in sorted(rows, key=lambda r: -(r["utilization"] or 0))])),
        section("Conflicts", text="" if clashes else "Nobody is booked beyond available hours on two or more projects.", data=table([("Name", "text"), ("Weeks over", "integer"), ("Excess hours", "number"), ("Projects", "text")], [[x["name"], x["weeks_over"], x["excess_hours"], ", ".join(p["name"] for p in x["projects"])] for x in clashes]) if clashes else None),
    ]


def portfolio(c: Ctx):
    ranked = sorted((p for p in c.projects if p.score is not None and p.status in ("Proposed", "Under Evaluation", "Approved", "Active", "On Hold")), key=lambda p: -p.score)
    out = [section("Ranked portfolio", data=table([("Rank", "integer"), ("Project", "text"), ("Department", "text"), ("Status", "text"), ("Score", "number"), ("Recommendation", "text")], [[n, p.name, p.department, p.status, p.score, p.recommendation + (" (override)" if p.override else "")] for n, p in enumerate(ranked, 1)]))]
    if ds.full_view(c.user) and c.pf.people:
        from ..analytics.optimizer import optimize
        r = optimize(c.pf, ds.default_rules(c.pf))
        if r["status"] == "optimal":
            x = r["totals"]
            out.append(section("Optimized portfolio", text="Highest total priority value within budget, staff time, skills and dependencies.", metrics=[("Projects", x["projects"], "integer"), ("Cost to finish", x["forward_cost"], "money"), ("Budget remaining", x["budget_remaining"], "money"), ("Planned share of hours", x["utilization"], "percent")],
                               data=table([("Project", "text"), ("Basis", "text"), ("Score", "number"), ("Cost to finish", "money"), ("Hours a week", "number")], [[p["name"], p["basis"], p["score"], p["forward_cost"], p["weekly_hours"]] for p in r["selected"]])))
            out.append(section("Deferred", data=table([("Project", "text"), ("Score", "number"), ("Reason", "text")], [[p["name"], p["score"], p["reason"]] for p in r["deferred"]])))
        else:
            out.append(section("Optimized portfolio", text=r["message"] + " " + " ".join(r.get("shortages", []))))
        out.append(section("Assumptions", data=table([("Assumption", "text")], [[a] for a in r["assumptions"]])))
    return out


def decision_report(c: Ctx):
    """Scenario comparison for leadership: baseline, options, trade-offs and the decision taken."""
    if not ds.full_view(c.user):
        return [section("Restricted", text="Scenario results need organization-wide financial access.")]
    from ..api.scenarios import same_plan
    items = [s for s in c.db.scalars(select(m.Scenario).where(m.Scenario.status != "Discarded").order_by(m.Scenario.id)) if s.results]
    applied = max((s for s in items if s.status == "Applied"), key=lambda s: s.calculated_at, default=None)
    # After a decision, the options stay compared with the plan that was in place when it was taken.
    base = (applied.settings.get("baseline") if applied else None) or ds.run_scenario(c.pf, [], {})
    left_out = [s.name for s in items if s.settings.get("baseline") and not same_plan(s.settings["baseline"], base)]
    items = [s for s in items if s.name not in left_out]
    options = [("Plan before the decision" if applied else "Current plan", base, "Baseline")] + [(s.name, s.results, s.status) for s in items]
    rows = [[n, st, "Yes" if r["feasible"] else "No", r["metrics"]["total_cost"], r["metrics"]["budget_remaining"], r["metrics"]["utilization"], r["metrics"]["unmet_hours"], r["metrics"]["achievable_value"], r["metrics"]["projects_postponed"]] for n, r, st in options]
    out = [attention_section(c, 5), section("Options compared", text="Priority value is a ranking measure, not money." + (f" Left out because the live plan was different when they were calculated: {', '.join(left_out)}." if left_out else ""), data=table([("Option", "text"), ("Status", "text"), ("Fits", "text"), ("Cost to finish", "money"), ("Budget remaining", "money"), ("Planned hours", "percent"), ("Unstaffed hours", "number"), ("Achievable value", "number"), ("Postponed", "integer")], rows))]
    for s in items:
        notes = [s.results["message"], *s.results["shortages"][:3]] + ([f"Would postpone: {', '.join(p['name'] for p in s.results['postponed'])}."] if s.results["postponed"] else [])
        out.append(section(s.name, text=" ".join(filter(None, [s.description, *notes]))))
    decided = c.db.scalars(select(m.Decision).where(m.Decision.scenario_id.is_not(None)).order_by(m.Decision.id.desc())).all()
    out.append(section("Decision taken", text="" if decided else "No scenario has been approved yet.", data=table([("Decision", "text"), ("Outcome", "text"), ("By", "text"), ("Date", "date")], [[d.title, d.outcome, d.decided_by, d.decided_on] for d in decided]) if decided else None))
    return out


def youth(c: Ctx):
    from ..api.performance import cohort_table
    cost = {p.id: p.actual_cost for p in c.pf.projects if p.finance_visible}
    rows = [[x["cohort"], x["start_date"], x["enrolled"], x["attendance_rate"], x["completion_rate"], x["knowledge_gain"], x["paired_surveys"], x["satisfaction"]] + ([cost[x["project_id"]] / x["enrolled"] if x["enrolled"] and x["project_id"] in cost else None] if cost else []) for x in cohort_table(c.db)]
    cols = [("Cohort", "text"), ("Start", "date"), ("Enrolled", "integer"), ("Attendance", "percent"), ("Completion", "percent"), ("Knowledge gain", "number"), ("Paired surveys", "integer"), ("Satisfaction (1 to 5)", "number")] + ([("Cost per participant", "money")] if cost else [])
    chain = c.db.execute(select(m.ImpactRecord).join(m.Project, m.Project.id == m.ImpactRecord.project_id).join(m.Department, m.Department.id == m.Project.department_id).where(m.Department.code == "YOUTH").order_by(m.ImpactRecord.id)).scalars().all()
    return [section("Cohort results", text="A running cohort has no completion rate yet. Knowledge gain uses participants with both surveys.", data=table(cols, rows)),
            section("Results chain", text="Outcomes are observed changes without a comparison group. They do not prove cause.", data=table([("Level", "text"), ("Measure", "text"), ("Target", "number"), ("Actual", "number"), ("Unit", "text"), ("Evidence", "text")], [[r.level, r.name, r.target, r.actual, r.unit, r.evidence_type] for r in chain]))]


def marketing(c: Ctx):
    dept = c.db.scalar(select(m.Department.id).where(m.Department.code == "MARKETING"))
    money = c.user.sees_finance(dept)
    rows, items = [], c.db.scalars(select(m.Campaign).where(m.Campaign.start_date <= c.end, m.Campaign.end_date >= c.start).order_by(m.Campaign.start_date)).all()
    for x in items:
        k = finance.campaign_measures(x)
        rows.append([x.name, x.channel, x.reach, k["engagement_rate"], k["click_through_rate"], x.registrations, x.target_registrations, k["target_achievement"]] + ([k["spend"], k["cost_per_registration"], k["roas"]] if money else []))
    cols = [("Campaign", "text"), ("Channel", "text"), ("Reach", "integer"), ("Engagement", "percent"), ("Click-through", "percent"), ("Registrations", "integer"), ("Target", "integer"), ("Of target", "percent")] + ([("Spend", "money"), ("Cost per registration", "money"), ("ROAS", "number")] if money else [])
    return [section("Campaigns in the period", text=(f"{len(rows)} campaigns ran, with {sum(x.registrations for x in items):,} registrations. " if rows else "No campaign ran in this period. ") + "ROAS is shown only where attributed revenue and paid advertising are both recorded.", data=table(cols, rows) if rows else None)]


def meeting(c: Ctx):
    items = ds.current_insights(c.db, c.user, c.pf, c.department_id)
    topics = [[n, i["title"], i["action"], 10] for n, i in enumerate([i for i in items if i["severity"] == "critical" and not i["key"].startswith("decision")][:5], 1)]
    return [section("Purpose", text="Agree on the decisions below and assign an owner to each critical issue."), decisions_section(c), section("Issues to discuss", data=table([("No.", "integer"), ("Topic", "text"), ("Proposed action", "text"), ("Minutes", "integer")], topics) if topics else None, text="" if topics else "No critical issues."),
            upcoming_section(c, 14), section("Close", text="Confirm decisions, owners and dates. Record them in MORE360 during the meeting.")]


REPORTS = {
    "weekly_briefing": ("Weekly executive briefing", "Headlines, issues and decisions for leadership", weekly, 7, False), "monthly_performance": ("Monthly organizational performance report", "Performance measures, deliveries and project status", monthly, 30, False), "project_status": ("Project status report", "Every open project, or one in detail", project_status, 30, False),
    "financial_variance": ("Financial variance report", "Budget, spending and forecast by project", financial, 90, True), "resource_utilization": ("Resource utilization report", "Capacity, load and conflicts", resources, 42, False), "portfolio_recommendation": ("Strategic portfolio recommendation", "Ranking and optimized portfolio", portfolio, 90, False),
    "executive_decision": ("Executive decision report", "Scenario comparison and the decision taken", decision_report, 30, True), "youth_impact": ("Youth program impact report", "Cohort results from inputs to outcomes", youth, 730, False), "marketing_performance": ("Marketing performance report", "Campaign reach, registrations and cost", marketing, 180, False),
    "leadership_agenda": ("Leadership meeting agenda", "Decisions, issues and timings", meeting, 7, False),
}


def build(key: str, c: Ctx) -> dict:
    title, _d, builder, _days, _f = REPORTS[key]
    dept = c.db.get(m.Department, c.department_id).name if c.department_id else "All departments"
    note = "Synthetic demonstration data. These are not actual MORE figures." if c.user.data_origin == "synthetic" else "Organization records."
    return {"key": key, "title": title, "scope": c.pf.project(c.project_id).name if c.project_id else dept, "from": c.start, "to": c.end, "prepared_on": c.user.today, "prepared_by": c.user.name, "data_note": note, "sections": builder(c)}
