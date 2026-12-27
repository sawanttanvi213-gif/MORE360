"""All tables. Grouped as in docs/appendix/11-entity-relationship-diagram.md."""
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Day, Hours, LongText, Money, Name, Pk, Tenant, choice, ref

PROJECT_STATUSES = ["Proposed", "Under Evaluation", "Approved", "Active", "On Hold", "Completed", "Cancelled", "Archived"]
TASK_STATUSES = ["To Do", "In Progress", "Blocked", "Done"]
COST_CATEGORIES = ["Personnel", "Contractors", "Materials", "Venue & Events", "Advertising", "Software", "Travel", "Professional Services", "Other"]


# ---------------------------------------------------------------- tenancy and access
class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("id", "data_origin", name="uq_organizations_origin"),
        CheckConstraint("data_origin IN ('synthetic','operational')", name="origin"),
        CheckConstraint("data_origin = 'synthetic' OR as_of_date IS NULL", name="only_demo_is_pinned"),
    )
    id: Mapped[Pk]
    name: Mapped[Name]
    data_origin: Mapped[str] = mapped_column(String(20))
    as_of_date: Mapped[date | None] = mapped_column(Date)


class Role(Base):
    __tablename__ = "roles"
    key: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[Name]
    permissions: Mapped[list] = mapped_column(JSON)


class User(Tenant, Base):
    __tablename__ = "users"
    __extra_args__ = (UniqueConstraint("email"),)
    email: Mapped[Name]
    name: Mapped[Name]
    role: Mapped[str] = mapped_column(ForeignKey("roles.key"))
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    auth_subject: Mapped[str | None] = mapped_column(String(64), unique=True)
    department_id: Mapped[int | None] = ref("departments", nullable=True)
    employee_id: Mapped[int | None] = ref("employees", nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(default=1)
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OrgSetting(Tenant, Base):
    __tablename__ = "org_settings"
    __extra_args__ = (UniqueConstraint("org_id", "key", name="uq_org_settings_key"),)
    key: Mapped[str] = mapped_column(String(60))
    value: Mapped[dict] = mapped_column(JSON)


class AuditLog(Tenant, Base):
    __tablename__ = "audit_logs"
    user_id: Mapped[int | None] = ref("users", nullable=True)
    user_name: Mapped[Name]
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(60), index=True)
    entity_id: Mapped[int | None]
    project_id: Mapped[int | None] = mapped_column(index=True)
    summary: Mapped[LongText]
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
    occurred_on: Mapped[Day]


# ---------------------------------------------------------------- people
class Department(Tenant, Base):
    __tablename__ = "departments"
    __extra_args__ = (UniqueConstraint("org_id", "code", name="uq_departments_code"),)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[Name]
    description: Mapped[LongText]


class Employee(Tenant, Base):
    __tablename__ = "employees"
    __extra_args__ = (
        UniqueConstraint("org_id", "code", name="uq_employees_code"),
        CheckConstraint("weekly_hours >= 0 AND weekly_hours <= 80", name="weekly_hours"),
    )
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[Name]
    title: Mapped[Name]
    department_id: Mapped[int] = ref("departments")
    employment_type: Mapped[str] = choice("Employee", "Contractor", "Intern", default="Employee")
    weekly_hours: Mapped[Hours]
    working_days: Mapped[str] = mapped_column(String(40), default="Mon-Fri")
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class EmployeeRate(Tenant, Base):
    """Internal hourly cost. Separate so row policy can restrict it to organization-wide finance access."""
    __tablename__ = "employee_rates"
    __extra_args__ = (UniqueConstraint("employee_id"), CheckConstraint("hourly_cost >= 0", name="cost"))
    employee_id: Mapped[int] = ref("employees", ondelete="CASCADE")
    hourly_cost: Mapped[Money]


class Skill(Tenant, Base):
    __tablename__ = "skills"
    __extra_args__ = (UniqueConstraint("org_id", "name", name="uq_skills_name"),)
    name: Mapped[Name]


