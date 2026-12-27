"""Deterministic 24-month demonstration dataset.

The same seed and as-of date always produce the same rows. Dates are relative to the as-of date, which is then
pinned on the demo workspace so that its situations stay true whenever it is opened.
"""
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analytics.portfolio import monday
from ..core.security import hash_password
from ..models import *  # noqa: F403
from ..models import tables as t
from . import demo_content as c
from .configuration import CRITERIA, configure_workspace, ensure_roles

SEED = 360
CRITERIA_KEYS = [k for k, *_ in CRITERIA]
DEFAULT_WEIGHTS = {k: w for k, _n, w, _r in CRITERIA}
CATEGORY_MIX = {
    "YOUTH": {"Materials": .3, "Venue & Events": .3, "Contractors": .25, "Travel": .05, "Other": .1}, "REALESTATE": {"Contractors": .5, "Materials": .35, "Professional Services": .15},
    "COMMUNITY": {"Venue & Events": .4, "Materials": .35, "Travel": .1, "Other": .15}, "MARKETING": {"Advertising": .4, "Contractors": .35, "Software": .15, "Other": .1},
    "ENERGY": {"Professional Services": .55, "Travel": .15, "Software": .3}, "DIGITAL": {"Contractors": .55, "Software": .35, "Professional Services": .1}, "ADMIN": {"Software": .5, "Professional Services": .3, "Other": .2},
}
DESCRIPTIONS = {
    "Materials": "Materials and supplies", "Venue & Events": "Venue and event costs", "Contractors": "Contractor invoice", "Travel": "Local travel", "Other": "Miscellaneous project cost",
    "Advertising": "Paid advertising", "Software": "Software subscription", "Professional Services": "Professional services", "Personnel": "Personnel",
}
DEMO_USERS = [
    ("executive@demo.more360", "Eleanor Whitfield", "executive", "ADMIN", "eleanor"), ("analyst@demo.more360", "Marcus Bell", "analyst", "ADMIN", "marcus"),
    ("manager@demo.more360", "Priya Raman", "manager", "MARKETING", "priya"), ("coordinator@demo.more360", "Jamal Turner", "coordinator", "YOUTH", "jamal"),
    ("employee@demo.more360", "Leo Martins", "employee", "MARKETING", "leo"), ("viewer@demo.more360", "Board Observer", "viewer", None, None),
    ("admin@demo.more360", "System Administrator", "admin", None, None),
]


