"""Calculations, checked against figures worked out by hand."""
from datetime import date, timedelta

import pytest

from app.analytics import capacity, finance, forecasting, optimizer, scenarios
from app.analytics import prioritization as pz
from app.analytics.insights import health
from app.analytics.portfolio import DEFAULT_SETTINGS, Assignment, Leave, Person, PlannedTask, Portfolio, ProjectFacts, safe_div, week_share, workdays
from app.core.util import find_cycle

MON = date(2026, 6, 15)


def person(i, hours=40, skills=("Build",), **kw):
    return Person(id=i, name=f"P{i}", title="", department_id=1, department="D", weekly_hours=hours, skills=dict.fromkeys(skills, 3), **kw)


def project(i, score=50.0, hours=130, cost=1000.0, status="Under Evaluation", skills=None, weeks=13, **kw):
    return ProjectFacts(id=i, code=f"X{i}", name=f"Project {i}", department_id=1, department="D", status=status, start=MON, target=MON + timedelta(weeks=weeks, days=-3), estimated_hours=hours, remaining_cost=cost, score=score, skills=skills or {"Build": 1.0}, **kw)


def portfolio(projects, people, assignments=(), tasks=()):
    return Portfolio(MON, list(projects), list(people), list(assignments), list(tasks))


# ---- helpers
def test_safe_division_reports_missing_instead_of_zero():
    assert safe_div(5, 0) is None and safe_div(None, 2) is None and safe_div(0, 5) == 0


def test_workdays_and_week_share():
    assert workdays(MON, MON + timedelta(days=6)) == 5
    assert workdays(MON, MON - timedelta(days=1)) == 0
    assert week_share(MON, MON + timedelta(days=3), None) == pytest.approx(0.4)


# ---- scoring
W = {"a": 0.6, "b": 0.4}


def test_priority_score_formula_and_bounds():
    assert pz.priority_score({"a": 5, "b": 5}, W) == 100
    assert pz.priority_score({"a": 1, "b": 1}, W) == 0
    assert pz.priority_score({"a": 3, "b": 5}, W) == pytest.approx(70)


def test_missing_score_is_not_filled_in():
    assert pz.priority_score({"a": 5}, W) is None
    assert pz.classify(None, {}) is None


@pytest.mark.parametrize("weights", [{"a": 0.5, "b": 0.4}, {"a": 1.2, "b": -0.2}, {}])
def test_invalid_weights_rejected(weights):
    with pytest.raises(pz.WeightError):
        pz.check_weights(weights)


def test_comparison_explains_the_difference():
    r = pz.compare({"name": "One", "scores": {"a": 5, "b": 2}}, {"name": "Two", "scores": {"a": 3, "b": 4}}, W, {"a": "Impact", "b": "Cost"})
    assert r["difference"] == pytest.approx(10)
    assert sum(d["points"] for d in r["drivers"]) == pytest.approx(r["difference"])
    assert r["explanation"].startswith("One ranks higher by 10.0 points")


def test_sensitivity_is_reproducible():
    items = [{"id": i, "name": str(i), "scores": {"a": 1 + i % 5, "b": 5 - i % 4}} for i in range(8)]
    assert pz.sensitivity(items, W) == pz.sensitivity(items, W)
    assert pz.sensitivity(items[:1], W)["note"]


# ---- capacity
def test_capacity_formulas():
    r = capacity.measure(40, 50)
    assert (r["utilization"], r["remaining"], r["overallocated"]) == (125, -10, 10)
    assert capacity.measure(0, 10)["utilization"] is None


def test_leave_reduces_capacity():
    p = person(1, leave=[Leave(MON, MON + timedelta(days=1), 40)])
    assert p.available(MON) == pytest.approx(24)


def test_task_hours_inside_an_assignment_are_not_counted_twice():
    p = project(1, status="Active")
    a = Assignment(1, 1, 10, MON, MON + timedelta(weeks=4))
    small = PlannedTask(1, 1, 1, "t", 6, MON, MON + timedelta(days=4))
    large = PlannedTask(2, 1, 1, "t", 25, MON, MON + timedelta(days=4))
    weeks = [MON]
    assert capacity.capacity_table(portfolio([p], [person(1)], [a], [small]), weeks)[0]["allocated"] == 10
    assert capacity.capacity_table(portfolio([p], [person(1)], [a], [large]), weeks)[0]["allocated"] == 25


def test_proposals_do_not_use_capacity():
    a = Assignment(1, 1, 10, MON, MON + timedelta(weeks=4))
    assert capacity.capacity_table(portfolio([project(1, status="Proposed")], [person(1)], [a]), [MON])[0]["allocated"] == 0


# ---- finance
def test_roi_only_where_revenue_is_expected():
    social = project(1, actual_cost=500, approved_budget=1000, eac=1100)
    assert finance.project_measures(social)["roi_percent"] is None
    assert finance.project_measures(social)["forecast_overrun"] == 100
    paid = project(2, actual_cost=1000, approved_budget=1000, revenue=1500, revenue_expected=True)
    assert finance.project_measures(paid)["roi_percent"] == 50


def test_zero_and_missing_budgets():
    assert finance.project_measures(project(1, approved_budget=0.0, actual_cost=10))["budget_utilization"] is None
    empty = finance.rollup([])
    assert empty["approved_budget"] is None and empty["budget_utilization"] is None
    assert finance.waterfall(empty) == []


def test_waterfall_balances():
    p = project(1, actual_cost=400, committed_cost=100, approved_budget=1000.0, eac=900)
    steps = finance.waterfall(finance.rollup([p]))
    assert sum(s["value"] for s in steps[:-1]) == pytest.approx(steps[-1]["value"]) == pytest.approx(100)