class EmployeeSkill(Tenant, Base):
    __tablename__ = "employee_skills"
    __extra_args__ = (UniqueConstraint("employee_id", "skill_id", name="uq_employee_skills_pair"), CheckConstraint("level BETWEEN 1 AND 5", name="level"))
    employee_id: Mapped[int] = ref("employees", ondelete="CASCADE")
    skill_id: Mapped[int] = ref("skills", ondelete="CASCADE")
    level: Mapped[int] = mapped_column(default=3)


class ResourceAvailability(Tenant, Base):
    """Planned leave and other time away."""
    __tablename__ = "resource_availability"
    __extra_args__ = (CheckConstraint("end_date >= start_date", name="dates"), CheckConstraint("hours_per_week > 0", name="hours"))
    employee_id: Mapped[int] = ref("employees", ondelete="CASCADE")
    start_date: Mapped[Day]
    end_date: Mapped[Day]
    hours_per_week: Mapped[Hours]
    reason: Mapped[str] = choice("Annual leave", "Training", "Public holiday", "Other", default="Annual leave")


# ---------------------------------------------------------------- projects and work
class StrategicObjective(Tenant, Base):
    __tablename__ = "strategic_objectives"
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[Name]
    description: Mapped[LongText]
    priority: Mapped[int] = mapped_column(default=3)


class Project(Tenant, Base):
    __tablename__ = "projects"
    __extra_args__ = (
        UniqueConstraint("org_id", "code", name="uq_projects_code"),
        CheckConstraint("target_date IS NULL OR start_date IS NULL OR target_date >= start_date", name="dates"),
        CheckConstraint("estimated_hours IS NULL OR estimated_hours >= 0", name="hours"),
    )
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[Name]
    description: Mapped[LongText]
    business_objective: Mapped[LongText]
    department_id: Mapped[int] = ref("departments")
    owner_id: Mapped[int | None] = ref("employees", nullable=True)
    sponsor_id: Mapped[int | None] = ref("employees", nullable=True)
    objective_id: Mapped[int | None] = ref("strategic_objectives", nullable=True)
    status: Mapped[str] = choice(*PROJECT_STATUSES, default="Proposed")
    status_before_archive: Mapped[str | None] = mapped_column(String(40))
    start_date: Mapped[date | None]
    target_date: Mapped[date | None]
    completed_date: Mapped[date | None]
    estimated_hours: Mapped[float | None]
    expected_impact: Mapped[LongText]
    success_metrics: Mapped[LongText]
    blockers: Mapped[LongText]
    next_action: Mapped[LongText]
    next_action_date: Mapped[date | None]
    progress_method: Mapped[str] = choice("Blended", "Tasks", "Milestones", default="Blended")
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)
    last_update: Mapped[date | None]

    department: Mapped[Department] = relationship(lazy="joined")
    owner: Mapped[Employee | None] = relationship(foreign_keys=[owner_id], lazy="joined")


class ProjectAssignment(Tenant, Base):
    __tablename__ = "project_assignments"
    __extra_args__ = (CheckConstraint("weekly_hours > 0", name="hours"), CheckConstraint("end_date >= start_date", name="dates"))
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    employee_id: Mapped[int] = ref("employees")
    role: Mapped[Name]
    weekly_hours: Mapped[Hours]
    start_date: Mapped[Day]
    end_date: Mapped[Day]


class ProjectSkillNeed(Tenant, Base):
    """Share of the project's effort that needs each skill. Shares are normalized when used."""
    __tablename__ = "project_skill_needs"
    __extra_args__ = (UniqueConstraint("project_id", "skill_id", name="uq_project_skill_needs_pair"), CheckConstraint("effort_share > 0 AND effort_share <= 1", name="share"))
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    skill_id: Mapped[int] = ref("skills")
    effort_share: Mapped[float] = mapped_column(Float)


