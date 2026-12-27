"""Department workspaces. Shared summary for every department, plus the measures that are specific to one."""
from collections import Counter, defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import capacity, finance, insights
from ..analytics.portfolio import Portfolio, safe_div
from ..core.security import CurrentUser, current_user, get_db
from ..core.util import clean
from ..services import decision_support as ds
from ..services import records as rec
from ..services.kpis import load_kpis
from .context import get_portfolio
from .performance import cohort_table
from .projects import summary

router = APIRouter(prefix="/departments", tags=["departments"])

# Record tabs shown for each department. The page is generated from this.
TABS = {
    "REALESTATE": ["property_opportunities"], "YOUTH": ["programs", "program_teams", "participants", "attendance", "deliverables", "surveys"], "COMMUNITY": ["community_events", "partners"], "MARKETING": ["campaigns", "marketing_posts", "marketing_metrics"],
    "ENERGY": ["research_opportunities", "partners"], "DIGITAL": ["web_pages", "content_requests"], "ADMIN": ["admin_items", "meeting_notes", "documents"],
}


def pct(a, b):
    r = safe_div(a, b)
    return None if r is None else r * 100


@router.get("")
def list_departments(db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    load = {d["department_id"]: d for d in capacity.department_load(capacity.capacity_table(pf, pf.weeks(6)))}
    out = []
    for d in db.scalars(select(m.Department).order_by(m.Department.id)):
        ps = [p for p in pf.projects if p.department_id == d.id]
        out.append({"id": d.id, "code": d.code, "name": d.name, "description": d.description, "active": sum(p.status == "Active" for p in ps), "people": load.get(d.id, {}).get("people", 0), "utilization": load.get(d.id, {}).get("utilization"),
                    "attention": sum(p.status in ("Active", "Approved", "On Hold") and insights.health(p, pf.today, pf.settings) in ("At risk", "Needs attention") for p in ps)})
    return clean(out)


@router.get("/{code}")
def workspace(code: str, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    d = db.scalar(select(m.Department).where(m.Department.code == code.upper()))
    if d is None:
        raise HTTPException(404, "Department not found.")
    projects = [p for p in pf.projects if p.department_id == d.id]
    live = [p for p in projects if p.status in ("Active", "Approved", "On Hold")]
    rows = capacity.capacity_table(pf, pf.weeks(6), d.id)
    money = finance.rollup(live) if user.sees_finance(d.id) else None
    tabs = [t for t in TABS.get(d.code, []) if t not in ("participants", "attendance", "surveys") or user.sees_participants]
    if d.code == "REALESTATE" and not user.sees_finance(d.id):
        tabs = []
    special = {"YOUTH": youth, "MARKETING": marketing, "REALESTATE": real_estate, "COMMUNITY": community, "ENERGY": energy, "DIGITAL": digital, "ADMIN": administration}.get(d.code)
    return clean({
        "department": {"id": d.id, "code": d.code, "name": d.name, "description": d.description}, "projects": [summary(p, pf) for p in live + [p for p in projects if p.status in ("Proposed", "Under Evaluation")]], "capacity": capacity.summarize(rows),
        "people": [{"employee_id": r["employee_id"], "name": r["name"], "title": r["title"], "utilization": r["utilization"]} for r in rows], "finance": money, "insights": ds.current_insights(db, user, pf, d.id)[:6], "kpis": load_kpis(db, d.id),
        "tabs": [{"key": t, "label": rec.RESOURCES[t].label} for t in tabs], "can_edit": user.can("records.write") and user.can_edit_department(d.id), "special": special(db, user, pf, d) if special else {},
    })


def youth(db, user, pf, d):
    cohorts = cohort_table(db)
    cost = {p.id: p.actual_cost for p in pf.projects if p.finance_visible}
    for c in cohorts:
        spent = cost.get(c["project_id"])
        c["cost"] = spent
        c["cost_per_participant"] = safe_div(spent, c["enrolled"]) if spent is not None else None
        c["cost_per_completion"] = safe_div(spent, c["completed"]) if spent is not None and not c["in_progress"] else None
    weekly = defaultdict(dict)
    for r in db.execute(text("SELECT * FROM analytics.v_program_attendance ORDER BY program_id, week")).mappings():
        weekly[r["program_id"]][r["week"]] = pct(r["attended"], r["recorded"])
    latest = cohorts[-1] if cohorts else None
    teams = []
    if latest:
        size = dict(db.execute(select(m.Participant.team_id, func.count()).where(m.Participant.program_id == latest["program_id"]).group_by(m.Participant.team_id)).all()) if user.sees_participants else {}
        done = defaultdict(Counter)
        for team_id, status, n in db.execute(select(m.Deliverable.team_id, m.Deliverable.status, func.count()).group_by(m.Deliverable.team_id, m.Deliverable.status)):
            done[team_id][status] = n
        money = user.sees_finance(d.id)
        for t in db.scalars(select(m.ProgramTeam).where(m.ProgramTeam.program_id == latest["program_id"]).order_by(m.ProgramTeam.name)):
            c = done[t.id]
            teams.append({"id": t.id, "name": t.name, "venture": t.venture, "members": size.get(t.id), "budget": t.budget if money else None, "spent": t.spent if money else None, "accepted": c["Accepted"], "submitted": c["Submitted"], "late": c["Late"], "total": sum(c.values()), "completed": t.project_completed})
    finding = None
    closed = [c for c in cohorts if not c["in_progress"]]
    if len(closed) >= 2 and closed[0]["attendance_rate"] and closed[-1]["attendance_rate"]:
        a, b = closed[0], closed[-1]
        if b["attendance_rate"] > a["attendance_rate"] + 3 and b["completion_rate"] < a["completion_rate"] - 3:
            finding = {"title": "Attendance is rising while completion is falling", "text": f"Attendance went from {a['attendance_rate']:.0f}% to {b['attendance_rate']:.0f}% between {a['cohort']} and {b['cohort']}. Completion went from {a['completion_rate']:.0f}% to {b['completion_rate']:.0f}%.",
                       "action": "Attendance alone does not explain completion. Ask withdrawn participants and mentors about workload and final deliverables before changing the program."}
    return {"cohorts": cohorts, "weekly_attendance": [{"program_id": c["program_id"], "cohort": c["cohort"], "weeks": [weekly[c["program_id"]].get(w) for w in range(1, 7)]} for c in cohorts], "teams": teams, "current": latest, "finding": finding}


def marketing(db, user, pf, d):
    money = user.sees_finance(d.id)
    items = list(db.scalars(select(m.Campaign).order_by(m.Campaign.start_date.desc())))
    rows, channels = [], defaultdict(lambda: Counter())
    for c in items:
        x = finance.campaign_measures(c)
        rows.append({"id": c.id, "name": c.name, "channel": c.channel, "status": c.status, "start_date": c.start_date, "end_date": c.end_date, "impressions": c.impressions, "reach": c.reach, "engagements": c.engagements, "clicks": c.clicks, "landing_visits": c.landing_visits,
                     "registrations": c.registrations, "enrollments": c.enrollments, "target_registrations": c.target_registrations, "engagement_rate": x["engagement_rate"], "click_through_rate": x["click_through_rate"], "conversion_rate": x["conversion_rate"], "target_achievement": x["target_achievement"],
                     "spend": x["spend"] if money else None, "cost_per_registration": x["cost_per_registration"] if money else None, "roas": x["roas"] if money else None, "roas_note": x["roas_note"]})
        ch = channels[c.channel]
        for k in ("impressions", "reach", "engagements", "clicks", "landing_visits", "registrations", "enrollments"):
            ch[k] += getattr(c, k)
        ch["spend"] += x["spend"]
        ch["campaigns"] += 1
    by_channel = [{"channel": k, "campaigns": v["campaigns"], "reach": v["reach"], "registrations": v["registrations"], "engagement_rate": pct(v["engagements"], v["reach"]), "click_through_rate": pct(v["clicks"], v["impressions"]), "conversion_rate": pct(v["registrations"], v["landing_visits"]),
                   "spend": v["spend"] if money else None, "cost_per_registration": safe_div(v["spend"], v["registrations"]) if money else None} for k, v in channels.items()]
    enrolling = [c for c in items if c.program_id]
    funnel = [{"stage": label, "value": sum(getattr(c, k) for c in enrolling)} for label, k in (("Impressions", "impressions"), ("Clicks", "clicks"), ("Landing visits", "landing_visits"), ("Registrations", "registrations"), ("Enrollments", "enrollments"))]
    web = defaultdict(Counter)
    for r in db.scalars(select(m.MarketingMetric).order_by(m.MarketingMetric.period)):
        web[r.period]["sessions"] += r.sessions
        web[r.period]["registrations"] += r.registrations
    posts = list(db.scalars(select(m.MarketingPost).where(m.MarketingPost.status == "Published", m.MarketingPost.publish_date > pf.today - timedelta(days=365))))
    kinds = defaultdict(Counter)
    for p in posts:
        kinds[p.content_type].update(posts=1, reach=p.reach, engagements=p.engagements)
    rates = sorted(r["engagement_rate"] for r in rows if r["engagement_rate"] is not None)
    finding = None
    if rates:
        typical = rates[len(rates) // 2]
        weak = [r for r in rows if r["status"] != "Planned" and (r["engagement_rate"] or 0) > 1.3 * typical and (r["target_achievement"] if r["target_achievement"] is not None else 100) < 50 and r["channel"] != "Email" and r["start_date"] > pf.today - timedelta(days=120)]
        if weak:
            w = max(weak, key=lambda r: r["engagement_rate"])
            finding = {"title": f"{w['name']}: strong engagement, few registrations", "text": f"{w['engagement_rate']:.1f}% of people reached engaged, against a typical {typical:.1f}%. Only {w['registrations']} registered against a target of {w['target_registrations']}.",
                       "action": f"{w['conversion_rate']:.1f}% of landing visits registered. Check the landing page and the call to action before spending more on reach."}
    upcoming = [{"id": p.id, "title": p.title, "channel": p.channel, "content_type": p.content_type, "publish_date": p.publish_date, "status": p.status} for p in db.scalars(select(m.MarketingPost).where(m.MarketingPost.publish_date >= pf.today - timedelta(days=14)).order_by(m.MarketingPost.publish_date))]
    return {"campaigns": rows, "channels": sorted(by_channel, key=lambda r: -r["registrations"]), "funnel": funnel, "website": [{"month": k, "sessions": v["sessions"], "registrations": v["registrations"], "conversion": pct(v["registrations"], v["sessions"])} for k, v in web.items()],
            "content": [{"type": k, "posts": v["posts"], "reach": v["reach"], "engagement_rate": pct(v["engagements"], v["reach"])} for k, v in sorted(kinds.items(), key=lambda kv: -(pct(kv[1]["engagements"], kv[1]["reach"]) or 0))], "calendar": upcoming, "finding": finding}


def real_estate(db, user, pf, d):
    if not user.sees_finance(d.id):
        return {"restricted": True}
    order = ["Sourced", "Screening", "Due Diligence", "Offer", "Closed", "Rejected"]
    deals = [{"id": o.id, "name": o.name, "location": o.location, "property_type": o.property_type, "stage": o.stage, "project_id": o.project_id, "acquisition_cost": o.acquisition_cost, "renovation_cost": o.renovation_cost, "annual_rent": o.annual_rent, "vacancy_rate": o.vacancy_rate,
              "annual_operating_expenses": o.annual_operating_expenses, "expected_sale_value": o.expected_sale_value, "holding_years": o.holding_years, "assumptions": o.assumptions, **finance.property_measures(o)} for o in db.scalars(select(m.PropertyOpportunity).order_by(m.PropertyOpportunity.name))]
    open_deals = [x for x in deals if x["stage"] in order[:4]]
    best = max((x for x in open_deals if x["yield_on_cost"]), key=lambda x: x["yield_on_cost"], default=None)
    return {"deals": deals, "pipeline": [{"stage": s, "count": sum(x["stage"] == s for x in deals), "value": sum(x["total_investment"] for x in deals if x["stage"] == s)} for s in order],
            "finding": {"title": f"{best['name']} has the highest yield on cost among open deals", "text": f"{best['yield_on_cost']:.1f}% yield on a total investment of ${best['total_investment']:,.0f}, with net operating income of ${best['noi']:,.0f} a year.", "action": "Check the rent and renovation assumptions first. They drive this result."} if best else None}


def community(db, user, pf, d):
    events = list(db.scalars(select(m.CommunityEvent).order_by(m.CommunityEvent.event_date)))
    held = [e for e in events if e.status == "Held"]
    year = [e for e in held if e.event_date > pf.today - timedelta(days=365)]
    quarters = defaultdict(Counter)
    for e in held:
        key = f"{e.event_date.year} Q{(e.event_date.month - 1) // 3 + 1}"
        quarters[key].update(beneficiaries=e.beneficiaries, target=e.target_beneficiaries, volunteer_hours=e.volunteer_hours, events=1)
    return {"events_held": len(year), "beneficiaries": sum(e.beneficiaries for e in year), "volunteer_hours": sum(e.volunteer_hours for e in year), "target_achievement": pct(sum(e.beneficiaries for e in year), sum(e.target_beneficiaries for e in year)),
            "quarters": [{"quarter": k, **v} for k, v in quarters.items()], "partners": dict(Counter(p.status for p in db.scalars(select(m.Partner).where(m.Partner.department_id == d.id)))),
            "upcoming": [{"id": e.id, "name": e.name, "event_date": e.event_date, "target_beneficiaries": e.target_beneficiaries} for e in events if e.status == "Planned"][:6]}


def energy(db, user, pf, d):
    rows = [{"id": o.id, "name": o.name, "technology": o.technology, "stage": o.stage, "implementation_cost": o.implementation_cost, "annual_savings": o.annual_savings, "annual_generation_kwh": o.annual_generation_kwh, "feasibility": o.feasibility, "findings": o.findings, **finance.energy_measures(o)} for o in db.scalars(select(m.ResearchOpportunity))]
    rows.sort(key=lambda r: r["payback_years"] if r["payback_years"] is not None else 999)
    known = [r for r in rows if r["payback_years"] is not None and r["stage"] != "Not pursued"]
    best = known[0] if known else None
    return {"opportunities": rows, "finding": {"title": f"{best['name']} pays back fastest", "text": f"Estimated payback of {best['payback_years']:.1f} years on ${best['implementation_cost']:,.0f}.", "action": "Simple payback ignores maintenance and price changes. Confirm both before committing."} if best else None}


def digital(db, user, pf, d):
    pages = list(db.scalars(select(m.WebPage).order_by(m.WebPage.title)))
    rows = [{"id": p.id, "title": p.title, "path": p.path, "last_reviewed": p.last_reviewed, "days_overdue": (pf.today - p.last_reviewed).days - p.review_every_days if p.last_reviewed else None, "broken_links": p.broken_links, "monthly_views": p.monthly_views, "load_seconds": p.load_seconds, "has_owner": p.owner_id is not None} for p in pages]
    stale = [r for r in rows if r["days_overdue"] is None or r["days_overdue"] > 0]
    requests = list(db.scalars(select(m.ContentRequest)))
    turn = [(r.completed_on - r.requested_on).days for r in requests if r.completed_on]
    return {"pages": sorted(rows, key=lambda r: -(r["days_overdue"] if r["days_overdue"] is not None else 9999)), "total": len(pages), "overdue": len(stale), "broken_links": sum(p.broken_links for p in pages), "without_owner": sum(p.owner_id is None for p in pages), "slow_pages": sum((p.load_seconds or 0) > 3 for p in pages),
            "open_requests": sum(r.status in ("Open", "In Progress") for r in requests), "average_turnaround_days": safe_div(sum(turn), len(turn)), "current_share": pct(len(pages) - len(stale), len(pages))}


def administration(db, user, pf, d):
    items = [{"id": a.id, "title": a.title, "type": a.item_type, "due_date": a.due_date, "recurrence": a.recurrence, "status": a.status, "overdue": a.status != "Done" and a.due_date is not None and a.due_date < pf.today} for a in db.scalars(select(m.AdminItem).order_by(m.AdminItem.due_date.nulls_last()))]
    actions = db.scalar(select(func.count(m.Task.id)).where(m.Task.meeting_id.is_not(None), m.Task.status != "Done"))
    return {"items": items, "open": sum(i["status"] != "Done" for i in items), "overdue": sum(i["overdue"] for i in items), "due_soon": sum(i["status"] != "Done" and i["due_date"] is not None and 0 <= (i["due_date"] - pf.today).days <= 14 for i in items), "open_actions": actions}
