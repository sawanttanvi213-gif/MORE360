"""Portfolio optimization as a mixed-integer linear program, solved with SciPy's HiGHS interface.

Decision variables
  x[j]        1 if project j is in the portfolio, otherwise 0
  a[j,s,e,w]  hours of skill s that person e gives project j in week w
  u[j,s,b]    hours that cannot be staffed in period b (only when shortages are allowed)
  b           money above the budget (only when shortages are allowed)

Maximize  SUM priority score[j] x[j]
Subject to
  staffing      SUM_e SUM_(w in b) a[j,s,e,w] = need[j,s,b] x[j]   every project, skill and four-week period
  capacity      SUM_(j,s) a[j,s,e,w] <= available[e,w]              every person and week
  budget        SUM forward cost[j] x[j] <= budget
  dependencies  x[j] <= x[k] when j depends on unfinished project k
  commitments   x[j] = 1 for mandatory and locked projects; x[j] = 0 for excluded ones

Deadlines enter through need[j,s]: remaining hours divided by the weeks left to the target date.
Work must balance within each four-week period, so a week of leave can be made up but not ignored.
"""
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

from .portfolio import CANDIDATES, Portfolio, ProjectFacts, week_share

ANY_SKILL = "General capacity"
EPS = 0.05
PERIOD_WEEKS = 4


@dataclass
class Rules:
    budget: float | None = None
    keep_active: bool = True
    min_score: float = 0
    mandatory: set[int] = field(default_factory=set)
    excluded: set[int] = field(default_factory=set)
    capacity_percent: float = 100  # share of each person's time that may be planned


@dataclass
class Demand:
    project: ProjectFacts
    needs: dict[str, float]
    share: np.ndarray  # share of each week the project runs
    cost: float
    issues: list[str]


@dataclass
class Solution:
    status: str  # optimal | infeasible | error
    chosen: set[int] = field(default_factory=set)
    staffing: list[dict] = field(default_factory=list)
    unmet: list[dict] = field(default_factory=list)
    over_budget: float = 0