class ProjectDependency(Tenant, Base):
    __tablename__ = "project_dependencies"
    __extra_args__ = (
        UniqueConstraint("project_id", "depends_on_id", name="uq_project_dependencies_pair"),
        CheckConstraint("project_id <> depends_on_id", name="not_self"),
    )
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    depends_on_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    note: Mapped[LongText]


class Milestone(Tenant, Base):
    __tablename__ = "milestones"
    __extra_args__ = (CheckConstraint("weight > 0", name="weight"),)
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    name: Mapped[Name]
    due_date: Mapped[Day]
    completed_date: Mapped[date | None]
    weight: Mapped[float] = mapped_column(default=1)
    is_critical: Mapped[bool] = mapped_column(Boolean, default=False)


class Task(Tenant, Base):
    __tablename__ = "tasks"
    __extra_args__ = (CheckConstraint("estimated_hours IS NULL OR estimated_hours >= 0", name="hours"),)
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    parent_id: Mapped[int | None] = ref("tasks", nullable=True, ondelete="CASCADE")
    meeting_id: Mapped[int | None] = ref("meeting_notes", nullable=True, ondelete="SET NULL")
    title: Mapped[Name]
    description: Mapped[LongText]
    assignee_id: Mapped[int | None] = ref("employees", nullable=True)
    status: Mapped[str] = choice(*TASK_STATUSES, default="To Do")
    priority: Mapped[str] = choice("Low", "Medium", "High", "Critical", default="Medium")
    start_date: Mapped[date | None]
    due_date: Mapped[date | None] = mapped_column(index=True)
    completed_date: Mapped[date | None]
    estimated_hours: Mapped[float | None]
    recurrence: Mapped[str] = choice("None", "Weekly", "Monthly", "Quarterly", default="None")
    blocker: Mapped[LongText]
    link: Mapped[LongText]


class TaskDependency(Tenant, Base):
    __tablename__ = "task_dependencies"
    __extra_args__ = (UniqueConstraint("task_id", "depends_on_id", name="uq_task_dependencies_pair"), CheckConstraint("task_id <> depends_on_id", name="not_self"))
    task_id: Mapped[int] = ref("tasks", ondelete="CASCADE")
    depends_on_id: Mapped[int] = ref("tasks", ondelete="CASCADE")


class TaskComment(Tenant, Base):
    __tablename__ = "task_comments"
    task_id: Mapped[int] = ref("tasks", ondelete="CASCADE")
    author: Mapped[Name]
    body: Mapped[LongText]
    posted_on: Mapped[Day]


class TimeEntry(Tenant, Base):
    __tablename__ = "time_entries"
    __extra_args__ = (CheckConstraint("hours > 0 AND hours <= 24", name="hours"),)
    employee_id: Mapped[int] = ref("employees")
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    task_id: Mapped[int | None] = ref("tasks", nullable=True, ondelete="SET NULL")
    entry_date: Mapped[date] = mapped_column(Date, index=True)
    hours: Mapped[Hours]
    note: Mapped[LongText]


# ---------------------------------------------------------------- money
class ProjectFinancial(Tenant, Base):
    __tablename__ = "project_financials"
    __extra_args__ = (UniqueConstraint("project_id"), CheckConstraint("coalesce(requested_budget,0) >= 0 AND coalesce(remaining_cost,0) >= 0", name="amounts"))
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    requested_budget: Mapped[Money | None]
    remaining_cost: Mapped[Money | None]
    revenue_expected: Mapped[bool] = mapped_column(Boolean, default=False)


class FundingSource(Tenant, Base):
    __tablename__ = "funding_sources"
    name: Mapped[Name]
    source_type: Mapped[str] = choice("Grant", "Donation", "Operating revenue", "Sponsorship", "Reserve", default="Grant")
    total_amount: Mapped[Money]
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]


class Budget(Tenant, Base):
    """Approved budget lines. A project's approved budget is the sum of its lines."""
    __tablename__ = "budgets"
    __extra_args__ = (CheckConstraint("amount >= 0", name="amount"),)
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    category: Mapped[str] = choice(*COST_CATEGORIES)
    amount: Mapped[Money]
    funding_source_id: Mapped[int | None] = ref("funding_sources", nullable=True)
    approved_on: Mapped[Day]


