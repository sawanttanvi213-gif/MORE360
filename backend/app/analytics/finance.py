"""Financial measures. Anything that cannot be computed is None and says why, never zero."""
from .portfolio import ProjectFacts, safe_div


def project_measures(p: ProjectFacts, labor_cost: float | None = None) -> dict:
    budget, eac = p.approved_budget, p.eac
    used = safe_div(p.actual_cost, budget)
    roi, roi_note = None, "Not applicable: no financial return is expected from this project. Use cost-effectiveness instead."
    if p.revenue_expected:
        if p.revenue is None:
            roi_note = "Not available: no revenue has been recorded yet."
        elif not p.actual_cost:
            roi_note = "Not available: no expenditure has been recorded yet."
        else:
            roi, roi_note = (p.revenue - p.actual_cost) / p.actual_cost * 100, "Recorded revenue less recorded expenditure. Excludes internal labor."
    return {
        "approved_budget": budget,
        "requested_budget": p.requested_budget,
        "actual_cost": p.actual_cost,
        "committed_cost": p.committed_cost,
        "remaining_cost": p.remaining_cost,
        "remaining_budget": None if budget is None else budget - p.actual_cost,
        "budget_utilization": None if used is None else used * 100,
        "estimate_at_completion": eac,
        "variance": None if budget is None or eac is None else budget - eac,
        "forecast_overrun": None if budget is None or eac is None else max(eac - budget, 0),
        "overrun_percent": None if eac is None or not budget else max(eac - budget, 0) / budget * 100,
        "revenue": p.revenue,
        "revenue_expected": p.revenue_expected,
        "roi_percent": roi,
        "roi_note": roi_note,
        "labor_cost": labor_cost,
    }


def rollup(projects: list[ProjectFacts]) -> dict:
    """Totals. Projects without an approved budget are counted separately instead of being treated as zero."""
    funded = [p for p in projects if p.approved_budget is not None]
    budget = sum(p.approved_budget for p in funded)
    actual = sum(p.actual_cost for p in funded)
    with_eac = [p for p in funded if p.eac is not None]
    used = safe_div(actual, budget)
    return {
        "projects": len(projects),
        "funded_projects": len(funded),
        "unfunded_projects": len(projects) - len(funded),
        "unfunded_actual": sum(p.actual_cost for p in projects if p.approved_budget is None),
        "approved_budget": budget if funded else None,
        "actual_cost": actual,
        "committed_cost": sum(p.committed_cost for p in funded),
        "remaining_budget": budget - actual if funded else None,
        "budget_utilization": None if used is None else used * 100,
        "estimate_at_completion": sum(p.eac for p in with_eac) if with_eac else None,
        "missing_forecast": len(funded) - len(with_eac),
        "forecast_overrun": sum(max(p.eac - p.approved_budget, 0) for p in with_eac),
        "variance": sum(p.approved_budget - p.eac for p in with_eac) if with_eac else None,
    }


def waterfall(total: dict) -> list[dict]:
    """Approved budget down to the forecast position at completion."""
    if total["approved_budget"] is None or total["estimate_at_completion"] is None:
        return []
    to_go = total["estimate_at_completion"] - total["actual_cost"] - total["committed_cost"]
    return [
        {"name": "Approved budget", "value": total["approved_budget"], "kind": "total"},
        {"name": "Spent", "value": -total["actual_cost"], "kind": "change"},
        {"name": "Committed", "value": -total["committed_cost"], "kind": "change"},
        {"name": "Still to spend", "value": -to_go, "kind": "change"},
        {"name": "Forecast balance", "value": total["approved_budget"] - total["estimate_at_completion"], "kind": "total"},
    ]


# ---- department measures
def property_measures(o) -> dict:
    invested = o.acquisition_cost + o.renovation_cost
    effective = o.annual_rent * (1 - o.vacancy_rate)
    noi = effective - o.annual_operating_expenses
    cap = safe_div(noi, o.acquisition_cost)
    coc = safe_div(noi, invested)
    gain = noi * o.holding_years + ((o.expected_sale_value - invested) if o.expected_sale_value is not None else 0)
    roi = safe_div(gain, invested)
    return {
        "total_investment": invested, "effective_rent": effective, "noi": noi,
        "cap_rate": None if cap is None else cap * 100, "yield_on_cost": None if coc is None else coc * 100,
        "total_roi": None if roi is None or o.expected_sale_value is None else roi * 100,
        "annualized_roi": None if roi is None or o.expected_sale_value is None or o.holding_years <= 0 or roi <= -1
        else ((1 + roi) ** (1 / o.holding_years) - 1) * 100,
    }


def energy_measures(o) -> dict:
    payback = safe_div(o.implementation_cost, o.annual_savings)
    return {"payback_years": payback, "cost_per_kwh_year": safe_div(o.implementation_cost, o.annual_generation_kwh)}


def campaign_measures(c) -> dict:
    spend = c.ad_spend + c.other_spend
    roas, note = None, "Needs both attributed revenue and paid advertising spend."
    if c.attributed_revenue is not None and c.ad_spend > 0:
        roas, note = c.attributed_revenue / c.ad_spend, "Attributed revenue divided by paid advertising spend."

    def pct(a, b):
        r = safe_div(a, b)
        return None if r is None else r * 100

    return {
        "spend": spend, "engagement_rate": pct(c.engagements, c.reach), "click_through_rate": pct(c.clicks, c.impressions),
        "conversion_rate": pct(c.registrations, c.landing_visits), "cost_per_registration": safe_div(spend, c.registrations),
        "target_achievement": pct(c.registrations, c.target_registrations), "roas": roas, "roas_note": note,
    }