class PortfolioModel:
    def __init__(self, pf: Portfolio, weeks: list[date], rules: Rules, candidates: list[ProjectFacts] | None = None):
        self.pf, self.weeks, self.rules = pf, weeks, rules
        self.capacity = np.array([[p.available(w) * rules.capacity_percent / 100 for w in weeks] for p in pf.people]).reshape(len(pf.people), len(weeks))
        pool = candidates if candidates is not None else [p for p in pf.projects if p.status in CANDIDATES]
        self.demands, self.skipped = [], []
        for p in pool:
            d = self._demand(p)
            if isinstance(d, str):
                self.skipped.append({"project_id": p.id, "code": p.code, "name": p.name, "status": p.status, "reason": d})
            else:
                self.demands.append(d)
        self.index = {d.project.id: i for i, d in enumerate(self.demands)}

    def _demand(self, p: ProjectFacts) -> Demand | str:
        window = p.window(self.pf.today)
        if window is None:
            return "No start or target date, so its workload cannot be placed on the calendar."
        issues = []
        need = p.weekly_need(self.pf.today)
        if need is None:
            assigned = [a.weekly_hours for a in self.pf.assignments if a.project_id == p.id and a.end >= self.pf.today]
            if not assigned:
                return "No effort estimate and no assignments, so its workload is unknown."
            need = sum(assigned)
            issues.append("Effort estimate missing. Current assignment hours were used.")
        if p.score is None:
            if not p.is_committed and p.id not in self.rules.mandatory and not p.must_include:
                return "Not fully evaluated, so it has no priority score."
            issues.append("No priority score. It adds nothing to portfolio value.")
        cost = p.forward_cost
        if cost is None:
            if not p.is_committed:
                return "No cost estimate, so it cannot be checked against the budget."
            issues.append("Cost to finish is unknown and counted as zero.")
            cost = 0.0
        total = sum(p.skills.values())
        if total:
            needs = {s: need * share / total for s, share in p.skills.items()}
        else:
            needs = {ANY_SKILL: need}
            issues.append("Required skills not recorded. Anyone is assumed able to do the work.")
        share = np.array([week_share(w, *window) for w in self.weeks])
        return Demand(p, needs, share, cost, issues)

    # ------------------------------------------------------------------ building blocks
    def locked(self) -> set[int]:
        out = set()
        for d in self.demands:
            p = d.project
            if p.id in self.rules.excluded:
                continue
            if p.mandatory or p.must_include or p.id in self.rules.mandatory or (self.rules.keep_active and p.status == "Active"):
                out.add(p.id)
        return out

    def blocked(self) -> dict[int, str]:
        """Projects that may not be chosen, whatever the capacity."""
        out = {}
        locked = self.locked()
        unfinished = {p.id: p for p in self.pf.projects if p.status != "Completed"}
        for d in self.demands:
            p = d.project
            if p.id in self.rules.excluded:
                out[p.id] = "Excluded by the settings of this run."
            elif p.id in locked:
                continue
            elif p.score is not None and p.score < self.rules.min_score:
                out[p.id] = f"Priority score {p.score:.0f} is below the minimum of {self.rules.min_score:.0f}."
            else:
                gone = [unfinished[k] for k in p.depends_on if k in unfinished and k not in self.index]
                if gone:
                    out[p.id] = f"Depends on {gone[0].name}, which is {gone[0].status.lower()} and not in this plan."
        return out

    def _matrices(self, elastic: bool):
        """Variables in order: projects, staffing hours, then shortages and overspend when `elastic`."""
        nx, people = len(self.demands), self.pf.people
        periods = [range(i, min(i + PERIOD_WEEKS, len(self.weeks))) for i in range(0, len(self.weeks), PERIOD_WEEKS)]
        pairs, needs = [], []  # pairs: (j, need row, person, week); needs: (j, skill, hours, weeks running, period)
        for j, d in enumerate(self.demands):
            for skill, weekly in d.needs.items():
                able = [e for e, person in enumerate(people) if skill == ANY_SKILL or skill in person.skills]
                for p_no, period in enumerate(periods):
                    running = float(sum(d.share[w] for w in period))
                    if weekly <= 0 or running <= 0:
                        continue
                    row = len(needs)
                    needs.append((j, skill, weekly * running, running, p_no))
                    pairs += [(j, row, e, w) for e in able for w in period if d.share[w] > 0 and self.capacity[e, w] > 0]
        na = len(pairs)
        nu = len(needs) if elastic else 0
        n = nx + na + nu + (1 if elastic else 0)
        r, c, v = [], [], []
        for row, (j, _s, hours, *_rest) in enumerate(needs):
            r.append(row); c.append(j); v.append(-hours)
            if elastic:
                r.append(row); c.append(nx + na + row); v.append(1.0)
        for k, (_j, row, _e, _w) in enumerate(pairs):
            r.append(row); c.append(nx + k); v.append(1.0)
        a_eq = coo_matrix((v, (r, c)), shape=(len(needs), n)).tocsr()

        r, c, v, ub, labels, row = [], [], [], [], [], 0
        cells: dict[tuple[int, int], list[int]] = {}
        for k, (_j, _row, e, w) in enumerate(pairs):
            cells.setdefault((e, w), []).append(k)
        for (e, w), used in cells.items():
            r += [row] * len(used); c += [nx + k for k in used]; v += [1.0] * len(used)
            ub.append(self.capacity[e, w]); labels.append(("capacity", e, w)); row += 1
        if self.rules.budget is not None:
            r += [row] * nx; c += list(range(nx)); v += [d.cost for d in self.demands]
            if elastic:
                r.append(row); c.append(n - 1); v.append(-1.0)
            ub.append(self.rules.budget); labels.append(("budget", None, None)); row += 1
        for j, d in enumerate(self.demands):
            for k in d.project.depends_on:
                if k in self.index:
                    r += [row, row]; c += [j, self.index[k]]; v += [1.0, -1.0]
                    ub.append(0.0); labels.append(("dependency", j, self.index[k])); row += 1
        a_ub = coo_matrix((v, (r, c)), shape=(row, n)).tocsr()
        return nx, na, n, pairs, needs, a_eq, a_ub, np.array(ub, dtype=float), labels

    def _bounds(self, nx: int, n: int, fixed: dict[int, int]):
        lo, hi = np.zeros(n), np.full(n, np.inf)
        hi[:nx] = 1
        for pid, value in fixed.items():
            j = self.index[pid]
            lo[j] = hi[j] = value
        return lo, hi

    def solve(self, fixed: dict[int, int], elastic: bool = False) -> Solution:
        """`fixed` pins projects in (1) or out (0). With `elastic`, shortages are allowed and minimized first."""
        if not self.demands:
            return Solution("optimal")
        nx, na, n, pairs, needs, a_eq, a_ub, ub, _ = self._matrices(elastic)
        cost = np.zeros(n)
        for j, d in enumerate(self.demands):
            # The tiny cost term only breaks ties in favour of the cheaper portfolio.
            cost[j] = -(d.project.score or 0) + d.cost * 1e-7
        if elastic:
            for row, (j, *_rest) in enumerate(needs):
                # Missing hours hurt more on high-priority projects, so those are staffed first.
                cost[nx + na + row] = 1000 * (1 + (self.demands[j].project.score or 0) / 100)
            cost[n - 1] = 10
        lo, hi = self._bounds(nx, n, fixed)
        constraints = [LinearConstraint(a_ub, -np.inf, ub)]
        if needs:
            constraints.append(LinearConstraint(a_eq, 0, 0))
        res = milp(cost, integrality=np.r_[np.ones(nx), np.zeros(n - nx)], bounds=Bounds(lo, hi), constraints=constraints,
                   options={"time_limit": 15, "mip_rel_gap": 1e-4})
        if res.x is None:
            return Solution("infeasible" if res.status == 2 else "error")
        x = res.x
        chosen = {d.project.id for j, d in enumerate(self.demands) if x[j] > 0.5}
        hours: dict[tuple[int, int, str], float] = {}
        for k, (j, row, e, _w) in enumerate(pairs):
            if x[nx + k] > EPS / 10 and x[j] > 0.5:
                key = (j, e, needs[row][1])
                hours[key] = hours.get(key, 0) + float(x[nx + k])
        staffing = [
            {"project_id": self.demands[j].project.id, "employee_id": self.pf.people[e].id, "skill": skill, "hours": h, "weekly_hours": h / float(self.demands[j].share.sum())}
            for (j, e, skill), h in hours.items() if h > EPS
        ]
        unmet = []
        if elastic:
            for row, (j, skill, _hours, running, period) in enumerate(needs):
                short = float(x[nx + na + row])
                if short > EPS and x[j] > 0.5:
                    unmet.append({"project_id": self.demands[j].project.id, "skill": skill, "hours": short, "weekly_hours": short / running, "period": period})
        return Solution("optimal", chosen, staffing, unmet, float(x[n - 1]) if elastic else 0)

    # ------------------------------------------------------------------ explanation
    def binding(self, fixed: dict[int, int]) -> list[dict]:
        """Constraints that limit value, from the dual prices of the linear relaxation."""
        if not self.demands:
            return []
        nx, _na, n, _pairs, needs, a_eq, a_ub, ub, labels = self._matrices(False)
        cost = np.zeros(n)
        cost[:nx] = [-(d.project.score or 0) for d in self.demands]
        lo, hi = self._bounds(nx, n, fixed)
        res = linprog(cost, A_ub=a_ub, b_ub=ub, A_eq=a_eq if needs else None, b_eq=np.zeros(len(needs)) if needs else None,
                      bounds=np.c_[lo, hi], method="highs")
        if res.status != 0:
            return []
        out, people = [], {}
        for (kind, i, w), price in zip(labels, -res.ineqlin.marginals, strict=True):
            if price <= 1e-6:
                continue
            if kind == "budget":
                out.append({"kind": "Budget", "name": "Available budget", "detail": f"Each extra $1,000 could add up to {price * 1000:.2f} priority points.", "price": price * 1000})
            elif kind == "capacity":
                entry = people.setdefault(i, {"price": 0.0, "weeks": []})
                entry["price"] += price
                entry["weeks"].append(self.weeks[w])
        for e, info in people.items():
            person = self.pf.people[e]
            first, last = min(info["weeks"]), max(info["weeks"])
            span = f"week of {first:%d %b}" if first == last else f"weeks {first:%d %b} to {last:%d %b}"
            out.append({"kind": "Capacity", "name": person.name, "price": info["price"], "employee_id": person.id,
                        "detail": f"Fully used in the {span}. Each extra hour could add up to {info['price']:.2f} priority points."})
        order = {"Budget": 0, "Capacity": 1}
        return sorted(out, key=lambda b: (order[b["kind"]], -b["price"]))

    def skill_balance(self, chosen: set[int]) -> list[dict]:
        """Average weekly hours needed per skill against hours of everyone who holds it."""
        weeks = len(self.weeks)
        need: dict[str, float] = {}
        for d in self.demands:
            if d.project.id in chosen:
                for s, h in d.needs.items():
                    need[s] = need.get(s, 0) + float(h * d.share.sum() / weeks)
        rows = []
        for s, h in need.items():
            pool = [i for i, p in enumerate(self.pf.people) if s == ANY_SKILL or s in p.skills]
            have = float(self.capacity[pool].sum() / weeks) if pool else 0.0
            rows.append({"skill": s, "needed": h, "available": have, "people": len(pool), "load": h / have * 100 if have else None})
        return sorted(rows, key=lambda r: -(r["load"] if r["load"] is not None else 1e9))