class Expense(Tenant, Base):
    __tablename__ = "expenses"
    __extra_args__ = (CheckConstraint("amount > 0", name="amount"), UniqueConstraint("org_id", "reference", name="uq_expenses_reference"))
    reference: Mapped[str] = mapped_column(String(40))
    project_id: Mapped[int] = ref("projects")
    category: Mapped[str] = choice(*COST_CATEGORIES)
    description: Mapped[Name]
    amount: Mapped[Money]
    expense_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = choice("Actual", "Committed", default="Actual")
    funding_source_id: Mapped[int | None] = ref("funding_sources", nullable=True)


class Revenue(Tenant, Base):
    __tablename__ = "revenues"
    __extra_args__ = (CheckConstraint("amount > 0", name="amount"),)
    project_id: Mapped[int] = ref("projects")
    description: Mapped[Name]
    amount: Mapped[Money]
    received_on: Mapped[Day]


# ---------------------------------------------------------------- decisions
class EvaluationCriterion(Tenant, Base):
    __tablename__ = "evaluation_criteria"
    __extra_args__ = (UniqueConstraint("org_id", "key", name="uq_evaluation_criteria_key"), CheckConstraint("weight BETWEEN 0 AND 1", name="weight"))
    key: Mapped[str] = mapped_column(String(40))
    name: Mapped[Name]
    weight: Mapped[float]
    rubric: Mapped[dict] = mapped_column(JSON)
    position: Mapped[int] = mapped_column(default=0)


class ProjectEvaluation(Tenant, Base):
    __tablename__ = "project_evaluations"
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    evaluator: Mapped[Name]
    evaluated_on: Mapped[Day]
    note: Mapped[LongText]
    weights: Mapped[dict] = mapped_column(JSON)
    priority_score: Mapped[float | None]
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)


class EvaluationScore(Tenant, Base):
    __tablename__ = "evaluation_scores"
    __extra_args__ = (UniqueConstraint("evaluation_id", "criterion_key", name="uq_evaluation_scores_pair"), CheckConstraint("score BETWEEN 1 AND 5", name="range"))
    evaluation_id: Mapped[int] = ref("project_evaluations", ondelete="CASCADE")
    criterion_key: Mapped[str] = mapped_column(String(40))
    score: Mapped[int]
    evidence: Mapped[LongText]


class ScoreOverride(Tenant, Base):
    __tablename__ = "score_overrides"
    __extra_args__ = (CheckConstraint("length(justification) >= 20", name="justification"),)
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    recommendation: Mapped[str] = choice("Prioritize", "Proceed with Conditions", "Reassess", "Defer")
    justification: Mapped[LongText]
    decided_by: Mapped[Name]
    decided_on: Mapped[Day]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Scenario(Tenant, Base):
    __tablename__ = "scenarios"
    name: Mapped[Name]
    description: Mapped[LongText]
    status: Mapped[str] = choice("Draft", "Applied", "Discarded", default="Draft")
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    results: Mapped[dict | None] = mapped_column(JSON)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[Name]
    approved_by: Mapped[str | None] = mapped_column(String(200))
    approved_on: Mapped[date | None]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ScenarioAssumption(Tenant, Base):
    __tablename__ = "scenario_assumptions"
    scenario_id: Mapped[int] = ref("scenarios", ondelete="CASCADE")
    position: Mapped[int] = mapped_column(default=0)
    kind: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict] = mapped_column(JSON)


class PortfolioRecommendation(Tenant, Base):
    __tablename__ = "portfolio_recommendations"
    name: Mapped[Name]
    settings: Mapped[dict] = mapped_column(JSON)
    results: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = choice("Pending", "Approved", "Rejected", default="Pending")
    created_by: Mapped[Name]
    decided_by: Mapped[str | None] = mapped_column(String(200))
    decided_on: Mapped[date | None]


