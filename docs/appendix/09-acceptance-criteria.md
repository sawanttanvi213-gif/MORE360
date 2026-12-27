# Acceptance Criteria

The last column names the automated check. Results are in [BUILD_STATUS.md](../../BUILD_STATUS.md). Files: `W` is `backend/tests/test_workflows.py`, `A` is `backend/tests/test_analytics.py`, `E` is `frontend/e2e/`.

| Story | Given, when, then | Check |
|---|---|---|
| US-1 | Given active projects, when I open the overview, then at most five headline measures and a severity-ordered list of issues are shown | E demo, navigation |
| US-1 | Given an empty workspace, then no issue, rate or percentage is invented | W `empty_workspace_makes_no_claims` |
| US-2 | Every issue has evidence, impact, action and a link | W `every_insight_is_complete` |
| US-3 | When weights change, then scores and ranks change. Weights that do not add to 100% are refused | W `weights_change_ranking_and_are_validated` |
| US-3 | A project with a missing score is listed as not ranked, without a score | W `incomplete_evaluation_has_no_score` |
| US-4 | An override needs a written reason, only the executive can make it, and history is kept | W `override_needs_justification_and_keeps_history` |
| US-5 | A scenario leaves live records unchanged until approved | W `scenarios_never_touch_live_records` |
| US-5 | A plan that does not fit is reported with its shortages | W `optimizer_limits_and_infeasibility` |
| US-6 | Only the executive can apply a scenario | W `only_the_executive_can_apply_a_scenario` |
| US-6 | The decision report compares with the plan as it was before the decision | W `decision_report_keeps_the_plan_that_was_decided_on` |
| US-7 | Sensitivity results are the same on every run | A `sensitivity_is_reproducible` |
| US-8 | Each deferred project has a reason | W `optimizer_limits_and_infeasibility` |
| US-9 | Invalid rows are listed with row number and reason. Nothing is saved before confirmation | W `import_preview_validation_and_commit` |
| US-10 | Report totals equal the sum of source records | W `reports_reconcile_with_source_records` |
| US-11 | Assigning a task raises that person's planned hours | W `assigning_a_task_changes_workload` |
| US-12 | Recording an expense raises budget utilization | W `expense_updates_budget_utilization` |
| US-13 | A proposal cannot become active without evaluation and approval | W `proposal_cannot_skip_evaluation` |
| US-14 | In the organization workspace, participant records are refused until the privacy review is recorded | W `participant_records_need_a_recorded_privacy_review` |
| US-15 | Cohorts are compared from aggregated results | E navigation |
| US-16 | An employee can change only their own tasks | W `employee_can_update_only_own_tasks` |
| US-18 | Restricted tables return no rows for a viewer, even with a direct query | W `row_level_security_holds_without_the_api` |
| US-19 | Changes appear in the audit trail, without amounts | W `audit_trail_hides_money` |
| US-20 | The database refuses a synthetic row in the organization workspace | W `synthetic_rows_cannot_enter_the_organization_workspace` |

US-17 is covered by the browser test for tasks (E workflows).