def describe_shortage(model: PortfolioModel, solution: Solution) -> list[str]:
    by_skill: dict[str, list] = {}
    for u in solution.unmet:
        by_skill.setdefault(u["skill"], []).append(u)
    out = []
    for skill, items in sorted(by_skill.items(), key=lambda kv: -sum(u["hours"] for u in kv[1])):
        holders = [p for p in model.pf.people if skill in p.skills]
        by_period: dict[int, float] = {}
        for u in items:
            by_period[u["period"]] = by_period.get(u["period"], 0) + u["weekly_hours"]
        hours = max(by_period.values())
        if skill != ANY_SKILL and not holders:
            out.append(f"Nobody on the team is recorded with the skill {skill}.")
        else:
            out.append(f"Short by {max(hours, 1):.0f} hours a week of {skill} in the busiest four weeks ({len(holders) or len(model.pf.people)} people have it).")
    if solution.over_budget > 1:
        out.append(f"Over the available budget by ${solution.over_budget:,.0f}.")
    return out


def optimize(pf: Portfolio, rules: Rules, weeks: list[date] | None = None, explain: bool = True) -> dict:
    weeks = weeks or pf.weeks()
    model = PortfolioModel(pf, weeks, rules)
    locked, blocked = model.locked(), model.blocked()
    fixed = {pid: 1 for pid in locked} | {pid: 0 for pid in blocked}
    best = model.solve(fixed)
    current = current_position(pf, rules, weeks)
    base = {
        "weeks": weeks, "rules": rules_dict(rules), "skipped": model.skipped, "current": current,
        "assumptions": assumptions(rules, len(weeks)), "issues": [{"project_id": d.project.id, "name": d.project.name, "issues": d.issues} for d in model.demands if d.issues],
    }
    if best.status == "error":
        return base | {"status": "error", "message": "The solver stopped before finding a plan. Try fewer candidate projects or a shorter horizon."}
    if best.status == "infeasible":
        short = model.solve(fixed, elastic=True)
        return base | {
            "status": "infeasible",
            "message": "No plan can keep every required project within the current limits.",
            "shortages": describe_shortage(model, short) or ["The required projects conflict with a dependency or an exclusion."],
            "locked": [brief(pf.project(i)) for i in locked],
        }
    demands = {d.project.id: d for d in model.demands}
    chosen = [project_row(demands[i], pf, best, "Required" if i in locked else "Selected") for i in best.chosen]
    chosen.sort(key=lambda r: -(r["score"] or 0))
    deferred = []
    for pid, d in demands.items():
        if pid in best.chosen:
            continue
        reason = blocked.get(pid) or (explain_deferral(model, fixed, best, pid) if explain else "Did not fit within capacity and budget.")
        deferred.append(project_row(d, pf, best, "Deferred") | {"reason": reason})
    deferred.sort(key=lambda r: -(r["score"] or 0))
    return base | {
        "status": "optimal", "selected": chosen, "deferred": deferred,
        "totals": totals(model, best.chosen, best), "binding": model.binding(fixed) if explain else [],
        "skills": model.skill_balance(best.chosen), "people": people_after(model, best),
        "staffing": [s | {"employee": pf.person(s["employee_id"]).name, "project": pf.project(s["project_id"]).name} for s in best.staffing],
    }