class Decision(Tenant, Base):
    __tablename__ = "decisions"
    title: Mapped[Name]
    context: Mapped[LongText]
    recommendation: Mapped[LongText]
    status: Mapped[str] = choice("Pending", "Approved", "Rejected", "Deferred", default="Pending")
    outcome: Mapped[LongText]
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="CASCADE")
    scenario_id: Mapped[int | None] = ref("scenarios", nullable=True, ondelete="SET NULL")
    raised_on: Mapped[Day]
    due_date: Mapped[date | None]
    decided_by: Mapped[str | None] = mapped_column(String(200))
    decided_on: Mapped[date | None]


# ---------------------------------------------------------------- measurement
class Kpi(Tenant, Base):
    __tablename__ = "kpis"
    name: Mapped[Name]
    definition: Mapped[LongText]
    formula: Mapped[LongText]
    unit: Mapped[str] = mapped_column(String(20), default="")
    baseline: Mapped[float | None]
    target: Mapped[float | None]
    benchmark: Mapped[float | None]
    benchmark_source: Mapped[LongText]
    direction: Mapped[str] = choice("Higher is better", "Lower is better", default="Higher is better")
    frequency: Mapped[str] = choice("Monthly", "Quarterly", "Annually", default="Monthly")
    owner_id: Mapped[int | None] = ref("employees", nullable=True)
    data_source: Mapped[LongText]
    department_id: Mapped[int | None] = ref("departments", nullable=True)
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    objective_id: Mapped[int | None] = ref("strategic_objectives", nullable=True)


class KpiObservation(Tenant, Base):
    __tablename__ = "kpi_observations"
    __extra_args__ = (UniqueConstraint("kpi_id", "period", name="uq_kpi_observations_period"),)
    kpi_id: Mapped[int] = ref("kpis", ondelete="CASCADE")
    period: Mapped[Day]
    value: Mapped[float]
    note: Mapped[LongText]


class ImpactRecord(Tenant, Base):
    """One line of a results chain: input, activity, output, outcome or long-term impact."""
    __tablename__ = "impact_records"
    project_id: Mapped[int] = ref("projects", ondelete="CASCADE")
    level: Mapped[str] = choice("Input", "Activity", "Output", "Outcome", "Long-term impact")
    name: Mapped[Name]
    target: Mapped[float | None]
    actual: Mapped[float | None]
    unit: Mapped[str] = mapped_column(String(40), default="")
    evidence: Mapped[LongText]
    evidence_type: Mapped[str] = choice("Recorded count", "Self-reported survey", "Observed change", "Not yet measured", default="Recorded count")


# ---------------------------------------------------------------- youth entrepreneurship
class Program(Tenant, Base):
    """One cohort of a program."""
    __tablename__ = "programs"
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    name: Mapped[Name]
    cohort: Mapped[Name]
    start_date: Mapped[Day]
    end_date: Mapped[Day]
    weeks: Mapped[int] = mapped_column(default=6)
    capacity: Mapped[int] = mapped_column(default=30)
    objectives: Mapped[LongText]


class ProgramTeam(Tenant, Base):
    __tablename__ = "program_teams"
    program_id: Mapped[int] = ref("programs", ondelete="CASCADE")
    name: Mapped[Name]
    venture: Mapped[Name]
    budget: Mapped[Money]
    spent: Mapped[Money]
    project_completed: Mapped[bool] = mapped_column(Boolean, default=False)


class Participant(Tenant, Base):
    """Pseudonymous by design: there is no column for a name, contact detail or date of birth."""
    __tablename__ = "participants"
    __extra_args__ = (UniqueConstraint("org_id", "pseudonym", name="uq_participants_pseudonym"),)
    pseudonym: Mapped[str] = mapped_column(String(30))
    program_id: Mapped[int] = ref("programs", ondelete="CASCADE")
    team_id: Mapped[int | None] = ref("program_teams", nullable=True, ondelete="SET NULL")
    enrolled_on: Mapped[Day]
    status: Mapped[str] = choice("Enrolled", "Completed", "Withdrawn", default="Enrolled")


