"""The in-memory portfolio that every calculation works on.

Services build it from the database once per request. Scenarios change a deep copy, so nothing here can
alter a live record.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

COMMITTED = ("Active", "Approved")
CANDIDATES = ("Proposed", "Under Evaluation", "Approved", "Active", "On Hold")
OPEN_FOR_WORK = ("Active", "Approved", "On Hold")
RECOVERY_WEEKS = 4  # an overdue project is assumed to need its remaining effort within four weeks

DEFAULT_SETTINGS: dict = {
    "inactive_days": 14,
    "budget_warning_percent": 85,
    "overrun_tolerance_percent": 5,
    "overallocation_percent": 100,
    "underutilization_percent": 60,
    "milestone_window_days": 21,
    "schedule_slip_points": 15,
    "horizon_weeks": 13,
    "forward_budget": None,
    "planning_percent": 80,
    "threshold_prioritize": 75,
    "threshold_proceed": 60,
    "threshold_reassess": 40,
    "retention_audit_days": 2555,
    "retention_participant_days": 1095,
}


def safe_div(a: float | None, b: float | None) -> float | None:
    """Division that reports 'not available' instead of inventing a number."""
    if a is None or b is None or b == 0:
        return None
    return a / b


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def workdays(start: date, end: date) -> int:
    """Weekdays from start to end, both included."""
    if end < start:
        return 0
    days = (end - start).days + 1
    full, extra = divmod(days, 7)
    return full * 5 + sum(1 for i in range(extra) if (start.weekday() + i) % 7 < 5)


def week_share(week: date, start: date | None, end: date | None) -> float:
    """Share of the working week beginning `week` that falls inside start..end."""
    friday = week + timedelta(days=4)
    lo = max(week, start) if start else week
    hi = min(friday, end) if end else friday
    return workdays(lo, hi) / 5 if hi >= lo else 0.0


@dataclass
class Leave:
    start: date
    end: date
    hours_per_week: float


@dataclass
class Person:
    id: int
    name: str
    title: str
    department_id: int
    department: str
    weekly_hours: float
    employment_type: str = "Employee"
    skills: dict[str, int] = field(default_factory=dict)
    leave: list[Leave] = field(default_factory=list)
    start: date | None = None
    end: date | None = None
    hourly_cost: float | None = None

    def scheduled(self, week: date) -> float:
        return self.weekly_hours * week_share(week, self.start, self.end)

    def unavailable(self, week: date) -> float:
        lost = sum(v.hours_per_week * week_share(week, v.start, v.end) for v in self.leave)
        return min(lost, self.scheduled(week))

    def available(self, week: date) -> float:
        return self.scheduled(week) - self.unavailable(week)


@dataclass
class Assignment:
    project_id: int
    employee_id: int
    weekly_hours: float
    start: date
    end: date
    role: str = ""


@dataclass
class PlannedTask:
    id: int
    project_id: int
    assignee_id: int
    title: str
    remaining_hours: float
    start: date | None
    due: date | None


@dataclass
class ProjectFacts:
    id: int
    code: str
    name: str
    department_id: int
    department: str
    status: str
    owner_id: int | None = None
    owner: str | None = None
    objective_id: int | None = None
    objective: str | None = None
    start: date | None = None
    target: date | None = None
    completed: date | None = None
    last_update: date | None = None
    next_action: str = ""
    success_metrics: str = ""
    blockers: str = ""
    mandatory: bool = False
    estimated_hours: float | None = None
    actual_hours: float = 0
    progress: float | None = None
    tasks: int = 0
    tasks_done: int = 0
    tasks_overdue: int = 0
    milestones: int = 0
    milestones_missed: int = 0
    approved_budget: float | None = None
    requested_budget: float | None = None
    actual_cost: float = 0
    committed_cost: float = 0
    remaining_cost: float | None = None
    eac: float | None = None
    revenue: float | None = None
    revenue_expected: bool = False
    scores: dict[str, int] = field(default_factory=dict)
    score: float | None = None
    recommendation: str | None = None
    override: str | None = None
    skills: dict[str, float] = field(default_factory=dict)
    depends_on: list[int] = field(default_factory=list)
    finance_visible: bool = True
    hypothetical: bool = False
    must_include: bool = False

    @property
    def is_committed(self) -> bool:
        return self.status in COMMITTED

    @property
    def forward_cost(self) -> float | None:
        """Money still needed to finish. None when nobody has estimated it."""
        if self.remaining_cost is not None:
            return max(self.remaining_cost, self.committed_cost)
        budget = self.approved_budget if self.approved_budget is not None else self.requested_budget
        return None if budget is None else max(budget - self.actual_cost, 0)

    @property
    def remaining_hours(self) -> float | None:
        if self.estimated_hours is None:
            return None
        return max(self.estimated_hours - self.actual_hours, 0)

    def window(self, today: date) -> tuple[date, date] | None:
        """Dates over which the remaining work is spread."""
        if self.start is None and self.target is None:
            return None
        start = max(self.start or today, today)
        end = self.target or start
        if end < start + timedelta(weeks=1):
            end = start + timedelta(weeks=RECOVERY_WEEKS if end < today else 1)
        return start, end

    def weekly_need(self, today: date) -> float | None:
        window = self.window(today)
        if window is None or self.remaining_hours is None:
            return None
        return self.remaining_hours / max(workdays(*window) / 5, 1)

    def planned_progress(self, today: date) -> float | None:
        if not self.start or not self.target or self.target <= self.start:
            return None
        return min(max((today - self.start).days / (self.target - self.start).days, 0), 1)

    def is_overdue(self, today: date) -> bool:
        return self.status in OPEN_FOR_WORK and self.target is not None and self.target < today

    def days_since_update(self, today: date) -> int | None:
        return (today - self.last_update).days if self.last_update else None


@dataclass
class Portfolio:
    today: date
    projects: list[ProjectFacts]
    people: list[Person]
    assignments: list[Assignment]
    tasks: list[PlannedTask]
    settings: dict = field(default_factory=lambda: dict(DEFAULT_SETTINGS))

    def project(self, project_id: int) -> ProjectFacts | None:
        return next((p for p in self.projects if p.id == project_id), None)

    def person(self, employee_id: int) -> Person | None:
        return next((p for p in self.people if p.id == employee_id), None)

    def weeks(self, count: int | None = None, start: date | None = None) -> list[date]:
        first = monday(start or self.today)
        return [first + timedelta(weeks=i) for i in range(count or int(self.settings["horizon_weeks"]))]

    @property
    def committed(self) -> list[ProjectFacts]:
        return [p for p in self.projects if p.is_committed]