class DemoBuilder:
    def __init__(self, db: Session, today: date, password: str, only: tuple[str, ...] = ()):
        self.only, self.staff = only, c.FOCUS_PEOPLE if only else c.PEOPLE
        self.db, self.today, self.password = db, today, password
        self.rng = np.random.default_rng(SEED)
        self.org = t.Organization(name="MORE Demo Workspace", data_origin="synthetic", as_of_date=today)
        db.add(self.org)
        db.flush()
        self.base = {"org_id": self.org.id, "data_origin": "synthetic"}
        self.projects: dict[str, t.Project] = {}
        self.people: dict[str, t.Employee] = {}
        self.expense_no = 0

    # helpers
    def who(self, key: str) -> str:
        """The person who does this work here."""
        return c.FOCUS_STANDS_IN.get(key, key) if self.only else key

    def crew(self, project: str, team: dict[str, int]) -> dict[str, int]:
        """Weekly hours by person. Past work of a colleague who is not in the team of four goes to whoever stands in."""
        if not self.only:
            return team
        out = {}
        for key, hours in team.items():
            if self.who(key) in self.staff:
                out[self.who(key)] = max(hours, out.get(self.who(key), 0))
        return c.FOCUS_TEAMS.get(project, out)

    def has(self, code: str | None) -> bool:
        return not self.only or code in self.only

    def add(self, model, **values):
        obj = model(**self.base, **values)
        self.db.add(obj)
        return obj

    def week(self, offset: float) -> date:
        return monday(self.today) + timedelta(days=round(offset * 7))

    def u(self, lo: float, hi: float) -> float:
        return float(self.rng.uniform(lo, hi))

    def pick(self, items):
        return items[int(self.rng.integers(len(items)))]

    def build(self) -> t.Organization:
        self.dept = configure_workspace(self.db, self.org, forward_budget=100000 if self.only else 262000, codes=self.only)
        self.build_people()
        self.build_projects()
        self.db.flush()
        self.link_time()
        self.build_programs()
        self.build_marketing()
        self.build_departments()
        self.build_shared()
        self.build_kpis()
        self.db.flush()
        return self.org

    def build_people(self):
        rows, people = [r for r in (*c.HISTORY, *c.OPEN) if self.has(r[1])], {k: p for k, p in self.staff.items() if self.has(p[2])}
        used = {r[9] if len(r) == 11 else r[10] for r in rows}
        self.objectives = {i: self.add(t.StrategicObjective, code=code, name=n, priority=p) for i, (code, n, p) in enumerate(c.OBJECTIVES, 1) if not self.only or i in used}
        known = {s for p in people.values() for s in p[6]}
        self.skills = {s: self.add(t.Skill, name=s) for s in c.SKILLS if not self.only or s in known}
        self.db.flush()
        for i, (key, (name, title, dept, kind, hours, rate, skills)) in enumerate(people.items(), 1):
            e = self.people[key] = self.add(t.Employee, code=f"E{i:02d}", name=name, title=title, department_id=self.dept[dept].id, employment_type=kind,
                                            weekly_hours=hours, start_date=self.today - timedelta(days=760 if kind == "Employee" else 730))
            self.db.flush()
            self.add(t.EmployeeRate, employee_id=e.id, hourly_cost=rate)
            for s, level in skills.items():
                self.add(t.EmployeeSkill, employee_id=e.id, skill_id=self.skills[s].id, level=level)
        for key, start, days, hours in [("leo", 14, 5, 25), ("eleanor", 15, 5, 30)] if self.only else [("hannah", 3, 5, 40), ("robert", 5, 5, 40), ("lucia", 8, 10, 40), ("arjun", 2, 5, 20), ("grace", 6, 5, 40), ("omar", 4, 5, 20), ("sofia", 6, 5, 40)]:
            if key not in self.people:
                continue
            first = self.week(start)
            self.add(t.ResourceAvailability, employee_id=self.people[key].id, start_date=first, end_date=first + timedelta(days=days + (2 if days > 5 else 0) - 1), hours_per_week=hours)
        for email, name, role, dept, person in DEMO_USERS:
            if self.only and person not in self.people:
                continue
            dept = self.staff[person][2] if self.only else dept
            self.add(t.User, email=email, name=name, role=role, password_hash=hash_password(self.password), department_id=self.dept[dept].id if dept in self.dept else None,
                     employee_id=self.people[person].id if person in self.people else None)
        self.fund_of = {"YOUTH": 0, "REALESTATE": 1, "COMMUNITY": 2, "ENERGY": 3}
        self.funding = [
            self.add(t.FundingSource, name="Youth Opportunity Grant", source_type="Grant", total_amount=145000, start_date=self.week(-104), end_date=self.week(30)),
            self.add(t.FundingSource, name="Property Reserve", source_type="Reserve", total_amount=460000, start_date=self.week(-104)),
            self.add(t.FundingSource, name="Community Sponsors", source_type="Sponsorship", total_amount=118000, start_date=self.week(-104)),
            self.add(t.FundingSource, name="Clean Energy Research Grant", source_type="Grant", total_amount=72000, start_date=self.week(-70), end_date=self.week(20)),
            self.add(t.FundingSource, name="General Operating Fund", source_type="Operating revenue", total_amount=310000, start_date=self.week(-104)),
        ]
        for code, i in self.fund_of.items():
            if not self.has(code):
                self.db.expunge(self.funding[i])
        self.db.flush()

    # ------------------------------------------------------------------ projects
    def build_projects(self):
        rows = sorted([("H", r) for r in c.HISTORY if self.has(r[1])] + [("O", r) for r in c.OPEN if self.has(r[1])], key=lambda r: r[1][3])
        for i, (kind, r) in enumerate(rows, 1):
            (self.history_project if kind == "H" else self.open_project)(f"PRJ-{i:03d}", r)
        for _, r in rows:
            for other in (r[-1].get("depends", []) if isinstance(r[-1], dict) else []):
                self.add(t.ProjectDependency, project_id=self.projects[r[0]].id, depends_on_id=self.projects[other].id, note="Needs its main deliverable")
        for cohort in range(2, 6):
            a, b = (self.projects[f"Youth Entrepreneurship Program, Cohort {n}"] for n in (cohort, cohort - 1))
            self.add(t.ProjectDependency, project_id=a.id, depends_on_id=b.id, note="Uses the previous cohort's curriculum review")

    def new_project(self, code, name, dept, status, start, target, team, objective, extras, **more) -> t.Project:
        owner = next(iter(team), None) or next(k for k, p in self.staff.items() if p[2] == dept)
        p = self.projects[name] = self.add(
            t.Project, code=code, name=name, department_id=self.dept[dept].id, owner_id=None if extras.get("no_owner") else self.people[owner].id, sponsor_id=self.people["eleanor"].id if "eleanor" in self.people else None,
            objective_id=self.objectives[objective].id, status=status, start_date=start, target_date=target,
            description=f"{name} is run by the {self.dept[dept].name} team.", business_objective=c.OBJECTIVES[objective - 1][1] + ".",
            expected_impact=c.SUCCESS[dept] + ".", success_metrics="" if extras.get("no_metrics") else c.SUCCESS[dept], blockers=extras.get("blocker", ""),
            is_mandatory=extras.get("mandatory", False), **more)
        self.db.flush()
        self.add(t.AuditLog, user_id=None, user_name=self.staff[owner][0], action="created", entity="projects", entity_id=p.id, project_id=p.id, summary=f"Created {name}",
                 occurred_on=min(start - timedelta(days=14), self.today - timedelta(days=5)))
        return p

    def evaluate(self, p, scores, on):
        if scores is None:
            return
        history = [on]
        if p.status in ("Active", "On Hold") and (self.today - p.start_date).days > 60:
            history = [p.start_date - timedelta(days=10), self.today - timedelta(days=int(self.rng.integers(12, 40)))]
        for i, day in enumerate(history):
            now = list(scores)
            if i < len(history) - 1:  # the earlier evaluation was a little more optimistic about people and money
                now[2], now[3] = min(now[2] + 1, 5), min(now[3] + 1, 5)
            total = sum(w * (s - 1) / 4 for w, s in zip(DEFAULT_WEIGHTS.values(), now, strict=True)) * 100
            ev = self.add(t.ProjectEvaluation, project_id=p.id, evaluator=self.staff[self.who("marcus")][0], evaluated_on=day, weights=DEFAULT_WEIGHTS, priority_score=total, is_current=i == len(history) - 1,
                          note="Review after first results" if i else "Intake evaluation")
            self.db.flush()
            rubric = {k: r for k, _n, _w, r in CRITERIA}
            for k, s in zip(CRITERIA_KEYS, now, strict=True):
                self.add(t.EvaluationScore, evaluation_id=ev.id, criterion_key=k, score=s, evidence=rubric[k][s - 1])

    def history_project(self, code, r):
        name, dept, status, start, end, late, budget, ratio, team, objective, scores = r
        team = self.crew(name, team)
        begin, target = self.week(start), self.week(end) + timedelta(days=4)
        done = target + timedelta(days=late) if status in ("Completed", "Archived") else None
        stop = done or begin + (target - begin) / 2
        p = self.new_project(code, name, dept, status, begin, target, team, objective, {}, completed_date=done, last_update=stop,
                             status_before_archive="Completed" if status == "Archived" else None)
        for skill, share in [(next(iter(self.staff[next(iter(team))][6])), 1.0)]:
            self.add(t.ProjectSkillNeed, project_id=p.id, skill_id=self.skills[skill].id, effort_share=share)
        revenue = dept == "REALESTATE" and budget > 20000
        self.add(t.ProjectFinancial, project_id=p.id, requested_budget=budget, remaining_cost=0, revenue_expected=revenue)
        self.money(p, dept, budget, ratio, begin, stop)
        if revenue:
            month = (done.replace(day=1) + timedelta(days=62)).replace(day=1)
            while month < self.today:
                self.add(t.Revenue, project_id=p.id, description="Net rent received", amount=round(budget * self.u(.019, .023), 2), received_on=month + timedelta(days=4))
                month = (month + timedelta(days=32)).replace(day=1)
        hours = self.team(p, team, begin, target, stop)
        p.estimated_hours = round(hours * self.u(.9, 1.05))
        self.work(p, dept, team, begin, target, 1.0 if done else .4, p.estimated_hours, late, finished=bool(done))
        self.evaluate(p, scores, begin - timedelta(days=10))

    def open_project(self, code, r):
        name, dept, status, start, target, budget, ratio, progress, idle, team, objective, skills, scores, extras = r
        team = self.crew(name, team)
        begin, due = self.week(start), self.week(target) + timedelta(days=4)
        proposal = status in ("Proposed", "Under Evaluation")
        p = self.new_project(code, name, dept, status, begin, due, team, objective, extras, last_update=self.today - timedelta(days=idle),
                             next_action="" if proposal else c.NEXT_ACTIONS[dept], next_action_date=None if proposal else self.today + timedelta(days=int(self.rng.integers(2, 9))))
        for s, share in skills.items():
            self.add(t.ProjectSkillNeed, project_id=p.id, skill_id=self.skills[s].id, effort_share=share)
        spent = budget * ratio
        remaining = extras.get("remaining", None if proposal else round(max(budget * self.u(.9, .99) - spent, 0), -2))
        self.add(t.ProjectFinancial, project_id=p.id, requested_budget=budget, remaining_cost=budget if proposal else remaining, revenue_expected=extras.get("revenue", False))
        if proposal:
            p.estimated_hours = extras["hours"]
        else:
            until = self.today - timedelta(days=idle if idle > 14 else 1)
            self.money(p, dept, budget, ratio, begin, until, committed=remaining * .35 if status == "Active" else 0)
            logged = self.team(p, team, begin, due, until if status == "Active" else min(until, begin + timedelta(weeks=8)))
            weeks_left = max((due - max(self.today, begin)).days / 7, 4)
            p.estimated_hours = round(logged + sum(team.values()) * weeks_left * .95)
            self.work(p, dept, team, begin, due, progress, p.estimated_hours, 0, finished=False)
        self.evaluate(p, scores, self.today - timedelta(days=int(self.rng.integers(6, 30))))

    def money(self, p, dept, budget, ratio, start, end, committed=0.0):
        mix = CATEGORY_MIX[dept]
        fund = self.funding[self.fund_of.get(dept, 4)]
        for cat, share in mix.items():
            self.add(t.Budget, project_id=p.id, category=cat, amount=round(budget * share, 2), funding_source_id=fund.id, approved_on=min(start, self.today) - timedelta(days=7))
        spent, days = budget * ratio, max((end - start).days, 1)
        if spent > 0:
            n = int(np.clip(days / 7 * 3.1, 8, 75))
            weights = self.rng.gamma(2.2, 1, n)
            amounts = np.round(weights / weights.sum() * spent, 2)
            amounts[-1] = round(spent - amounts[:-1].sum(), 2)
            for a in amounts:
                if a > 0:
                    self.expense(p, self.rng.choice(list(mix), p=list(mix.values())), float(a), start + timedelta(days=int(self.rng.integers(0, days))), "Actual", fund)
        if committed > 50:
            self.expense(p, next(iter(mix)), round(committed, 2), self.today + timedelta(days=int(self.rng.integers(5, 25))), "Committed", fund)

    def expense(self, p, cat, amount, day, status, fund):
        self.expense_no += 1
        self.add(t.Expense, reference=f"EXP-{self.expense_no:05d}", project_id=p.id, category=str(cat), description=DESCRIPTIONS[str(cat)], amount=amount, expense_date=day, status=status, funding_source_id=fund.id)

    def team(self, p, team, start, planned_end, worked_until) -> float:
        total = 0.0
        for i, (key, hours) in enumerate(team.items()):
            e = self.people[key]
            self.add(t.ProjectAssignment, project_id=p.id, employee_id=e.id, role="Lead" if i == 0 else "Team member", weekly_hours=hours, start_date=start, end_date=max(planned_end, self.today + timedelta(weeks=4)) if p.status == "Active" else planned_end)
            w = monday(start)
            while w <= worked_until and w < self.today:
                logged = hours * self.u(.82, 1.1)
                for day in sorted(self.rng.choice(5, size=3 if hours >= 6 else 2, replace=False)):
                    when = w + timedelta(days=int(day))
                    if start <= when <= worked_until and when < self.today:
                        h = min(round(logged / (3 if hours >= 6 else 2), 1), 12)
                        self.add(t.TimeEntry, employee_id=e.id, project_id=p.id, entry_date=when, hours=h, note="")
                        total += h
                w += timedelta(weeks=1)
        return total

    def work(self, p, dept, team, start, target, progress, hours, project_late, finished):
        titles, keys = c.TASK_TITLES[dept], list(team)
        n, span = len(titles), max((target - start).days, 14)
        shares = self.rng.dirichlet(np.full(n, 6))
        done_share, previous = 0.0, None
        given = dict.fromkeys(keys, 0.0)
        for i, title in enumerate(titles):
            due = start + timedelta(days=round(span * (i + 1) / n))
            begin = start + timedelta(days=round(span * max(i - .6, 0) / n))
            est = max(round(hours * .45 * shares[i], 1), 1)
            priority = str(self.rng.choice(["Low", "Medium", "High", "Critical"], p=[.2, .45, .27, .08]))
            depends = previous is not None and self.rng.random() < .35
            done = finished or done_share + shares[i] / 2 < progress
            done_share += shares[i]
            completed = None
            if done:
                # Larger and dependent tasks run late more often in this synthetic history.
                odds = -2.0 + .035 * est + (1.0 if depends else 0) - (.8 if priority in ("High", "Critical") else 0) + (.7 if project_late > 5 else 0)
                slip = int(self.rng.integers(1, 12)) if self.rng.random() < 1 / (1 + np.exp(-odds)) else -int(self.rng.integers(0, 4))
                completed = min(max(due + timedelta(days=slip), begin), self.today - timedelta(days=1))
            who = min(keys, key=lambda k: given[k] / team[k])  # work shared in proportion to assigned hours
            given[who] += est
            blocked = not done and bool(p.blockers) and i == n - 1
            status = "Done" if done else "Blocked" if blocked else "In Progress" if begin <= self.today else "To Do"
            task = self.add(t.Task, project_id=p.id, title=title, assignee_id=self.people[who].id, status=status, priority=priority, start_date=begin, due_date=due, completed_date=completed,
                            estimated_hours=est, blocker=p.blockers if blocked else "")
            self.db.flush()
            if depends:
                self.add(t.TaskDependency, task_id=task.id, depends_on_id=previous.id)
            previous = task
        for i, name in enumerate(c.MILESTONES[: 4 if span > 60 else 3]):
            count = 4 if span > 60 else 3
            due = start + timedelta(days=round(span * (.12 if i == 0 else i / (count - 1))))
            done = finished or (i + .5) / count < progress
            self.add(t.Milestone, project_id=p.id, name=name, due_date=due, completed_date=min(due + timedelta(days=int(self.rng.integers(-3, 6))), self.today - timedelta(days=1)) if done else None,
                     weight=[1, 2, 3, 1][i], is_critical=i == 2)

    def link_time(self):
        """Attribute logged hours to the tasks they were spent on, so tasks show actual against estimated time."""
        open_entries = defaultdict(list)
        for e in self.db.scalars(select(t.TimeEntry).where(t.TimeEntry.org_id == self.org.id).order_by(t.TimeEntry.entry_date, t.TimeEntry.id)):
            open_entries[e.project_id, e.employee_id].append(e)
        for task in self.db.scalars(select(t.Task).where(t.Task.org_id == self.org.id, t.Task.status != "To Do").order_by(t.Task.start_date, t.Task.id)):
            limit, used = task.estimated_hours * (1.1 if task.status == "Done" else .6), 0.0
            entries, last = open_entries[task.project_id, task.assignee_id], task.completed_date or self.today
            for e in list(entries):
                if task.start_date <= e.entry_date <= last and used + e.hours <= limit:
                    e.task_id = task.id
                    used += e.hours
                    entries.remove(e)

    # ------------------------------------------------------------------ youth programs
    def build_programs(self):
        self.programs = []
        specs = [(*s, n) for n, s in enumerate(c.COHORTS, 1)] + [("Cohort 5", 30, .86, None, 48, None, None, 5)]
        serial = 0
        for cohort, size, attend, finish, pre, gain, satisfaction, number in specs:
            p = self.projects[f"Youth Entrepreneurship Program, Cohort {number}"]
            begin = p.start_date + timedelta(weeks=1)
            g = self.add(t.Program, project_id=p.id, name="Youth Entrepreneurship Program", cohort=cohort, start_date=begin, end_date=begin + timedelta(weeks=6) - timedelta(days=3), weeks=6, capacity=30, objectives="Build practical business knowledge and present a tested venture idea")
            self.db.flush()
            self.programs.append(g)
            running = finish is None
            weeks_done = min((self.today - begin).days // 7, 6) if running else 6
            teams = []
            for k in range(6):
                budget = 400.0
                teams.append(self.add(t.ProgramTeam, program_id=g.id, name=f"Team {k + 1}", venture=c.VENTURES[(k + number) % len(c.VENTURES)], budget=budget,
                                      spent=round(budget * (self.u(.3, .6) if running else self.u(.7, 1.05)), 2), project_completed=not running and self.rng.random() < finish + .1))
            self.db.flush()
            for team in teams:
                for w, item in enumerate(["Customer interviews", "Value proposition", "Simple budget", "Prototype", "Sales plan", "Final pitch"], 1):
                    state = "Not started" if w > weeks_done else str(self.rng.choice(["Accepted", "Submitted", "Late"], p=[.75, .15, .1]))
                    self.add(t.Deliverable, team_id=team.id, week=w, name=item, status=state)
            completers = size if running else round(size * finish)
            target_sessions = round(size * weeks_done * attend)
            people = []
            for k in range(size):
                serial += 1
                status = "Enrolled" if running else ("Completed" if k < completers else "Withdrawn")
                people.append(self.add(t.Participant, pseudonym=f"YP-{serial:04d}", program_id=g.id, team_id=teams[k % 6].id, enrolled_on=begin - timedelta(days=int(self.rng.integers(5, 30))), status=status))
            self.db.flush()
            cells = [(q, w) for q in people for w in range(1, weeks_done + 1)]
            order = self.rng.permutation(len(cells))
            present = {int(i) for i in order[:target_sessions]}
            for i, (q, w) in enumerate(cells):
                self.add(t.Attendance, participant_id=q.id, week=w, session=c.WORKSHOPS[w - 1], attended=i in present, participated=i in present and bool(self.rng.random() < .82))
            for q in people:
                before = float(np.clip(self.rng.normal(pre, 9), 15, 85))
                self.add(t.Survey, participant_id=q.id, phase="Pre", knowledge_score=round(before, 1), confidence=int(self.rng.integers(2, 4)))
                if q.status == "Completed" and self.rng.random() < .93:
                    self.add(t.Survey, participant_id=q.id, phase="Post", knowledge_score=round(float(np.clip(before + self.rng.normal(gain, 6), 20, 100)), 1), confidence=int(self.rng.integers(3, 6)),
                             satisfaction=int(np.clip(round(self.rng.normal(satisfaction, .7)), 1, 5)),
                             feedback=self.pick(["More time for the prototype week", "The mentor sessions helped most", "Clearer deadlines would help", "Enjoyed the showcase", "Evening sessions were hard to reach"]))

    # ------------------------------------------------------------------ marketing
    def build_marketing(self):
        host = [n for n, d in self.projects.items() if d.department_id == self.dept["MARKETING"].id and d.status in ("Completed", "Active")]
        channels = {"Instagram": (.055, .011, .11), "TikTok": (.05, .012, .1), "YouTube": (.045, .013, .12), "LinkedIn": (.028, .014, .13)}
        names = list(channels)
        campaigns = []
        for i in range(32):
            start = self.week(-100 + i * 3.15)
            channel = names[i % 4]
            engage, ctr, conv = (v * self.u(.8, 1.2) for v in channels[channel])
            name = f"{c.CAMPAIGNS[i % 8]} {start:%b %Y}"
            impressions, target = int(self.rng.integers(18000, 95000)), int(self.rng.integers(30, 80))
            if i == 29:  # strong engagement, few registrations
                name, channel, engage, ctr, conv, impressions, target = "Founder Stories Reels", "Instagram", .124, .013, .012, 148000, 90
            end = start + timedelta(days=27)
            live = start <= self.today <= end
            reach = int(impressions * self.u(.55, .75))
            clicks = int(impressions * ctr)
            visits = int(clicks * self.u(.78, .92))
            regs = int(visits * conv)
            ads = round(self.u(350, 1900), 2)
            program = next((g for g in self.programs if 0 <= (g.start_date - start).days <= 90), None)
            host_project = next((self.projects[n] for n in host if self.projects[n].start_date <= start <= self.projects[n].target_date), None)
            campaigns.append(self.add(
                t.Campaign, project_id=host_project.id if host_project else None, program_id=program.id if program else None, name=name, channel=channel, objective="Program registrations" if program else "Awareness and sign-ups",
                status="Live" if live else "Completed" if end < self.today else "Planned", start_date=start, end_date=end, budget=round(ads * 1.15 + 300, -1), ad_spend=ads, other_spend=round(self.u(80, 420), 2),
                impressions=impressions, reach=reach, engagements=int(reach * engage), clicks=clicks, landing_visits=visits, registrations=regs, enrollments=int(regs * self.u(.12, .3)) if program else 0,
                target_registrations=target, attributed_revenue=round(ads * self.u(1.4, 3.6), 2) if i in (8, 15, 22, 28) else None))
        self.db.flush()
        self.campaigns = campaigns
        day = self.today - timedelta(days=728)
        for i in range(272):
            when = day + timedelta(days=round(i * 2.8))
            channel = self.pick(names)
            growth = 1 + i / 272
            published = when < self.today
            impressions = int(self.rng.lognormal(7.9, .5) * growth) if published else 0
            reach = int(impressions * .68)
            campaign = next((k for k in campaigns if k.start_date <= when <= k.end_date and k.channel == channel), None)
            self.add(t.MarketingPost, campaign_id=campaign.id if campaign else None, title=c.POST_TITLES[int(self.rng.integers(12))], channel=channel,
                     content_type={"YouTube": "Long video", "LinkedIn": "Article", "TikTok": "Short video"}.get(channel) or self.pick(["Short video", "Image", "Carousel"]), publish_date=when,
                     status="Published" if published else self.pick(["Scheduled", "Draft", "Idea"]), owner_id=self.people[self.who(self.pick(["hannah", "leo", "priya"]))].id, impressions=impressions, reach=reach,
                     engagements=int(reach * channels[channel][0] * self.u(.7, 1.35)), clicks=int(impressions * channels[channel][1] * self.u(.7, 1.3)))
        base = {"Organic search": (1500, .017), "Social": (900, .013), "Paid": (520, .024), "Direct": (760, .02), "Referral": (240, .026)}
        for m in range(24, 0, -1):
            month = self.month(m)
            season = 1 + .12 * np.sin(2 * np.pi * (month.month - 2) / 12)
            for source, (sessions, rate) in base.items():
                n = int(sessions * (1 + (24 - m) * .022) * season * self.u(.92, 1.08))
                self.add(t.MarketingMetric, period=month, source=source, sessions=n, registrations=int(n * rate * self.u(.85, 1.15)))

    def month(self, ago: int) -> date:
        y, m = divmod(self.today.year * 12 + self.today.month - 1 - ago, 12)
        return date(y, m + 1, 1)

    # ------------------------------------------------------------------ other departments
    def build_departments(self):
        partners = [self.add(t.Partner, name=n, partner_type=k, department_id=self.dept[d].id, status=s, contribution=x) for n, k, d, s, x in c.PARTNERS if self.has(d)]
        self.db.flush()
        if not self.only:
            self.build_other_departments(partners)

    def build_other_departments(self, partners):
        """Property, community, energy, website and administration records."""
        linked = {"Riverside Duplex": "Riverside Duplex Renovation", "Harbor Court Fourplex": "Harbor Court Acquisition", "Maple Street House": "Maple Street Rental Conversion", "Oakview Triplex": "Oakview Triplex Refurbishment", "Oak Street Lot": "Oak Street Lot Assessment"}
        for n, loc, kind, stage, buy, fix, rent, vac, opex, sale in c.PROPERTIES:
            self.add(t.PropertyOpportunity, project_id=self.projects[linked[n]].id if n in linked else None, name=n, location=loc, property_type=kind, stage=stage, acquisition_cost=buy, renovation_cost=fix, annual_rent=rent,
                     vacancy_rate=vac, annual_operating_expenses=opex, expected_sale_value=sale, holding_years=5, assumptions="Five-year hold. Rent and costs held flat. Taxes, financing and selling costs excluded.")
        for n, tech, stage, cost, save, kwh, feas, finding in c.RESEARCH:
            link = {"Community solar subscription": "Community Solar Feasibility Study"}.get(n)
            self.add(t.ResearchOpportunity, name=n, technology=tech, stage=stage, implementation_cost=cost, annual_savings=save, annual_generation_kwh=kwh, feasibility=feas, findings=finding,
                     partner_id=partners[4].id if tech == "Solar" else partners[7].id, project_id=self.projects[link].id if link else None)
        hosts = [p for p in self.projects.values() if p.department_id == self.dept["COMMUNITY"].id and p.status in ("Completed", "Active")]
        kinds = ["Volunteer day", "Neighborhood meeting", "Skills workshop", "Family open day", "Partner roundtable", "Garden work party"]
        for i in range(34):
            when = self.today + timedelta(days=round(-720 + i * 23.2))
            held = when < self.today
            target = int(self.rng.integers(4, 15)) * 10
            vols = int(self.rng.integers(5, 26))
            host = next((h for h in hosts if h.start_date <= when <= (h.completed_date or h.target_date)), None)
            self.add(t.CommunityEvent, project_id=host.id if host else None, partner_id=partners[[0, 3, 5][i % 3]].id, name=f"{kinds[i % 6]}, {when:%B %Y}", event_date=when, status="Held" if held else "Planned", volunteers=vols if held else 0,
                     volunteer_hours=round(vols * self.u(2.5, 5), 1) if held else 0, beneficiaries=int(target * self.u(.65, 1.25)) if held else 0, target_beneficiaries=target, outcome="Attendance recorded at the door" if held else "")
        pages = []
        for i, title in enumerate(c.PAGES):
            age = int(self.rng.integers(10, 170)) if i % 3 else int(self.rng.integers(190, 420))
            pages.append(self.add(t.WebPage, title=title, path="/" if i == 0 else "/" + title.lower().replace(" ", "-"), owner_id=self.people[self.pick(["chloe", "hannah", "lucia", "sofia", "robert", "grace"])].id if i not in (8, 15) else None,
                                  last_reviewed=self.today - timedelta(days=age), broken_links=int(self.rng.choice([0, 0, 0, 1, 2, 4])), monthly_views=int(self.rng.lognormal(6.2, .8)), load_seconds=round(self.u(1.1, 4.4), 1)))
        self.db.flush()
        for i in range(14):
            asked = self.today - timedelta(days=int(self.rng.integers(3, 120)))
            status = "Published" if i < 8 else self.pick(["Open", "In Progress"])
            self.add(t.ContentRequest, page_id=pages[int(self.rng.integers(len(pages)))].id, request=self.pick(["Update program dates", "Replace outdated photo", "Correct contact details", "Add partner logo", "Fix form instructions", "Publish new results"]),
                     requested_by=self.pick([p[0] for p in self.staff.values()]), requested_on=asked, status=status, completed_on=min(asked + timedelta(days=int(self.rng.integers(2, 20))), self.today) if status == "Published" else None)
        for title, kind, repeat, due in c.ADMIN_ITEMS:
            self.add(t.AdminItem, title=title, item_type=kind, recurrence=repeat, due_date=self.today + timedelta(days=due), owner_id=self.people[self.pick(["grace", "daniel", "marcus"])].id, status="Open", requested_by=self.pick(["Lucia Moretti", "Noah Bennett", "Sofia Alvarez"]) if kind == "Internal request" else None)

    # ------------------------------------------------------------------ shared records
    def build_shared(self):
        open_projects = [p for p in self.projects.values() if p.status in ("Active", "Approved")]
        for p in open_projects:
            owner = next((k for k, e in self.people.items() if e.id == p.owner_id), "grace")
            self.add(t.Document, project_id=p.id, department_id=p.department_id, title=f"{p.name}: project plan", url="https://example.org/demo/project-plan", category="Plan", access="Organization", added_by=self.staff[owner][0], added_on=p.start_date if p.start_date < self.today else self.today)
            if p.status == "Active":
                held = self.today - timedelta(days=int(self.rng.integers(3, 20)))
                note = self.add(t.MeetingNote, project_id=p.id, department_id=p.department_id, title="Progress review", held_on=held, attendees=", ".join([self.staff[owner][0], self.staff[self.who("grace")][0]]),
                                notes=f"Reviewed progress and spending. Next step agreed: {p.next_action.lower()}.")
                self.db.flush()
                self.add(t.Task, project_id=p.id, meeting_id=note.id, title=f"Follow up: {p.next_action.lower()}", assignee_id=self.people[owner].id, status="To Do", priority="Medium", start_date=held, due_date=self.today + timedelta(days=int(self.rng.integers(-2, 9))), estimated_hours=2)
                self.add(t.AuditLog, user_name=self.staff[owner][0], action="updated", entity="projects", entity_id=p.id, project_id=p.id, summary="Posted a progress update", occurred_on=p.last_update)
        if self.has("ADMIN"):
            self.add(t.Document, department_id=self.dept["ADMIN"].id, title="Leadership compensation review", url="https://example.org/demo/leadership-only", category="Policy", access="Leadership", added_by="Eleanor Whitfield", added_on=self.today - timedelta(days=60))
            self.add(t.Document, department_id=self.dept["ADMIN"].id, title="Expense policy", url="https://example.org/demo/expense-policy", category="Policy", access="Organization", added_by="Grace Okafor", added_on=self.today - timedelta(days=300))
        P = self.projects
        for title, context, advice, project, raised, due, status, outcome in [
            ("Approve additional funding for Riverside Duplex Renovation", "Spending has passed the approved budget while site work remains.", "Approve a capped change of scope with contractor quotes attached.", "Riverside Duplex Renovation", -9, -2, "Pending", ""),
            ("Set the launch date for MORE Website Relaunch", "The target date has passed and page copy is not approved.", "Name one approver for page copy and agree a new date.", "MORE Website Relaunch", -6, 4, "Pending", ""),
            ("Decide the future of Quarterly Print Magazine", "It uses scarce content time and scores low on priority.", "Reassess scope: consider one annual issue.", "Quarterly Print Magazine", -4, 8, "Pending", ""),
            ("Confirm sponsor for Youth Alumni Venture Fund", "The project is a strategic priority and has had no recent update.", "Ask the executive sponsor to confirm next steps with the owner.", "Youth Alumni Venture Fund", -3, 6, "Pending", ""),
            ("Pause Community Podcast", "Content capacity was needed for enrollment campaigns.", "Place on hold until the next quarter.", "Community Podcast", -45, -40, "Approved", "Placed on hold and producer hours released."),
            ("Stop Small Wind Turbine Pilot", "Measured wind speed was too low for the expected output.", "Close the project and publish the findings.", "Small Wind Turbine Pilot", -300, -290, "Approved", "Closed after spending 11% of the budget."),
        ]:
            if project not in P:
                continue
            self.add(t.Decision, title=title, context=context, recommendation=advice, project_id=P[project].id, raised_on=self.today + timedelta(days=raised), due_date=self.today + timedelta(days=due), status=status, outcome=outcome,
                     decided_by="Eleanor Whitfield" if status == "Approved" else None, decided_on=self.today + timedelta(days=due) if status == "Approved" else None)
        youth = P["Youth Entrepreneurship Program, Cohort 4"]
        hub = P.get("Neighborhood Resource Hub")
        for p, rows in {
            youth: [("Input", "Program funding", 20500, 21115, "USD", "Expense records", "Recorded count"), ("Input", "Staff hours", 330, 312, "hours", "Time entries", "Recorded count"), ("Activity", "Workshops delivered", 6, 6, "workshops", "Attendance sheets", "Recorded count"),
                    ("Output", "Participants completing the program", 24, 21, "participants", "Participant status", "Recorded count"), ("Outcome", "Average gain in knowledge score", 15, 19, "points", "Paired pre and post surveys, no comparison group", "Observed change"), ("Long-term impact", "Participants running a venture after 12 months", None, None, "participants", "Follow-up survey not yet due", "Not yet measured")],
            hub: [("Input", "Volunteer hours", 600, 410, "hours", "Event records", "Recorded count"), ("Activity", "Partner sessions held", 12, 8, "sessions", "Event records", "Recorded count"), ("Output", "Households using the hub", 250, 164, "households", "Sign-in sheet", "Recorded count"),
                  ("Outcome", "Visitors who found the service they needed", 80, 74, "%", "Exit question, self-reported", "Self-reported survey"), ("Long-term impact", "Sustained use of referred services", None, None, "households", "Needs partner follow-up data", "Not yet measured")],
        }.items():
            for level, name, target, actual, unit, evidence, kind in rows if p else []:
                self.add(t.ImpactRecord, project_id=p.id, level=level, name=name, target=target, actual=actual, unit=unit, evidence=evidence, evidence_type=kind)

    # ------------------------------------------------------------------ KPIs, derived from the records above wherever possible
    def build_kpis(self):
        self.db.flush()
        q = self.db.query
        org = self.org.id
        months = [self.month(m) for m in range(24, 0, -1)]
        key = lambda d: d.replace(day=1)  # noqa: E731
        late, all_done = defaultdict(int), defaultdict(int)
        for due, done in q(t.Task.due_date, t.Task.completed_date).filter(t.Task.org_id == org, t.Task.completed_date.is_not(None)):
            all_done[key(done)] += 1
            late[key(done)] += done > due
        sessions, regs = defaultdict(int), defaultdict(int)
        for period, s, r in q(t.MarketingMetric.period, t.MarketingMetric.sessions, t.MarketingMetric.registrations).filter(t.MarketingMetric.org_id == org):
            sessions[period] += s
            regs[period] += r
        eng, reach = defaultdict(int), defaultdict(int)
        for d, e, r in q(t.MarketingPost.publish_date, t.MarketingPost.engagements, t.MarketingPost.reach).filter(t.MarketingPost.org_id == org, t.MarketingPost.status == "Published"):
            eng[key(d)] += e
            reach[key(d)] += r
        hours, people = defaultdict(float), defaultdict(int)
        for d, h, b in q(t.CommunityEvent.event_date, t.CommunityEvent.volunteer_hours, t.CommunityEvent.beneficiaries).filter(t.CommunityEvent.org_id == org, t.CommunityEvent.status == "Held"):
            hours[key(d)] += h
            people[key(d)] += b
        completion, gain = {}, {}
        for g, (_n, size, _a, finish, _p, _g, _s) in zip(self.programs, c.COHORTS, strict=False):
            completion[key(g.end_date)] = round(round(size * finish) / size * 100, 1)
            pairs = defaultdict(dict)
            for pid, phase, score in q(t.Survey.participant_id, t.Survey.phase, t.Survey.knowledge_score).join(t.Participant, t.Participant.id == t.Survey.participant_id).filter(t.Participant.program_id == g.id):
                pairs[pid][phase] = score
            diffs = [v["Post"] - v["Pre"] for v in pairs.values() if "Post" in v]
            gain[key(g.end_date)] = round(sum(diffs) / len(diffs), 1)
        ramp = lambda a, b, noise: {m: round(a + (b - a) * i / 23 + self.u(-noise, noise), 1) for i, m in enumerate(months)}  # noqa: E731
        hi, lo = "Higher is better", "Lower is better"
        specs = [
            ("On-time task completion", "Share of tasks finished on or before the due date", "Tasks completed on time / tasks completed x 100", "%", 70, 85, hi, "Monthly", "grace", "Tasks", "ADMIN", 5, {m: round((all_done[m] - late[m]) / all_done[m] * 100, 1) for m in months if all_done[m]}),
            ("Program completion rate", "Share of enrolled participants who finish the program", "Completed participants / enrolled participants x 100", "%", 80, 90, hi, "Quarterly", "sofia", "Participant records (aggregated)", "YOUTH", 1, completion),
            ("Knowledge gain", "Average change between paired pre and post surveys", "Average(post score - pre score), paired surveys only", "points", 15, 20, hi, "Quarterly", "sofia", "Surveys (aggregated)", "YOUTH", 1, gain),
            ("Website registrations", "Program registrations made on the website", "Sum of registrations by source", "", 60, 130, hi, "Monthly", "priya", "Website analytics", "MARKETING", 4, {m: regs[m] for m in months}),
            ("Website sessions", "Visits to the website", "Sum of sessions by source", "", 3900, 6500, hi, "Monthly", "chloe", "Website analytics", "DIGITAL", 4, {m: sessions[m] for m in months}),
            ("Social engagement rate", "Engagements per person reached on published posts", "Engagements / reach x 100", "%", 6, 8, hi, "Monthly", "hannah", "Marketing posts", "MARKETING", 4, {m: round(eng[m] / reach[m] * 100, 2) for m in months if reach[m]}),
            ("Volunteer hours", "Hours given by volunteers at events", "Sum of volunteer hours at held events", "hours", 45, 80, hi, "Monthly", "lucia", "Community events", "COMMUNITY", 3, {m: round(hours[m], 1) for m in months}),
            ("People reached at events", "Beneficiaries recorded at community events", "Sum of beneficiaries at held events", "", 90, 130, hi, "Monthly", "lucia", "Community events", "COMMUNITY", 3, {m: people[m] for m in months}),
            ("Rental occupancy", "Share of rentable units occupied at month end", "Occupied units / rentable units x 100", "%", 86, 95, hi, "Monthly", "robert", "Rental register", "REALESTATE", 2, ramp(86, 94, 1.5)),
            ("Rent collection period", "Average days from rent due to rent received", "Average(received date - due date)", "days", 11, 5, lo, "Monthly", "amara", "Rental register", "REALESTATE", 2, ramp(11, 6.5, .8)),
            ("Energy savings identified", "Annual savings in completed studies", "Sum of estimated annual savings in recommended studies", "USD", 1200, 12000, hi, "Monthly", "ingrid", "Research opportunities", "ENERGY", 6, ramp(1300, 9700, 250)),
            ("Pages reviewed on schedule", "Website pages reviewed within their review period", "Pages in date / all pages x 100", "%", 48, 90, hi, "Monthly", "chloe", "Website page inventory", "DIGITAL", 5, ramp(48, 66, 3)),
            ("Report preparation time", "Hours to prepare the monthly performance report", "Hours logged against report preparation", "hours", 16, 4, lo, "Monthly", "marcus", "Staff estimate", "ADMIN", 5, ramp(16, 9, 1.2)),
        ]
        for name, definition, formula, unit, baseline, target, direction, freq, owner, source, dept, objective, values in specs:
            if not self.has(dept):
                continue
            k = self.add(t.Kpi, name=name, definition=definition, formula=formula, unit=unit, baseline=baseline, target=target, direction=direction, frequency=freq, owner_id=self.people[self.who(owner)].id, data_source=source,
                         department_id=self.dept[dept].id, objective_id=self.objectives[objective].id)
            self.db.flush()
            for m, v in sorted(values.items()):
                self.add(t.KpiObservation, kpi_id=k.id, period=m, value=float(v))


def working_day(day: date) -> date:
    """The last weekday up to this date. The demonstration starts on one, because its last week of work is measured in working days."""
    return day - timedelta(days=max(day.weekday() - 4, 0))


def seed_demo(db: Session, today: date | None = None, password: str = "demo-more360", only: tuple[str, ...] = ()) -> t.Organization:
    ensure_roles(db)
    return DemoBuilder(db, today or working_day(date.today()), password, only).build()


def create_organization_workspace(db: Session, name: str = "MORE Organization Workspace", only: tuple[str, ...] = ()) -> t.Organization:
    ensure_roles(db)
    org = t.Organization(name=name, data_origin="operational")
    db.add(org)
    db.flush()
    configure_workspace(db, org, codes=only)
    return org