class Attendance(Tenant, Base):
    __tablename__ = "attendance"
    __extra_args__ = (UniqueConstraint("participant_id", "week", name="uq_attendance_week"),)
    participant_id: Mapped[int] = ref("participants", ondelete="CASCADE")
    week: Mapped[int]
    session: Mapped[Name]
    attended: Mapped[bool]
    participated: Mapped[bool] = mapped_column(Boolean, default=False)


class Deliverable(Tenant, Base):
    __tablename__ = "deliverables"
    team_id: Mapped[int] = ref("program_teams", ondelete="CASCADE")
    week: Mapped[int]
    name: Mapped[Name]
    status: Mapped[str] = choice("Not started", "Submitted", "Accepted", "Late", default="Not started")


class Survey(Tenant, Base):
    __tablename__ = "surveys"
    __extra_args__ = (UniqueConstraint("participant_id", "phase", name="uq_surveys_phase"), CheckConstraint("knowledge_score BETWEEN 0 AND 100", name="score"))
    participant_id: Mapped[int] = ref("participants", ondelete="CASCADE")
    phase: Mapped[str] = choice("Pre", "Post")
    knowledge_score: Mapped[float]
    confidence: Mapped[int | None]
    satisfaction: Mapped[int | None]
    feedback: Mapped[LongText]


# ---------------------------------------------------------------- community development
class Partner(Tenant, Base):
    __tablename__ = "partners"
    name: Mapped[Name]
    partner_type: Mapped[str] = choice("Community", "Education", "Business", "Government", "Energy", default="Community")
    department_id: Mapped[int | None] = ref("departments", nullable=True)
    status: Mapped[str] = choice("Prospective", "Active", "Paused", default="Active")
    contribution: Mapped[LongText]


class CommunityEvent(Tenant, Base):
    __tablename__ = "community_events"
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    partner_id: Mapped[int | None] = ref("partners", nullable=True, ondelete="SET NULL")
    name: Mapped[Name]
    event_date: Mapped[Day]
    status: Mapped[str] = choice("Planned", "Held", "Cancelled", default="Planned")
    volunteers: Mapped[int] = mapped_column(default=0)
    volunteer_hours: Mapped[Hours] = mapped_column(default=0)
    beneficiaries: Mapped[int] = mapped_column(default=0)
    target_beneficiaries: Mapped[int] = mapped_column(default=0)
    outcome: Mapped[LongText]


# ---------------------------------------------------------------- marketing
SOCIAL_CHANNELS = ("LinkedIn", "YouTube", "Instagram", "TikTok")  # The pages MORE runs. Adding one also needs a migration, see 0005.


class Campaign(Tenant, Base):
    __tablename__ = "campaigns"
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    program_id: Mapped[int | None] = ref("programs", nullable=True, ondelete="SET NULL")
    name: Mapped[Name]
    channel: Mapped[str] = choice(*SOCIAL_CHANNELS)
    objective: Mapped[LongText]
    status: Mapped[str] = choice("Planned", "Live", "Completed", "Paused", default="Planned")
    start_date: Mapped[Day]
    end_date: Mapped[Day]
    budget: Mapped[Money]
    ad_spend: Mapped[Money]
    other_spend: Mapped[Money]
    impressions: Mapped[int] = mapped_column(default=0)
    reach: Mapped[int] = mapped_column(default=0)
    engagements: Mapped[int] = mapped_column(default=0)
    clicks: Mapped[int] = mapped_column(default=0)
    landing_visits: Mapped[int] = mapped_column(default=0)
    registrations: Mapped[int] = mapped_column(default=0)
    enrollments: Mapped[int] = mapped_column(default=0)
    target_registrations: Mapped[int | None]
    attributed_revenue: Mapped[Money | None]


