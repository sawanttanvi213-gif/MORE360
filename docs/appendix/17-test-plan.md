# Test Plan

## Levels

| Level | Tool | Covers |
|---|---|---|
| Calculation | Pytest, `test_analytics.py` | Formulas, optimizer limits, forecasts, missing and zero values |
| Workflow | Pytest, `test_workflows.py`, real PostgreSQL | API, permissions, row policies, imports, reports, assistant |
| Component | Vitest | Shared interface parts and formatting |
| End to end | Playwright | The 14-step demonstration, workflows, exports, navigation, widths, accessibility |
| User acceptance | People, [checklist](18-uat-checklist.md) | Whether it fits the work. **Not started** |

## Requirements from the brief

| # | Must hold | Test |
|---|---|---|
| 1 | A new project updates the dashboard | `new_project_updates_dashboard` |
| 2 | Assigning tasks changes workload | `assigning_a_task_changes_workload` |
| 3 | An expense updates budget utilization | `expense_updates_budget_utilization` |
| 4 | Milestones update progress | `milestones_and_tasks_drive_progress` |
| 5 | Weights recalculate rankings | `weights_change_ranking_and_are_validated` |
| 6 | Optimization respects capacity and budget | `optimizer_respects_budget`, `optimizer_respects_weekly_capacity_and_skills` |
| 7 | Scenarios do not change baseline data | `scenarios_never_touch_live_records` |
| 8 | Reports reconcile with records | `reports_reconcile_with_source_records` |
| 9 | Restricted information stays restricted | `role_restrictions`, `row_level_security_holds_without_the_api` |
| 10 | Synthetic records cannot enter the organization workspace | `synthetic_rows_cannot_enter_the_organization_workspace` |
| 11 | Invalid imports are explained | `import_preview_validation_and_commit`, `import_rejects_unusable_files` |
| 12 | Works without an OpenAI key | `assistant_offline_answers_with_real_records`; every run uses no key |
| 13 | Empty data gives no misleading conclusions | `empty_workspace_makes_no_claims` |
| 14 | Navigation, filters and exports work | Playwright `navigation`, `workflows`; `every_report_exports` |
| 15 | Missing values and zero denominators | `safe_division_reports_missing_instead_of_zero`, `zero_and_missing_budgets` |
| 16 | No circular dependencies | `circular_dependencies_are_rejected`, `cycle_detection` |
| 17 | Layouts at desktop, tablet and phone widths | Playwright `navigation` and `branding` at four widths |
| 18 | History follows date filters | `date_filters_change_history` |
| 19 | Infeasible optimization is handled | `infeasible_plan_is_explained` |
| 20 | Recommendations cite real records | `assistant_offline_answers_with_real_records`, `every_insight_is_complete` |

## Running the tests

See the [README](../../README.md#tests). Workflow tests rebuild the database named in `TEST_DATABASE_URL` and refuse a name without “test”. **Browser tests rebuild the demonstration workspace** and change it.

## Not covered

Load, live Supabase, live OpenAI, a real webhook receiver, hosted deployment, screen readers, and browsers other than Chrome.
