"""Three saved scenarios that answer the question in the product brief: what if MORE launched another six-week cohort?"""
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from .. import models as m
from ..core.db import DbContext, scoped_session
from ..services.automation import run_workspace
from ..services.decision_support import run_scenario
from ..services.portfolio_loader import load_portfolio, load_weights

SCORES = {"strategic_alignment": 5, "expected_impact": 5, "financial_feasibility": 3, "resource_availability": 2, "implementation_feasibility": 5, "time_sensitivity": 4}


def seed_scenarios(db, org) -> None:
    db.commit()
    ctx = DbContext(org.id, org.data_origin, 0, None, "all", False, "analyst")
    with scoped_session(ctx) as s:
        pf, weights = load_portfolio(s, org.as_of_date), load_weights(s)
        weeks = pf.weeks()
        analyst = s.scalar(select(m.Employee.name).where(m.Employee.name == "Marcus Bell"))
        youth = s.scalar(select(m.Department).where(m.Department.code == "YOUTH"))

        def program(start: int) -> dict:
            return {"kind": "add_project", "params": {"name": "Youth Entrepreneurship Program, Cohort 6", "department_id": youth.id, "department": youth.name, "start_date": weeks[start].isoformat(), "target_date": (weeks[start] + timedelta(weeks=6, days=-3)).isoformat(), "estimated_hours": 340 if analyst else 250, "cost": 21500,
                                                      "skills": {"Program Facilitation": 0.75, "Event Coordination": 0.15, "Project Management": 0.1}, "scores": SCORES}}

        hire = {"kind": "add_employee", "params": {"name": "Part-time facilitator", "title": "Program Facilitator", "department_id": youth.id, "department": youth.name, "employment_type": "Contractor", "weekly_hours": 20, "hourly_cost": 38, "skills": ["Program Facilitation", "Event Coordination"], "start_date": weeks[1].isoformat()}}
        for name, text, items in [
            ("Scenario A: launch Cohort 6 now", "Start a second six-week cohort next week, alongside Cohort 5 and all current commitments.", [program(1)]),
            ("Scenario B: launch now with a part-time facilitator", "The same start date, plus a contractor for 20 hours a week.", [program(1), hire]),
            ("Scenario C: launch after Cohort 5 ends", "Keep the current team and start five weeks from now.", [program(5)]),
        ]:
            row = m.Scenario(name=name, description=text, created_by=analyst or "Eleanor Whitfield", settings={"baseline": run_scenario(pf, [], weights)}, results=run_scenario(pf, items, weights), calculated_at=datetime.now(UTC))
            s.add(row)
            s.flush()
            s.add_all(m.ScenarioAssumption(scenario_id=row.id, position=i, kind=a["kind"], params=a["params"]) for i, a in enumerate(items))
        s.commit()
    run_workspace(org.id, org.data_origin, org.as_of_date)