class MarketingPost(Tenant, Base):
    __tablename__ = "marketing_posts"
    campaign_id: Mapped[int | None] = ref("campaigns", nullable=True, ondelete="SET NULL")
    title: Mapped[Name]
    channel: Mapped[str] = choice(*SOCIAL_CHANNELS)
    content_type: Mapped[str] = choice("Short video", "Long video", "Image", "Carousel", "Article")
    publish_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = choice("Idea", "Draft", "Scheduled", "Published", default="Idea")
    owner_id: Mapped[int | None] = ref("employees", nullable=True)
    impressions: Mapped[int] = mapped_column(default=0)
    reach: Mapped[int] = mapped_column(default=0)
    engagements: Mapped[int] = mapped_column(default=0)
    clicks: Mapped[int] = mapped_column(default=0)


class MarketingMetric(Tenant, Base):
    """Monthly website and audience figures."""
    __tablename__ = "marketing_metrics"
    __extra_args__ = (UniqueConstraint("org_id", "period", "source", name="uq_marketing_metrics_period"),)
    period: Mapped[Day]
    source: Mapped[str] = choice("Organic search", "Social", "Paid", "Direct", "Referral")
    sessions: Mapped[int] = mapped_column(default=0)
    registrations: Mapped[int] = mapped_column(default=0)


# ---------------------------------------------------------------- real estate and green energy
class PropertyOpportunity(Tenant, Base):
    __tablename__ = "property_opportunities"
    __extra_args__ = (CheckConstraint("acquisition_cost >= 0 AND renovation_cost >= 0", name="costs"), CheckConstraint("vacancy_rate BETWEEN 0 AND 1", name="vacancy"))
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    name: Mapped[Name]
    location: Mapped[Name]
    property_type: Mapped[str] = choice("Residential", "Multi-family", "Commercial", "Mixed use", "Land")
    stage: Mapped[str] = choice("Sourced", "Screening", "Due Diligence", "Offer", "Closed", "Rejected", default="Sourced")
    acquisition_cost: Mapped[Money]
    renovation_cost: Mapped[Money]
    annual_rent: Mapped[Money]
    vacancy_rate: Mapped[float] = mapped_column(default=0.05)
    annual_operating_expenses: Mapped[Money]
    expected_sale_value: Mapped[Money | None]
    holding_years: Mapped[float] = mapped_column(default=5)
    assumptions: Mapped[LongText]


class ResearchOpportunity(Tenant, Base):
    __tablename__ = "research_opportunities"
    __extra_args__ = (CheckConstraint("implementation_cost IS NULL OR implementation_cost >= 0", name="cost"),)
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="SET NULL")
    partner_id: Mapped[int | None] = ref("partners", nullable=True, ondelete="SET NULL")
    name: Mapped[Name]
    technology: Mapped[str] = choice("Solar", "Storage", "Efficiency", "Heat pump", "EV charging", "Policy")
    stage: Mapped[str] = choice("Idea", "Researching", "Feasibility", "Recommended", "Not pursued", default="Idea")
    findings: Mapped[LongText]
    implementation_cost: Mapped[Money | None]
    annual_savings: Mapped[Money | None]
    annual_generation_kwh: Mapped[float | None]
    feasibility: Mapped[int | None]


# ---------------------------------------------------------------- website and administration
class WebPage(Tenant, Base):
    __tablename__ = "web_pages"
    title: Mapped[Name]
    path: Mapped[Name]
    owner_id: Mapped[int | None] = ref("employees", nullable=True)
    last_reviewed: Mapped[date | None]
    review_every_days: Mapped[int] = mapped_column(default=180)
    broken_links: Mapped[int] = mapped_column(default=0)
    monthly_views: Mapped[int] = mapped_column(default=0)
    load_seconds: Mapped[float | None]
    notes: Mapped[LongText]