class Deal:
    acquisition_cost, renovation_cost, annual_rent, vacancy_rate, annual_operating_expenses = 200_000, 50_000, 30_000, 0.1, 7_000
    expected_sale_value, holding_years = 300_000, 5


def test_property_measures():
    r = finance.property_measures(Deal)
    assert r["noi"] == pytest.approx(20_000)
    assert r["cap_rate"] == pytest.approx(10)
    assert r["yield_on_cost"] == pytest.approx(8)
    assert r["total_roi"] == pytest.approx(60)


# ---- optimization
def test_optimizer_respects_budget():
    pf = portfolio([project(1, 90, cost=700), project(2, 60, cost=600), project(3, 50, cost=300)], [person(1, 400)])
    r = optimizer.optimize(pf, optimizer.Rules(budget=1000))
    assert {p["project_id"] for p in r["selected"]} == {1, 3}
    assert r["totals"]["forward_cost"] <= 1000


def test_optimizer_respects_weekly_capacity_and_skills():
    pf = portfolio([project(1, 80, hours=390), project(2, 70, hours=390), project(3, 99, skills={"Fly": 1.0})], [person(1, 40)])
    r = optimizer.optimize(pf, optimizer.Rules())
    assert [p["project_id"] for p in r["selected"]] == [1]
    assert all(p["used"] <= p["available"] + 0.01 for p in r["people"])
    reasons = {p["project_id"]: p["reason"] for p in r["deferred"]}
    assert "Project 1" in reasons[2] and "Fly" in reasons[3]


def test_optimizer_dependencies_and_mandatory():
    pf = portfolio([project(1, 90, cost=10, depends_on=[2]), project(2, 10, cost=10)], [person(1, 400)])
    assert len(optimizer.optimize(pf, optimizer.Rules())["selected"]) == 2
    assert optimizer.optimize(pf, optimizer.Rules(excluded={2}))["selected"] == []
    low = portfolio([project(1, 5, cost=900), project(2, 90, cost=900)], [person(1, 400)])
    r = optimizer.optimize(low, optimizer.Rules(budget=1000, mandatory={1}, min_score=40))
    assert [p["project_id"] for p in r["selected"]] == [1]


def test_infeasible_plan_is_explained():
    pf = portfolio([project(1, 80, hours=1300, status="Active"), project(2, 80, hours=50)], [person(1, 40)])
    r = optimizer.optimize(pf, optimizer.Rules())
    assert r["status"] == "infeasible"
    assert "Build" in r["shortages"][0]


def test_unscored_and_unknown_work_is_skipped_with_a_reason():
    pf = portfolio([project(1, None), project(2, 50, hours=None), project(3, 50, cost=None)], [person(1)])
    r = optimizer.optimize(pf, optimizer.Rules())
    assert len(r["skipped"]) == 3 and not r["selected"]


def test_empty_portfolio():
    assert optimizer.optimize(portfolio([], [person(1)]), optimizer.Rules())["status"] == "optimal"


# ---- scenarios
def test_scenario_changes_a_copy_only():
    pf = portfolio([project(1, status="Active")], [person(1)])
    changed, _, _ = scenarios.apply(pf, optimizer.Rules(budget=100), [{"kind": "pause_project", "params": {"project_id": 1}}, {"kind": "budget_change", "params": {"amount": 50}}], {})
    assert changed.projects[0].status == "On Hold" and pf.projects[0].status == "Active"


def test_hire_resolves_a_shortage_and_costs_money():
    pf = portfolio([project(1, status="Active", hours=780)], [person(1, 40)])
    rules = optimizer.Rules(budget=50_000)
    assert not scenarios.evaluate(pf, rules)["feasible"]
    hire = [{"kind": "add_employee", "params": {"weekly_hours": 30, "skills": ["Build"], "hourly_cost": 10}}]
    changed, new_rules, cost = scenarios.apply(pf, rules, hire, {})
    assert scenarios.evaluate(changed, new_rules, cost)["feasible"]
    assert cost == pytest.approx(30 * 13 * 10) and new_rules.budget == pytest.approx(50_000 - cost)


# ---- forecasting
def test_forecast_needs_history_and_reports_baseline():
    assert not forecasting.forecast_series([1, 2, 3])["available"]
    r = forecasting.forecast_series([100 + 10 * i for i in range(20)])
    assert r["method"] == "Twelve-month trend" and r["mae"][r["method"]] <= r["baseline_mae"]
    assert all(p["low"] <= p["value"] <= p["high"] for p in r["points"])


def test_project_delay_model_is_switched_off():
    assert forecasting.project_delay_gate(20)["available"] is False


def test_cycle_detection():
    assert find_cycle([(1, 2), (2, 3)], (3, 1))
    assert not find_cycle([(1, 2), (2, 3)], (1, 3))


def test_demonstration_starts_on_a_working_day():
    from app.seed.generator import working_day

    assert [working_day(date(2026, 12, d)) for d in (24, 25, 26, 27, 28)] == [date(2026, 12, d) for d in (24, 25, 25, 25, 28)]


def test_a_paused_project_is_never_on_track():
    quiet, late = project(1, status="On Hold", owner_id=1, success_metrics="x"), project(2, status="On Hold", owner_id=1, success_metrics="x", tasks_overdue=6)
    assert health(quiet, MON, DEFAULT_SETTINGS) == "On Hold"
    assert health(late, MON, DEFAULT_SETTINGS) == "Needs attention"