def explain_deferral(model: PortfolioModel, fixed: dict[int, int], best: Solution, pid: int) -> str:
    """Force the project in and look at what breaks or what has to leave."""
    trial = model.solve(fixed | {pid: 1})
    if trial.status == "optimal":
        lost = [model.pf.project(i).name for i in best.chosen - trial.chosen]
        gained = trial.chosen - best.chosen - {pid}
        if lost:
            text = f"Fits only if {join(lost)} {'leaves' if len(lost) == 1 else 'leave'} the plan"
            return text + (", which lowers total priority value." if not gained else ", and the resulting mix has a lower priority value.")
        return "Adds no priority value that this plan does not already have."
    locked_only = {k: v for k, v in fixed.items() if v == 1}
    others = {d.project.id: 0 for d in model.demands if d.project.id not in locked_only}
    short = model.solve(others | locked_only | {pid: 1}, elastic=True)
    lines = describe_shortage(model, short)
    if lines:
        return "Cannot be combined with required projects. " + " ".join(lines[:2])
    missing = [k for k in model.pf.project(pid).depends_on if k not in best.chosen and k in model.index]
    if missing:
        return f"Depends on {model.pf.project(missing[0]).name}, which is not in this plan."
    return "Cannot be combined with required projects."


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def brief(p: ProjectFacts) -> dict:
    return {"project_id": p.id, "code": p.code, "name": p.name, "department": p.department, "status": p.status, "score": p.score}


