"""Row-level security, the restricted application role, and the analytics schema.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
from app.core.config import get_settings

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Frozen on purpose: a migration must not change meaning when the models change later.
TENANT_TABLES = """users org_settings audit_logs departments employees employee_rates skills employee_skills
resource_availability strategic_objectives projects project_assignments project_skill_needs project_dependencies milestones
tasks task_dependencies task_comments time_entries project_financials funding_sources budgets expenses revenues
evaluation_criteria project_evaluations evaluation_scores score_overrides scenarios scenario_assumptions
portfolio_recommendations decisions kpis kpi_observations impact_records programs program_teams participants attendance
deliverables surveys partners community_events campaigns marketing_posts marketing_metrics property_opportunities
research_opportunities web_pages content_requests admin_items documents meeting_notes notifications automation_rules
saved_views generated_reports import_batches""".split()

FINANCE_BY_PROJECT = ["project_financials", "budgets", "expenses", "revenues"]
FINANCE_ALL_ONLY = ["employee_rates", "scenarios", "scenario_assumptions", "portfolio_recommendations"]
PARTICIPANT_TABLES = ["participants", "attendance", "surveys"]


def setting(name: str) -> str:
    # Wrapped in a subselect so PostgreSQL evaluates it once per query, not once per row.
    return f"(SELECT current_setting('app.{name}', true))"


ORG = "(SELECT nullif(current_setting('app.org_id', true), '')::int)"
DEPT = "(SELECT nullif(current_setting('app.department_id', true), '')::int)"

VIEWS = {
    # ---- shared dimensions
    "dim_date": """
        SELECT d::date AS date_key, extract(year FROM d)::int AS year, extract(quarter FROM d)::int AS quarter,
               extract(month FROM d)::int AS month, date_trunc('month', d)::date AS month_start,
               date_trunc('week', d)::date AS week_start
        FROM generate_series('2020-01-01'::date, '2035-12-31'::date, interval '1 day') d""",
    "dim_department": "SELECT id AS department_key, org_id, code, name FROM public.departments",
    "dim_employee": """
        SELECT e.id AS employee_key, e.org_id, e.code, e.name, e.title, e.employment_type, e.department_id AS department_key,
               e.weekly_hours FROM public.employees e""",
    "dim_project": """
        SELECT p.id AS project_key, p.org_id, p.code, p.name, p.status, p.department_id AS department_key,
               p.objective_id AS objective_key, p.owner_id AS owner_key, p.start_date, p.target_date, p.completed_date
        FROM public.projects p""",
    # ---- facts
    "fact_expense": """
        SELECT e.id AS expense_key, e.org_id, e.project_id AS project_key, p.department_id AS department_key,
               e.expense_date AS date_key, e.category, e.status, e.funding_source_id AS funding_key, e.amount
        FROM public.expenses e JOIN public.projects p ON p.id = e.project_id""",
    "fact_time_entry": """
        SELECT t.id AS time_entry_key, t.org_id, t.project_id AS project_key, p.department_id AS department_key,
               t.employee_id AS employee_key, t.entry_date AS date_key, t.hours
        FROM public.time_entries t JOIN public.projects p ON p.id = t.project_id""",
    "fact_task": """
        SELECT t.id AS task_key, t.org_id, t.project_id AS project_key, p.department_id AS department_key,
               t.assignee_id AS employee_key, t.due_date AS due_date_key, t.completed_date AS completed_date_key,
               t.status, t.priority, t.estimated_hours,
               (t.completed_date IS NOT NULL AND t.due_date IS NOT NULL AND t.completed_date <= t.due_date) AS on_time
        FROM public.tasks t JOIN public.projects p ON p.id = t.project_id""",
    "fact_kpi_observation": """
        SELECT o.id AS observation_key, o.org_id, o.kpi_id AS kpi_key, k.department_id AS department_key,
               k.objective_id AS objective_key, o.period AS date_key, o.value
        FROM public.kpi_observations o JOIN public.kpis k ON k.id = o.kpi_id""",
    "fact_campaign": """
        SELECT c.id AS campaign_key, c.org_id, c.project_id AS project_key, c.channel, c.start_date AS date_key,
               c.impressions, c.reach, c.engagements, c.clicks, c.landing_visits, c.registrations, c.enrollments
        FROM public.campaigns c""",
    # ---- reporting views
    "v_project_progress": """
        WITH leaf AS (
            SELECT t.* FROM public.tasks t
            WHERE NOT EXISTS (SELECT 1 FROM public.tasks c WHERE c.parent_id = t.id)
        ), task_part AS (
            SELECT project_id, count(*) AS tasks, count(*) FILTER (WHERE status = 'Done') AS tasks_done,
                   sum(coalesce(nullif(estimated_hours, 0), 1)) FILTER (WHERE status = 'Done') AS done_weight,
                   sum(coalesce(nullif(estimated_hours, 0), 1)) AS all_weight
            FROM leaf GROUP BY project_id
        ), milestone_part AS (
            SELECT project_id, count(*) AS milestones, count(completed_date) AS milestones_done,
                   sum(weight) FILTER (WHERE completed_date IS NOT NULL) AS done_weight, sum(weight) AS all_weight
            FROM public.milestones GROUP BY project_id
        ), parts AS (
            SELECT p.id AS project_id, p.org_id, p.status, p.progress_method,
                   coalesce(t.tasks, 0) AS tasks, coalesce(t.tasks_done, 0) AS tasks_done,
                   coalesce(m.milestones, 0) AS milestones, coalesce(m.milestones_done, 0) AS milestones_done,
                   coalesce(t.done_weight, 0) / nullif(t.all_weight, 0) AS task_progress,
                   coalesce(m.done_weight, 0) / nullif(m.all_weight, 0) AS milestone_progress
            FROM public.projects p LEFT JOIN task_part t ON t.project_id = p.id
            LEFT JOIN milestone_part m ON m.project_id = p.id
        )
        SELECT *, CASE
            WHEN status = 'Completed' THEN 1
            WHEN progress_method = 'Tasks' THEN coalesce(task_progress, milestone_progress)
            WHEN progress_method = 'Milestones' THEN coalesce(milestone_progress, task_progress)
            WHEN task_progress IS NULL THEN milestone_progress
            WHEN milestone_progress IS NULL THEN task_progress
            ELSE (task_progress + milestone_progress) / 2 END AS progress
        FROM parts""",
    "v_project_financials": """
        SELECT p.id AS project_id, p.org_id, p.department_id, b.approved_budget,
               coalesce(e.actual_cost, 0) AS actual_cost, coalesce(e.committed_cost, 0) AS committed_cost,
               f.requested_budget, f.remaining_cost, coalesce(f.revenue_expected, false) AS revenue_expected, r.revenue,
               coalesce(e.actual_cost, 0) + greatest(f.remaining_cost, coalesce(e.committed_cost, 0)) AS estimate_at_completion
        FROM public.projects p
        LEFT JOIN (SELECT project_id, sum(amount) AS approved_budget FROM public.budgets GROUP BY 1) b ON b.project_id = p.id
        LEFT JOIN (SELECT project_id, sum(amount) FILTER (WHERE status = 'Actual') AS actual_cost,
                          sum(amount) FILTER (WHERE status = 'Committed') AS committed_cost
                   FROM public.expenses GROUP BY 1) e ON e.project_id = p.id
        LEFT JOIN public.project_financials f ON f.project_id = p.id
        LEFT JOIN (SELECT project_id, sum(amount) AS revenue FROM public.revenues GROUP BY 1) r ON r.project_id = p.id""",
    "v_monthly_expenditure": """
        SELECT f.org_id, d.month_start, f.department_key AS department_id, f.project_key AS project_id, f.category,
               sum(f.amount) AS amount
        FROM analytics.fact_expense f JOIN analytics.dim_date d ON d.date_key = f.date_key
        WHERE f.status = 'Actual' GROUP BY 1, 2, 3, 4, 5""",
    "v_project_hours": """
        SELECT org_id, project_key AS project_id, sum(hours) AS actual_hours, max(date_key) AS last_entry
        FROM analytics.fact_time_entry GROUP BY 1, 2""",
}

# Aggregates only. This view deliberately runs with its owner's rights so that people without access to
# participant rows can still see program results. It filters on the caller's workspace itself.
PROGRAM_OUTCOMES = """
    SELECT g.id AS program_id, g.org_id, g.project_id, g.name, g.cohort, g.start_date, g.end_date, g.weeks, g.capacity,
           p.enrolled, p.completed, p.withdrawn, a.sessions_recorded, a.sessions_attended,
           a.sessions_participated, s.paired, s.pre_score, s.post_score, s.satisfaction
    FROM public.programs g
    LEFT JOIN (SELECT program_id, count(*) AS enrolled, count(*) FILTER (WHERE status = 'Completed') AS completed,
                      count(*) FILTER (WHERE status = 'Withdrawn') AS withdrawn
               FROM public.participants GROUP BY 1) p ON p.program_id = g.id
    LEFT JOIN (SELECT p.program_id, count(*) AS sessions_recorded, count(*) FILTER (WHERE attended) AS sessions_attended,
                      count(*) FILTER (WHERE participated) AS sessions_participated
               FROM public.attendance a JOIN public.participants p ON p.id = a.participant_id GROUP BY 1) a ON a.program_id = g.id
    LEFT JOIN (SELECT p.program_id, count(*) AS paired, avg(pre.knowledge_score) AS pre_score,
                      avg(post.knowledge_score) AS post_score, avg(post.satisfaction) AS satisfaction
               FROM public.participants p
               JOIN public.surveys pre ON pre.participant_id = p.id AND pre.phase = 'Pre'
               JOIN public.surveys post ON post.participant_id = p.id AND post.phase = 'Post' GROUP BY 1) s ON s.program_id = g.id
    WHERE g.org_id = nullif(current_setting('app.org_id', true), '')::int"""

PROGRAM_ATTENDANCE = """
    SELECT p.org_id, p.program_id, a.week, count(*) AS recorded, count(*) FILTER (WHERE a.attended) AS attended
    FROM public.attendance a JOIN public.participants p ON p.id = a.participant_id
    WHERE p.org_id = nullif(current_setting('app.org_id', true), '')::int GROUP BY 1, 2, 3"""


def upgrade() -> None:
    role = get_settings().db_app_role
    op.execute(f"""DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN CREATE ROLE "{role}" NOLOGIN; END IF; END $$""")
    op.execute(f'GRANT "{role}" TO current_user')
    op.execute(f'GRANT USAGE ON SCHEMA public TO "{role}"')
    op.execute(f'GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO "{role}"')

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace ON {table} USING (org_id = {ORG}) "
            f"WITH CHECK (org_id = {ORG} AND data_origin = {setting('data_origin')})"
        )
        rights = "SELECT, INSERT" if table == "audit_logs" else "SELECT, INSERT, UPDATE, DELETE"
        op.execute(f'GRANT {rights} ON {table} TO "{role}"')

    op.execute("ALTER TABLE organizations ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY workspace ON organizations USING (id = {ORG})")
    op.execute(f'GRANT SELECT ON organizations, roles TO "{role}"')

    def restrict(table: str, condition: str) -> None:
        op.execute(f"CREATE POLICY restricted ON {table} AS RESTRICTIVE USING ({condition}) WITH CHECK ({condition})")

    fin = setting("finance_scope")
    for table in FINANCE_BY_PROJECT:
        restrict(table, f"{fin} = 'all' OR ({fin} = 'department' AND project_id IN "
                        f"(SELECT p.id FROM projects p WHERE p.department_id = {DEPT}))")
    for table in FINANCE_ALL_ONLY:
        restrict(table, f"{fin} = 'all'")
    restrict("funding_sources", f"{fin} <> 'none'")
    restrict("property_opportunities", f"{fin} = 'all' OR ({fin} = 'department' AND EXISTS "
                                       f"(SELECT 1 FROM departments d WHERE d.id = {DEPT} AND d.code = 'REALESTATE'))")
    for table in PARTICIPANT_TABLES:
        restrict(table, f"{setting('participants')} = 'yes'")
    for table in ("notifications", "saved_views"):
        restrict(table, "user_id = (SELECT nullif(current_setting('app.user_id', true), '')::int)")
    who = setting("role")
    restrict("documents", f"access = 'Organization' OR {who} = 'executive' OR (access = 'Department' AND "
                          f"({who} IN ('analyst', 'admin') OR department_id = {DEPT}))")

    op.execute("CREATE SCHEMA analytics")
    op.execute(f'GRANT USAGE ON SCHEMA analytics TO "{role}"')
    for name, sql in VIEWS.items():
        op.execute(f"CREATE VIEW analytics.{name} WITH (security_invoker = true) AS {sql}")
    op.execute(f"CREATE VIEW analytics.v_program_outcomes AS {PROGRAM_OUTCOMES}")
    op.execute(f"CREATE VIEW analytics.v_program_attendance AS {PROGRAM_ATTENDANCE}")
    op.execute(f'GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO "{role}"')


def downgrade() -> None:
    op.execute("DROP SCHEMA analytics CASCADE")
    for table in [*TENANT_TABLES, "organizations"]:
        op.execute(f"DROP POLICY IF EXISTS workspace ON {table}")
        op.execute(f"DROP POLICY IF EXISTS restricted ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
