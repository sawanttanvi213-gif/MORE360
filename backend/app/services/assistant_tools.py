"""Approved analytical functions for MORE Insights.

The assistant, with or without a language model, can only call these. Each one reads through the user's own
database session, so row-level security applies, and returns a complete answer with its evidence.
Participant records are never read here: program results come from the aggregated view.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, finance, insights
from ..analytics import prioritization as pz
from ..analytics.portfolio import Portfolio, safe_div
from ..core.security import CurrentUser
from . import decision_support as ds
from .portfolio_loader import load_criteria


@dataclass
class Ctx:
    db: Session
    user: CurrentUser
    pf: Portfolio


@dataclass
class Args:
    department_id: int | None = None
    project_id: int | None = None
    scenario: str | None = None


@dataclass
class Answer:
    answer: str
    metrics: list[dict] = field(default_factory=list)
    records: list[dict] = field(default_factory=list)
    interpretation: str = ""
    recommendation: str = ""
    limitations: list[str] = field(default_factory=list)

    def metric(self, label: str, value: str, kind: str = "Calculated finding"):
        self.metrics.append({"label": label, "value": value, "kind": kind})

    def record(self, label: str, link: str):
        self.records.append({"label": label, "link": link})


def usd(v):
    return "not available" if v is None else f"${v:,.0f}"


def pc(v, digits=0):
    return "not available" if v is None else f"{v:.{digits}f}%"


def names(items: list[str], limit: int = 4) -> str:
    if not items:
        return "none"
    shown = items[:limit]
    rest = len(items) - len(shown)
    if rest:
        return ", ".join(shown) + f" and {rest} more"
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]


NO_DATA = Answer("There are no records to analyze yet.", limitations=["This workspace has no projects. Add or import projects first."])


def attention(c: Ctx, a: Args) -> Answer:
    items = ds.current_insights(c.db, c.user, c.pf, a.department_id)
    if not items:
        return Answer("Nothing needs urgent attention under the current rules.", limitations=["Rules only see what is recorded. Missing updates can hide problems."])
    critical = [i for i in items if i["severity"] == "critical"]
    lead = critical or items
    r = Answer(f"{len(critical)} critical and {len(items) - len(critical)} other items need attention. Start with: {lead[0]['title']}.")
    r.metric("Critical items", str(len(critical)))
    r.metric("Other items", str(len(items) - len(critical)))
    for i in lead[:5]:
        r.metric(i["title"], i["evidence"][0] if i["evidence"] else "")
        r.record(i["link_label"] + ": " + i["title"], i["link"])
    r.interpretation = " ".join(i["impact"] for i in lead[:2])
    r.recommendation = " ".join(i["action"] for i in lead[:3])
    r.limitations = ["Items come from fixed rules with thresholds set in Settings.", "Information you are not permitted to see is left out." if not ds.full_view(c.user) else "Severity reflects the rule, not a judgement of the team."]
    return r


def overallocation(c: Ctx, a: Args) -> Answer:
    weeks = c.pf.weeks(6)
    rows = capacity.capacity_table(c.pf, weeks, a.department_id)
    if not rows:
        return Answer("No people are recorded for that selection.", limitations=["Add employees and their weekly hours first."])
    if a.department_id is None:
        loads = capacity.department_load(rows)
        top = loads[0]
        rows = [r for r in rows if r["department_id"] == top["department_id"]]
    total = capacity.summarize(rows)
    dept = rows[0]["department"]
    over = sorted((r for r in rows if (r["utilization"] or 0) > 100), key=lambda r: -r["utilization"])
    status = "over its available hours" if (total["utilization"] or 0) > 100 else "within its available hours"
    r = Answer(f"{dept} is {status}: {total['allocated'] / 6:.0f} hours a week are planned against {total['available'] / 6:.0f} available, or {pc(total['utilization'])}.")
    r.metric("Utilization, next 6 weeks", pc(total["utilization"]))
    r.metric("Hours beyond individual capacity", f"{total['overallocated']:.0f} over 6 weeks")
    for p in over[:4]:
        r.metric(p["name"], f"{pc(p['utilization'])}, mainly {names([x['name'] for x in p['projects']], 2)}")
    by_project: dict[int, dict] = {}
    for p in rows:
        for x in p["projects"]:
            by_project.setdefault(x["project_id"], {"name": x["name"], "hours": 0})["hours"] += x["hours_per_week"]
    top = sorted(by_project.items(), key=lambda kv: -kv[1]["hours"])[:4]
    for pid, x in top:
        r.record(f"{x['name']}: {x['hours']:.0f} hours a week", f"/projects/{pid}?tab=team")
    r.record("Team capacity", f"/resources?department={rows[0]['department_id']}")
    scored = [(c.pf.project(pid), x) for pid, x in top]
    low = min((s for s in scored if s[0].score is not None), key=lambda s: s[0].score, default=None)
    r.interpretation = f"The largest demands are {names([x['name'] for _, x in top], 3)}."
    if over and low:
        r.recommendation = f"Consider reducing or postponing {low[0].name}, which has the lowest priority score of these ({low[0].score:.0f}) and uses {low[1]['hours']:.0f} hours a week. Test it in the Scenario Planner first."
    elif not over:
        r.recommendation = "No change needed now. Review again when new work is approved."
    r.limitations = ["Allocation is the greater of reserved assignment hours and scheduled task hours.", "Work not recorded as a project or task is not counted."]
    return r


def inactive(c: Ctx, a: Args) -> Answer:
    limit = c.pf.settings["inactive_days"]
    items = [p for p in c.pf.projects if p.status == "Active" and (a.department_id is None or p.department_id == a.department_id) and (p.last_update is None or p.days_since_update(c.pf.today) >= limit)]
    items.sort(key=lambda p: -(p.days_since_update(c.pf.today) or 9999))
    if not items:
        return Answer(f"No active project has gone {limit} days without an update.", limitations=["Projects on hold are not included."])
    r = Answer(f"{len(items)} active {'project has' if len(items) == 1 else 'projects have'} had no update for {limit} days or more: {names([p.name for p in items])}.")
    for p in items:
        r.metric(p.name, f"last update {p.last_update:%d %b %Y}, owner {p.owner or 'not assigned'}" if p.last_update else "never updated", "Verified data")
        r.record(p.name, f"/projects/{p.id}")
    best = max(items, key=lambda p: p.score or 0)
    if best.score is not None:
        r.interpretation = f"{best.name} matters most here, with a priority score of {best.score:.0f}. An inactive project may still hold people and budget."
    r.recommendation = "Ask each owner for an update this week, or move the project to On Hold with a reason."
    r.limitations = ["An update means a recorded change to the project, its tasks, milestones or notes. Work done outside the system is not visible."]
    return r


def accommodate(c: Ctx, a: Args) -> Answer:
    if not c.pf.people:
        return Answer("This cannot be answered yet because no people are recorded.", limitations=["Add employees, skills and weekly hours first."])
    if not ds.full_view(c.user):
        rows = capacity.capacity_table(c.pf, c.pf.weeks(5))
        t = capacity.summarize(rows)
        r = Answer(f"There are about {max(t['remaining'], 0) / 5:.0f} unplanned hours a week across the organization, but whether a new initiative fits also depends on skills and budget.")
        r.metric("Utilization, next 5 weeks", pc(t["utilization"]))
        r.limitations = ["Budget information is restricted for your role, so funding was not checked."]
        r.recommendation = "Ask an analyst to test the initiative in the Scenario Planner."
        return r
    where = ds.position(c.pf)
    blocked = ds.blocked_proposals(c.pf) if where["feasible"] else []
    pool = [p for p in c.pf.projects if p.status == "Under Evaluation" and p.score is not None]
    fits = [p for p in pool if p.id not in {b["project_id"] for b in blocked}] if where["feasible"] else []
    tight = [s for s in where["skills"] if (s["load"] or 0) >= 70]
    if not where["feasible"]:
        r = Answer("Not without changes. Current commitments already need more skilled time than is available.")
    elif fits:
        r = Answer(f"Yes, depending on the initiative. {len(fits)} of {len(pool)} evaluated proposals could each be added to current commitments: {names([p.name for p in sorted(fits, key=lambda p: -p.score)])}.")
    else:
        r = Answer("Current commitments fit, but none of the evaluated proposals could be added without delaying other work." if pool else "Current commitments fit, but there is no evaluated proposal to test.")
    t = where["totals"]
    r.metric("Planned share of available hours", pc(t["utilization"]))
    r.metric("Budget left after current commitments", usd(t["budget_remaining"]))
    for s in tight[:3]:
        r.metric(f"Tight skill: {s['skill']}", f"{s['needed']:.0f} of {s['available']:.0f} hours a week used")
    for b in blocked[:3]:
        r.metric(f"Does not fit: {b['name']}", b["reason"])
        r.record(b["name"], f"/projects/{b['project_id']}")
    for p in fits[:3]:
        r.record(p.name, f"/projects/{p.id}")
    r.record("Scenario Planner", "/scenarios")
    r.interpretation = "Spare hours only help if they belong to people with the right skills." + (f" {tight[0]['skill']} is the tightest skill." if tight else "")
    r.recommendation = "Test the initiative in the Scenario Planner with its real dates, hours and skills before approving it."
    r.limitations = ["Each proposal was tested on its own, not together with the others.", *where["shortages"][:1], "Assumes work can move to anyone who has the skill."]
    return r


def variance(c: Ctx, a: Args) -> Answer:
    if c.user.finance_scope == "none":
        return Answer("Budget information is restricted for your role.", limitations=["Ask an executive or analyst for this figure."])
    groups: dict[str, list] = {}
    for p in c.pf.projects:
        if p.finance_visible and p.status in ("Active", "Approved", "On Hold") and p.approved_budget:
            groups.setdefault(p.department, []).append(p)
    if not groups:
        return Answer("No approved budgets are recorded for open projects, so there is no variance to report.", limitations=["Record budgets first."])
    rows = sorted(((d, finance.rollup(ps)) for d, ps in groups.items() if finance.rollup(ps)["variance"] is not None), key=lambda x: -abs(x[1]["variance"]))
    d, top = rows[0]
    word = "over" if top["variance"] < 0 else "under"
    r = Answer(f"{d} has the largest budget variance. It is forecast to finish {usd(abs(top['variance']))} {word} its approved budget of {usd(top['approved_budget'])}.")
    for name, x in rows[:5]:
        r.metric(name, f"{usd(abs(x['variance']))} {'over' if x['variance'] < 0 else 'under'} budget, {pc(x['budget_utilization'])} spent")
    drivers = sorted((p for p in groups[d] if p.eac is not None), key=lambda p: p.approved_budget - p.eac)
    for p in drivers[:3]:
        r.record(f"{p.name}: forecast {usd(p.eac)} against {usd(p.approved_budget)}", f"/projects/{p.id}?tab=budget")
    if drivers and drivers[0].eac > drivers[0].approved_budget:
        r.interpretation = f"{drivers[0].name} drives this result with a forecast overrun of {usd(drivers[0].eac - drivers[0].approved_budget)}."
        r.recommendation = f"Review the remaining scope of {drivers[0].name} and decide on a scope or budget change."
    else:
        r.interpretation = "Spending below budget can mean savings or late work. Check progress before reusing the money."
        r.recommendation = "Confirm the forecasts with project owners."
    r.limitations = ["Variance is approved budget less forecast at completion, for open projects only.", "The forecast uses each owner's estimate of remaining cost."]
    if c.user.finance_scope == "department":
        r.limitations.append("Only your own department's finances are included.")
    return r


def accomplishments(c: Ctx, a: Args) -> Answer:
    start = c.pf.today.replace(day=1)
    keep = [p for p in c.pf.projects if a.department_id is None or p.department_id == a.department_id]
    ids = [p.id for p in keep] or [0]
    done = [p for p in keep if p.completed and p.completed >= start]
    miles = c.db.execute(select(m.Milestone.name, m.Milestone.project_id, m.Milestone.completed_date).where(m.Milestone.completed_date >= start, m.Milestone.project_id.in_(ids)).order_by(m.Milestone.completed_date.desc())).all()
    tasks = len(c.db.execute(select(m.Task.id).where(m.Task.completed_date >= start, m.Task.project_id.in_(ids))).all())
    people = c.db.execute(select(m.CommunityEvent.beneficiaries).where(m.CommunityEvent.status == "Held", m.CommunityEvent.event_date >= start)).scalars().all() if a.department_id is None else []
    r = Answer(f"Since {start:%d %B}: {len(done)} projects, {len(miles)} milestones and {tasks} tasks were completed.")
    r.metric("Projects completed", str(len(done)), "Verified data")
    r.metric("Milestones completed", str(len(miles)), "Verified data")
    r.metric("Tasks completed", str(tasks), "Verified data")
    if people:
        r.metric("People reached at events", f"{sum(people):,}", "Verified data")
    for p in done:
        r.record(f"Completed: {p.name}", f"/projects/{p.id}")
    for name, pid, day in miles[:6]:
        r.record(f"{name}, {c.pf.project(pid).name} ({day:%d %b})", f"/projects/{pid}?tab=tasks")
    r.interpretation = "These are completed deliverables. They show activity, not impact." if miles or tasks or done else "Nothing was recorded as completed this month."
    r.recommendation = "Pair the main milestones with an outcome measure when reporting them."
    r.limitations = ["Only work marked as complete is counted."]
    return r


def agenda(c: Ctx, a: Args) -> Answer:
    items = ds.current_insights(c.db, c.user, c.pf)
    decisions = ds.pending_decisions(c.db)
    topics = [d["title"] for d in decisions[:4]] + [i["title"] for i in items if i["severity"] == "critical" and not i["key"].startswith("decision")][:4]
    if not topics:
        return Answer("There are no pending decisions or critical issues to discuss.", limitations=["Based on recorded decisions and early-warning rules."])
    r = Answer(f"Discuss {len(decisions)} pending decisions and {sum(i['severity'] == 'critical' for i in items)} critical issues, starting with: {topics[0]}.")
    for n, x in enumerate(topics, 1):
        r.metric(f"Item {n}", x, "Verified data" if n <= min(len(decisions), 4) else "Calculated finding")
    for d in decisions[:5]:
        r.record(d["title"], f"/projects/{d['project_id']}?tab=decisions" if d["project_id"] else "/#decisions")
    late = [d for d in decisions if d["due_date"] and d["due_date"] < c.pf.today]
    r.interpretation = f"{len(late)} of these decisions are past their due date." if late else "All pending decisions are still within their due dates."
    r.recommendation = "Decide overdue items first. Generate the leadership meeting agenda in Reports for a version to share."
    r.limitations = ["Only decisions recorded in the system are listed."]
    return r


def program_summary(c: Ctx, a: Args) -> Answer:
    from ..api.performance import cohort_table

    rows = cohort_table(c.db)
    if not rows:
        return Answer("No program cohorts are recorded.", limitations=["Add a cohort in the Youth Entrepreneurship workspace."])
    closed, live = [x for x in rows if not x["in_progress"]], [x for x in rows if x["in_progress"]]
    r = Answer("")
    parts = []
    if live:
        x = live[-1]
        parts.append(f"{x['cohort']} is running with {x['enrolled']} of {x['capacity']} places filled and {pc(x['attendance_rate'])} attendance so far.")
        r.metric(f"{x['cohort']} attendance to date", pc(x["attendance_rate"]))
    if closed:
        x = closed[-1]
        parts.append(f"The last finished cohort had {pc(x['completion_rate'])} completion" + (f" and an average knowledge gain of {x['knowledge_gain']:.0f} points." if x["knowledge_gain"] is not None else "."))
        for k in closed:
            r.metric(k["cohort"], f"{k['enrolled']} enrolled, {pc(k['attendance_rate'])} attendance, {pc(k['completion_rate'])} completion" + (f", +{k['knowledge_gain']:.0f} points" if k["knowledge_gain"] is not None else ""))
    r.answer = " ".join(parts)
    cost = {p.id: p.actual_cost for p in c.pf.projects if p.finance_visible}
    if closed and closed[-1]["project_id"] in cost:
        per = safe_div(cost[closed[-1]["project_id"]], closed[-1]["completed"])
        r.metric(f"Cost per completed participant, {closed[-1]['cohort']}", usd(per))
    if len(closed) >= 2 and closed[-1]["completion_rate"] < closed[0]["completion_rate"] - 3 and closed[-1]["attendance_rate"] > closed[0]["attendance_rate"] + 3:
        r.interpretation = f"Attendance rose from {pc(closed[0]['attendance_rate'])} to {pc(closed[-1]['attendance_rate'])} while completion fell from {pc(closed[0]['completion_rate'])} to {pc(closed[-1]['completion_rate'])}. Hypothesis: final deliverables, not attendance, are where participants drop out."
        r.recommendation = "Interview withdrawn participants and mentors, and review week 5 and 6 deliverables before the next cohort."
    else:
        r.recommendation = "Keep collecting paired surveys so results stay comparable between cohorts."
    r.record("Youth Entrepreneurship workspace", "/departments/youth")
    r.limitations = ["Knowledge gain is an observed change without a comparison group, so it does not prove the program caused it.", "Only totals were used. No participant records were read."]
    return r


def compare_scenario(c: Ctx, a: Args) -> Answer:
    if not c.user.can("scenarios.write") or not ds.full_view(c.user):
        return Answer("Scenarios are restricted for your role.", limitations=["Ask an executive or analyst."])
    found = list(c.db.scalars(select(m.Scenario).where(m.Scenario.status != "Discarded").order_by(m.Scenario.id)))
    if not found:
        return Answer("No scenario has been saved yet.", recommendation="Create one in the Scenario Planner.", limitations=["Nothing to compare."])
    s = next((x for x in found if a.scenario and a.scenario.lower() in x.name.lower()), found[-1])
    base = ds.run_scenario(c.pf, [], {})
    x, b = s.results["metrics"], base["metrics"]
    r = Answer(f"{s.name}: {s.results['message']} The current portfolio: {base['message'][0].lower() + base['message'][1:]}")
    for label, key, f in (("Cost to finish", "total_cost", usd), ("Budget remaining", "budget_remaining", usd), ("Planned share of hours", "utilization", pc), ("Hours that cannot be staffed", "unmet_hours", lambda v: f"{v:.0f}"), ("Achievable priority value", "achievable_value", lambda v: "not available" if v is None else f"{v:.0f}"), ("Projects to postpone", "projects_postponed", str)):
        r.metric(label, f"{f(b[key])} now, {f(x[key])} in the scenario")
    r.record(s.name, f"/scenarios?open={s.id}")
    r.interpretation = " ".join(s.results["shortages"][:2]) if not s.results["feasible"] else f"The scenario keeps every commitment and changes the cost to finish by {usd(x['total_cost'] - b['total_cost'])}."
    better = [o for o in found if o.id != s.id and o.results and o.results["feasible"]]
    r.recommendation = ("Consider " + names([o.name for o in better], 2) + ", which can be fully staffed and funded.") if not s.results["feasible"] and better else "Review the assumptions, then ask the Executive Director to approve it." if s.results["feasible"] else "Add capacity, move dates or postpone the projects listed in the scenario."
    r.limitations = [f"The scenario was calculated on {s.calculated_at:%d %b %Y}. Recalculate it if live records changed since.", "Priority value is a ranking measure, not money."]
    return r


def priorities(c: Ctx, a: Args) -> Answer:
    ranked = sorted((p for p in c.pf.projects if p.score is not None and p.status in ("Proposed", "Under Evaluation", "Approved", "Active", "On Hold") and (a.department_id is None or p.department_id == a.department_id)), key=lambda p: -p.score)
    if not ranked:
        return Answer("No project has a complete evaluation, so nothing can be ranked.", limitations=["Score every criterion to get a priority score."])
    r = Answer(f"{ranked[0].name} has the highest priority score ({ranked[0].score:.0f} of 100)" + (f", followed by {names([p.name for p in ranked[1:3]])}." if len(ranked) > 1 else "."))
    for p in ranked[:5]:
        r.metric(p.name, f"{p.score:.0f}, {p.recommendation}" + (" (leadership override)" if p.override else ""))
        r.record(p.name, f"/projects/{p.id}?tab=decisions")
    criteria = load_criteria(c.db)
    if len(ranked) > 1:
        r.interpretation = pz.compare({"name": ranked[0].name, "scores": ranked[0].scores}, {"name": ranked[1].name, "scores": ranked[1].scores}, {k.key: k.weight for k in criteria}, {k.key: k.name for k in criteria})["explanation"]
    low = [p for p in ranked if p.recommendation in ("Defer", "Reassess") and p.status == "Active"]
    r.recommendation = f"Reassess {names([p.name for p in low], 3)} with their owners." if low else "Protect staff time for the top projects."
    missing = [p for p in c.pf.projects if p.score is None and p.status in ("Proposed", "Under Evaluation", "Active", "Approved")]
    r.limitations = ["Scores are judgements made against a rubric. A low score alone is never a reason to stop a project."] + ([f"{len(missing)} open projects are not fully scored and are left out."] if missing else [])
    return r


def project_status(c: Ctx, a: Args) -> Answer:
    p = c.pf.project(a.project_id) if a.project_id else None
    if p is None:
        return Answer("I could not match that to a project.", recommendation="Use the project's full name or code.", limitations=["Only project names in this workspace are matched."])
    today = c.pf.today
    r = Answer(f"{p.name} is {p.status.lower()}" + (f" and {insights.health(p, today, c.pf.settings).lower()}" if p.status in ("Active", "Approved", "On Hold") and insights.health(p, today, c.pf.settings) != p.status else "") + (f", {p.progress * 100:.0f}% complete." if p.progress is not None else "."))
    r.metric("Owner", p.owner or "not assigned", "Verified data")
    if p.target:
        r.metric("Target date", f"{p.target:%d %b %Y}", "Verified data")
    if p.score is not None:
        r.metric("Priority score", f"{p.score:.0f}, {p.recommendation}")
    if p.finance_visible and p.approved_budget is not None:
        r.metric("Budget", f"{usd(p.actual_cost)} of {usd(p.approved_budget)} spent, forecast {usd(p.eac)}")
    flags = insights.project_flags(p, today, c.pf.settings)
    r.interpretation = "Open issues: " + "; ".join(f["text"] for f in flags) + "." if flags else "No early-warning rule is triggered."
    r.recommendation = p.next_action or "Record a next action for this project."
    r.record(p.name, f"/projects/{p.id}")
    r.limitations = ["Progress is based on completed weighted tasks and milestones."] + ([] if p.finance_visible else ["Financial information is restricted for your role."])
    return r


def campaigns(c: Ctx, a: Args) -> Answer:
    rows = list(c.db.scalars(select(m.Campaign).where(m.Campaign.end_date > c.pf.today - timedelta(days=180), m.Campaign.start_date <= c.pf.today)))
    if not rows:
        return Answer("No campaigns ran in the last six months.", limitations=["Add campaigns in the Marketing workspace."])
    scored = [(x, finance.campaign_measures(x)) for x in rows]
    met = [x for x, k in scored if (k["target_achievement"] or 0) >= 100]
    weak = sorted((s for s in scored if s[1]["target_achievement"] is not None), key=lambda s: s[1]["target_achievement"])
    best = weak[-1]
    r = Answer(f"{len(met)} of {len(rows)} campaigns in the last six months reached their registration target. {best[0].name} did best at {pc(best[1]['target_achievement'])} of target.")
    r.metric("Registrations", f"{sum(x.registrations for x in rows):,}", "Verified data")
    for x, k in weak[:3]:
        r.metric(x.name, f"{x.registrations} registrations, {pc(k['target_achievement'])} of target, {pc(k['engagement_rate'], 1)} engagement")
    r.record("Marketing workspace", "/departments/marketing")
    w = weak[0]
    r.interpretation = f"{w[0].name} is furthest from its target. " + (f"Its engagement of {pc(w[1]['engagement_rate'], 1)} shows interest that did not become registrations." if (w[1]["engagement_rate"] or 0) > 6 else "")
    r.recommendation = "Check the landing page and call to action of the weakest campaign before spending more on reach."
    r.limitations = ["Registrations are attributed to the campaign that recorded them. People who saw several campaigns are counted once."]
    return r


def explain_recommendation(c: Ctx, a: Args) -> Answer:
    if not ds.full_view(c.user) or not c.user.can("scenarios.write"):
        return Answer("Portfolio recommendations are restricted for your role.", limitations=["Ask an executive or analyst."])
    found = [s for s in c.db.scalars(select(m.Scenario).where(m.Scenario.status != "Discarded").order_by(m.Scenario.id)) if s.results]
    if not found:
        return Answer("No scenario or recommendation has been saved yet.", recommendation="Run the optimizer or save a scenario first.", limitations=["Nothing to explain."])
    named = next((s for s in found if a.scenario and a.scenario.lower() in s.name.lower()), None)
    ok = [s for s in found if s.results["feasible"]]
    # Highest achievable value wins, then the lowest cost.
    pick = named or max(ok or found, key=lambda s: (s.results["metrics"]["achievable_value"] or 0, -s.results["metrics"]["total_cost"]))
    x = pick.results
    r = Answer(f"{pick.name} is the strongest saved option. {x['message']}" if not named else f"{pick.name}: {x['message']}")
    for s in found:
        k = s.results["metrics"]
        r.metric(s.name, f"{'fits' if s.results['feasible'] else 'does not fit'}, cost to finish {usd(k['total_cost'])}, value {k['achievable_value'] or 0:.0f}, {k['projects_postponed']} postponed")
        r.record(s.name, f"/scenarios?open={s.id}")
    bad = [s for s in found if not s.results["feasible"]]
    r.interpretation = (f"{bad[0].name} falls short because: {' '.join(bad[0].results['shortages'][:2])}" if bad else "Every saved scenario can be staffed and funded, so cost and timing decide.")
    r.recommendation = f"Approve {pick.name} if its assumptions hold, and confirm them with the owners first." if x["feasible"] else "None of the options fits fully. Adjust capacity, dates or scope."
    r.limitations = ["Options are ranked by achievable priority value, then by cost. Other reasons may matter to leadership.", "Applying a scenario needs approval by the Executive Director."]
    return r


def budget_status(c: Ctx, a: Args) -> Answer:
    if c.user.finance_scope == "none":
        return Answer("Budget information is restricted for your role.", limitations=["Ask an executive or analyst for this figure."])
    ps = [p for p in c.pf.projects if p.finance_visible and p.status in ("Active", "Approved", "On Hold") and (a.department_id is None or p.department_id == a.department_id)]
    t = finance.rollup(ps)
    if t["approved_budget"] is None:
        return Answer("No approved budgets are recorded for that selection.", limitations=["Record budgets first."])
    over = sorted((p for p in ps if p.approved_budget and p.eac and p.eac > p.approved_budget), key=lambda p: p.approved_budget - p.eac)
    r = Answer(f"{pc(t['budget_utilization'])} of the approved {usd(t['approved_budget'])} is spent. {len(over)} open {'project is' if len(over) == 1 else 'projects are'} forecast to exceed budget.")
    r.metric("Spent", usd(t["actual_cost"]), "Verified data")
    r.metric("Forecast at completion", usd(t["estimate_at_completion"]))
    r.metric("Forecast overruns", usd(t["forecast_overrun"]))
    for p in over[:4]:
        r.record(f"{p.name}: {usd(p.eac - p.approved_budget)} over", f"/projects/{p.id}?tab=budget")
    r.record("Financial Analytics", "/finance")
    r.interpretation = f"Most of the forecast overrun comes from {over[0].name}." if over else "Forecasts are within approved budgets."
    r.recommendation = f"Decide on the scope or budget of {over[0].name}." if over else "Keep forecasts current so this stays reliable."
    r.limitations = ["Open projects only.", "Internal labor is not included."]
    return r


@dataclass
class Tool:
    run: Callable[[Ctx, Args], Answer]
    description: str
    example: str
    words: dict[str, int]


TOOLS: dict[str, Tool] = {
    "attention": Tool(attention, "Issues needing attention now", "Which projects require immediate attention?", {"attention": 5, "urgent": 5, "immediate": 4, "problem": 3, "issue": 3, "risk": 3, "this week": 3, "wrong": 2}),
    "overallocation": Tool(overallocation, "Why a department or team is overallocated", "Which team has the most work?", {"most work": 8, "too much work": 8, "overallocat": 8, "over-allocat": 8, "overload": 7, "overbooked": 7, "too busy": 6, "capacity": 4, "workload": 5, "utiliz": 5, "stretched": 5}),
    "inactive": Tool(inactive, "Projects without recent updates", "Which projects have been inactive for two weeks?", {"inactive": 8, "no update": 7, "without update": 7, "stale": 6, "stalled": 6, "quiet": 4}),
    "accommodate": Tool(accommodate, "Whether another initiative fits", "Can we accommodate another initiative next month?", {"accommodate": 9, "another initiative": 8, "take on": 7, "new initiative": 6, "new project": 5, "room for": 6, "afford": 4, "enough people": 7, "enough staff": 7}),
    "variance": Tool(variance, "Department budget variance", "Which department has the largest budget variance?", {"variance": 9, "over budget": 5, "overrun": 6}),
    "accomplishments": Tool(accomplishments, "What was completed this month", "What were our major accomplishments this month?", {"accomplish": 9, "achieve": 6, "completed": 4, "finished": 4, "delivered": 5, "progress did": 4}),
    "agenda": Tool(agenda, "Topics for the next leadership meeting", "What should leadership discuss in its next meeting?", {"meeting": 7, "agenda": 9, "discuss": 7, "pending decision": 7, "decisions": 4}),
    "program_summary": Tool(program_summary, "Youth entrepreneurship results", "Summarize the youth entrepreneurship program.", {"youth": 6, "cohort": 7, "participants": 6, "entrepreneur": 6, "attendance": 6, "completion rate": 6}),
    "compare_scenario": Tool(compare_scenario, "Current portfolio against a scenario", "Compare the current portfolio with Scenario B.", {"compare": 4, "scenario": 7, "baseline": 5, "what if": 5, "what would happen": 5}),
    "explain_recommendation": Tool(explain_recommendation, "Why an option is recommended", "Explain the recommended scenario.", {"explain": 5, "recommended": 6, "recommendation": 7, "why should we": 5, "best option": 7, "which scenario": 9, "preferred": 5}),
    "priorities": Tool(priorities, "Ranking of projects", "Which projects should we prioritize?", {"prioriti": 8, "rank": 6, "most important": 6, "highest priority": 7, "postpone": 5, "focus": 4}),
    "budget_status": Tool(budget_status, "Spending against budget", "How much of the budget have we used?", {"budget": 5, "spent": 5, "spending": 5, "expenditure": 5, "cost": 2}),
    "campaigns": Tool(campaigns, "Campaign results", "Which campaigns are reaching their targets?", {"campaign": 8, "registrations": 5, "engagement": 5, "social media": 5, "advertis": 5}),
    "project_status": Tool(project_status, "Status of one project", "What is the status of MOREtv Season 2?", {"status of": 5, "how is": 3}),
}


def extract(c: Ctx, question: str) -> Args:
    q = question.lower()
    a = Args()
    aliases = {"REALESTATE": ["real estate", "property"], "YOUTH": ["youth"], "COMMUNITY": ["community development", "community department"], "MARKETING": ["marketing", "moretv"], "ENERGY": ["green energy", "energy"], "DIGITAL": ["website and digital", "website & digital", "digital department"], "ADMIN": ["administration"]}
    for d in c.db.scalars(select(m.Department)):
        if d.name.lower() in q or any(re.search(rf"\b{re.escape(w)}\b", q) for w in aliases.get(d.code, [])):
            a.department_id = d.id
            break
    match = [p for p in c.pf.projects if p.name.lower() in q or p.code.lower() in q]
    if match:
        a.project_id = max(match, key=lambda p: len(p.name)).id
    s = re.search(r"scenario\s+([a-z0-9])\b", q)
    if s:
        a.scenario = f"Scenario {s.group(1).upper()}"
    return a


def route(c: Ctx, question: str) -> tuple[str | None, Args]:
    """Keyword routing used without a language model. Returns no tool rather than guessing."""
    q, a = question.lower(), extract(c, question)
    scores = {k: sum(w for word, w in t.words.items() if word in q) for k, t in TOOLS.items()}
    if a.project_id:
        scores["project_status"] += 7
    best = max(scores, key=scores.get)
    return (best, a) if scores[best] >= 4 else (None, a)


def unsupported() -> Answer:
    return Answer("I cannot answer that from the approved analyses.", recommendation="Try one of these: " + " ".join(t.example for t in list(TOOLS.values())[:5]), limitations=["I only answer questions covered by a tested analysis, so I do not guess."])