def project_row(d: Demand, pf: Portfolio, sol: Solution, why: str) -> dict:
    team = sorted({pf.person(s["employee_id"]).name for s in sol.staffing if s["project_id"] == d.project.id})
    return brief(d.project) | {"basis": why, "forward_cost": d.cost, "weekly_hours": sum(d.needs.values()), "needs": d.needs,
                               "team": team, "target": d.project.target, "hypothetical": d.project.hypothetical}


def totals(model: PortfolioModel, chosen: set[int], sol: Solution | None = None) -> dict:
    ds = [d for d in model.demands if d.project.id in chosen]
    cost = sum(d.cost for d in ds)
    hours = float(sum(sum(d.needs.values()) * d.share.sum() for d in ds))
    unmet = sum(u["hours"] for u in sol.unmet) if sol else 0
    have = float(model.capacity.sum())
    return {
        "projects": len(ds), "value": sum(d.project.score or 0 for d in ds), "forward_cost": cost, "budget": model.rules.budget,
        "budget_remaining": None if model.rules.budget is None else model.rules.budget - cost,
        "hours_needed": hours, "hours_available": have, "hours_remaining": have - hours + unmet, "unmet_hours": unmet,
        "utilization": hours / have * 100 if have else None,
    }


def people_after(model: PortfolioModel, sol: Solution) -> list[dict]:
    rows = []
    for e, person in enumerate(model.pf.people):
        used = sum(s["hours"] for s in sol.staffing if s["employee_id"] == person.id)
        have = float(model.capacity[e].sum())
        rows.append({"employee_id": person.id, "name": person.name, "department": person.department, "used": used,
                     "available": have, "remaining": have - used,
                     "utilization": used / have * 100 if have else None})
    return sorted(rows, key=lambda r: -(r["utilization"] or 0))


def current_position(pf: Portfolio, rules: Rules, weeks: list[date]) -> dict:
    """The committed portfolio measured by the same rules, with shortages allowed so it always has an answer."""
    model = PortfolioModel(pf, weeks, rules, candidates=pf.committed)
    sol = model.solve({d.project.id: 1 for d in model.demands}, elastic=True)
    feasible = not sol.unmet and sol.over_budget < 1
    return {
        "feasible": feasible, "shortages": describe_shortage(model, sol), "totals": totals(model, sol.chosen, sol),
        "projects": [brief(d.project) for d in model.demands], "project_ids": sorted(sol.chosen), "skills": model.skill_balance(sol.chosen),
        "unmet": sol.unmet,
    }


def rules_dict(r: Rules) -> dict:
    return {"budget": r.budget, "keep_active": r.keep_active, "min_score": r.min_score, "mandatory": sorted(r.mandatory),
            "excluded": sorted(r.excluded), "capacity_percent": r.capacity_percent}


def assumptions(r: Rules, weeks: int) -> list[str]:
    out = [
        f"The plan covers the next {weeks} weeks.",
        "Remaining effort is spread evenly from today to each target date. Overdue work is spread over four weeks.",
        "Work can move between weeks inside a four-week period, so short leave can be made up.",
        "Anyone recorded with a skill can do the work that needs it, in any department. Skill level is not weighed.",
        "Cost is the money still needed to finish. Internal labor is not added to it.",
        "Portfolio value is the sum of priority scores. It is a ranking measure, not money.",
    ]
    out.append("Active projects stay in the plan." if r.keep_active else "Active projects may be recommended for postponement.")
    if r.budget is None:
        out.append("No budget limit is set, so only staff capacity limits the plan.")
    return out
