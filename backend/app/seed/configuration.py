"""Settings every workspace starts with. No business records."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analytics.portfolio import DEFAULT_SETTINGS
from ..core.permissions import ROLES
from ..models import AutomationRule, Department, EvaluationCriterion, Organization, OrgSetting, Role

DEPARTMENTS = [
    ("REALESTATE", "Real Estate", "Property, renovation and rental income"),
    ("YOUTH", "Youth Entrepreneurship", "Programs for young entrepreneurs"),
    ("COMMUNITY", "Community Development", "Events, volunteers and partners"),
    ("MARKETING", "Marketing & MOREtv", "Campaigns, video and audience growth"),
    ("ENERGY", "Green Energy", "Energy research and partnerships"),
    ("DIGITAL", "Website & Digital Management", "Website content and digital tools"),
    ("ADMIN", "Administration & Business Operations", "Records, meetings and requests"),
]

FOCUS = ("YOUTH", "MARKETING")  # MOREtv is part of Marketing. New workspaces hold only these unless every department is asked for.

CRITERIA = [
    ("strategic_alignment", "Strategic Alignment", 0.25, ["No link to a strategic objective", "Indirect link to one objective", "Supports one objective", "Directly advances one priority objective", "Directly advances two or more priority objectives"]),
    ("expected_impact", "Expected Business or Community Impact", 0.25, ["No measurable benefit identified", "Small benefit to a few people or one team", "Clear benefit with a defined measure", "Large benefit with a baseline and target", "Major, lasting benefit supported by evidence"]),
    ("financial_feasibility", "Financial Feasibility", 0.15, ["No funding identified", "Under half of the cost is funded", "Most of the cost is funded", "Fully funded with normal risk", "Fully funded and expected to pay for itself"]),
    ("resource_availability", "Resource Availability", 0.15, ["Key skills are missing", "Key people are fully booked", "People available with some rescheduling", "People available with little change", "A ready team has time now"]),
    ("implementation_feasibility", "Implementation Feasibility", 0.10, ["Approach unproven, major obstacles", "Significant unknowns", "Workable plan with known risks", "Clear plan, low risk", "Done before with the same approach"]),
    ("time_sensitivity", "Time Sensitivity", 0.10, ["No deadline or cost of waiting", "Can wait a year", "Best done within six months", "Best done this quarter", "Opportunity is lost unless started now"]),
]

RULES = [
    ("upcoming_deadlines", "Upcoming deadlines", "Tell assignees about open tasks due soon.", 3, "days ahead"),
    ("overdue_tasks", "Overdue tasks", "Tell assignees and project owners about overdue tasks.", 1, "days overdue"),
    ("inactive_projects", "Projects without updates", "Tell owners when an active project has no update.", 14, "days without update"),
    ("budget_threshold", "Budget threshold", "Tell leadership when a project has used this share of its budget.", 85, "% of budget"),
    ("overallocation", "Resource overallocation", "Tell managers when someone is booked beyond this share of available hours.", 100, "% of available hours"),
    ("missing_reports", "Missing weekly report", "Remind leadership when no executive briefing was generated.", 7, "days since last briefing"),
    ("recurring_items", "Recurring responsibilities", "Remind owners about administrative items due soon.", 5, "days ahead"),
    ("weekly_summary", "Weekly executive summary", "Post a summary of priorities for leadership once a week.", None, ""),
]


def ensure_roles(db: Session) -> None:
    for key, spec in ROLES.items():
        db.merge(Role(key=key, name=spec["name"], permissions=sorted(spec["permissions"])))
    db.flush()


def add_missing_departments(db: Session, org: Organization) -> None:
    have = set(db.scalars(select(Department.code).where(Department.org_id == org.id)))
    db.add_all(Department(code=code, name=name, description=text, org_id=org.id, data_origin=org.data_origin) for code, name, text in DEPARTMENTS if code not in have)


def configure_workspace(db: Session, org: Organization, forward_budget: float | None = None, codes: tuple[str, ...] = ()) -> dict[str, Department]:
    """All departments, or only those in `codes`."""
    base = {"org_id": org.id, "data_origin": org.data_origin}
    departments = {code: Department(code=code, name=name, description=text, **base) for code, name, text in DEPARTMENTS if not codes or code in codes}
    db.add_all(departments.values())
    db.add_all(EvaluationCriterion(key=k, name=n, weight=w, rubric={str(i + 1): t for i, t in enumerate(r)}, position=pos, **base)
               for pos, (k, n, w, r) in enumerate(CRITERIA))
    db.add_all(AutomationRule(key=k, name=n, description=d, threshold=t, threshold_label=label, **base) for k, n, d, t, label in RULES)
    db.add(OrgSetting(key="analysis", value=DEFAULT_SETTINGS | {"forward_budget": forward_budget}, **base))
    db.flush()
    return departments
