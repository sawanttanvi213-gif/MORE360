# Architecture plan and implementation checklist

Written before implementation. `BUILD_STATUS.md` records what was actually built.

## Shape

A modular monolith: one Next.js frontend, one FastAPI backend, one PostgreSQL database.

```
Browser ──/api/*──> Next.js (rewrites) ──> FastAPI ──> PostgreSQL
                                            │ api/        HTTP, permissions, validation
                                            │ services/   workflows that read and write records
                                            │ analytics/  pure calculation, no database access
                                            └ models/     SQLAlchemy tables
```

The rule that keeps it honest: **every number is calculated in `analytics/` or in a SQL view.**
Pages, reports, alerts, scenarios and the assistant call the same functions, so they cannot disagree.

## Decisions

| Decision | Reason |
|---|---|
| Live portfolio is loaded into an in-memory `Portfolio` snapshot; scenarios change a copy | A scenario physically cannot modify live records |
| `(org_id, data_origin)` is a composite foreign key to `organizations` on every tenant table | The database itself rejects synthetic rows in the organization workspace |
| Row-level security; each transaction runs as the `more360_app` role with the user's context | A missed check in Python still cannot leak rows. Works the same way on Supabase |
| Budgets, expenses and pay rates live in their own tables | Financial restriction can be enforced by row policy rather than by hiding columns |
| Metadata-driven records engine for department entities | Seven workspaces share one CRUD, form, import and validation path |
| Demo workspace has a pinned `as_of_date` | Demo situations stay true whenever the demo is opened |
| SciPy `milp` (HiGHS) | Open source, no licence, solves this problem size in under a second |
| Assistant selects from approved tools; numbers never come from the model | Grounded, and identical with or without an API key |

## Database groups

- **Tenancy and access**: organizations, users, roles, audit_logs, org_settings
- **People**: departments, employees, employee_rates, skills, employee_skills, resource_availability
- **Work**: strategic_objectives, projects, project_assignments, project_skill_needs, project_dependencies, tasks, task_dependencies, task_comments, milestones, time_entries
- **Money**: project_financials, budgets, expenses, funding_sources, revenues
- **Decisions**: evaluation_criteria, project_evaluations, evaluation_scores, score_overrides, scenarios, scenario_assumptions, portfolio_recommendations, decisions
- **Measurement**: kpis, kpi_observations, impact_records
- **Departments**: programs, program_teams, participants, attendance, deliverables, surveys, community_events, partners, campaigns, marketing_posts, marketing_metrics, property_opportunities, research_opportunities, web_pages, content_requests, admin_items
- **Shared**: documents, meeting_notes, notifications, automation_rules, saved_views, import_batches
- **`analytics` schema**: star-schema views (dim_date, dim_project, dim_department, dim_employee, fact_*) and reporting views

## Checklist

1. Foundation: schema, migrations, RLS, auth, design system, navigation, seed
2. Operations: projects, tasks, milestones, people, imports
3. Intelligence: overview, finance, performance, capacity, SQL views
4. Decisions: prioritization, sensitivity, optimization, scenarios
5. Department workspaces
6. Assistant, early warnings, forecasting, reports, notifications
7. Verification, documentation, deployment files