class ContentRequest(Tenant, Base):
    __tablename__ = "content_requests"
    page_id: Mapped[int] = ref("web_pages", ondelete="CASCADE")
    request: Mapped[LongText]
    requested_by: Mapped[Name]
    requested_on: Mapped[Day]
    status: Mapped[str] = choice("Open", "In Progress", "Published", "Declined", default="Open")
    completed_on: Mapped[date | None]


class AdminItem(Tenant, Base):
    __tablename__ = "admin_items"
    title: Mapped[Name]
    item_type: Mapped[str] = choice("Recurring responsibility", "Deadline", "Internal request", "Follow-up")
    owner_id: Mapped[int | None] = ref("employees", nullable=True)
    requested_by: Mapped[str | None] = mapped_column(String(200))
    due_date: Mapped[date | None]
    recurrence: Mapped[str] = choice("None", "Weekly", "Monthly", "Quarterly", "Annually", default="None")
    status: Mapped[str] = choice("Open", "In Progress", "Done", default="Open")
    notes: Mapped[LongText]


# ---------------------------------------------------------------- shared
class Document(Tenant, Base):
    __tablename__ = "documents"
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="CASCADE")
    department_id: Mapped[int | None] = ref("departments", nullable=True)
    title: Mapped[Name]
    url: Mapped[LongText]
    category: Mapped[str] = choice("Plan", "Report", "Contract", "Policy", "Research", "Other", default="Other")
    access: Mapped[str] = choice("Organization", "Department", "Leadership", default="Organization")
    added_by: Mapped[Name]
    added_on: Mapped[Day]


class MeetingNote(Tenant, Base):
    __tablename__ = "meeting_notes"
    project_id: Mapped[int | None] = ref("projects", nullable=True, ondelete="CASCADE")
    department_id: Mapped[int | None] = ref("departments", nullable=True)
    title: Mapped[Name]
    held_on: Mapped[Day]
    attendees: Mapped[LongText]
    notes: Mapped[LongText]


class Notification(Tenant, Base):
    __tablename__ = "notifications"
    __extra_args__ = (UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_dedupe"),)
    user_id: Mapped[int] = ref("users", ondelete="CASCADE")
    rule_key: Mapped[str] = mapped_column(String(60))
    dedupe_key: Mapped[str] = mapped_column(String(200))
    severity: Mapped[str] = choice("info", "warning", "critical", default="info")
    title: Mapped[Name]
    body: Mapped[LongText]
    link: Mapped[LongText]
    notified_on: Mapped[Day]
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AutomationRule(Tenant, Base):
    __tablename__ = "automation_rules"
    __extra_args__ = (UniqueConstraint("org_id", "key", name="uq_automation_rules_key"),)
    key: Mapped[str] = mapped_column(String(60))
    name: Mapped[Name]
    description: Mapped[LongText]
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    threshold: Mapped[float | None]
    threshold_label: Mapped[str] = mapped_column(String(80), default="")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SavedView(Tenant, Base):
    __tablename__ = "saved_views"
    user_id: Mapped[int] = ref("users", ondelete="CASCADE")
    page: Mapped[str] = mapped_column(String(40))
    name: Mapped[Name]
    filters: Mapped[dict] = mapped_column(JSON)


class GeneratedReport(Tenant, Base):
    __tablename__ = "generated_reports"
    report_key: Mapped[str] = mapped_column(String(60))
    title: Mapped[Name]
    params: Mapped[dict] = mapped_column(JSON)
    generated_by: Mapped[Name]
    generated_on: Mapped[Day]


class ImportBatch(Tenant, Base):
    __tablename__ = "import_batches"
    resource: Mapped[str] = mapped_column(String(60))
    file_name: Mapped[Name]
    status: Mapped[str] = choice("Previewed", "Committed", "Discarded", default="Previewed")
    mapping: Mapped[dict] = mapped_column(JSON)
    valid_rows: Mapped[list] = mapped_column(JSON, default=list)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    row_count: Mapped[int] = mapped_column(default=0)
    valid_count: Mapped[int] = mapped_column(default=0)
    duplicate_count: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[Name]
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
