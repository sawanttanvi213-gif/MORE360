# Functional Requirements

All are built unless the last column says otherwise. The business need behind them still has to be validated.

| ID | Requirement | Answers | Notes |
|---|---|---|---|
| FR-1.1 | Overview shows at most five headline measures | 2, 5, 9 | |
| FR-1.2 | Decisions Requiring Attention: what happened, evidence, impact, action, link | 9 | Calculated on every load |
| FR-1.3 | Filter by date, department, project, owner and status | All | Past dates rebuild the history |
| FR-2.1 | Register projects with owner, sponsor, objective, dates, budget, effort, metrics, blockers and next action | 3 | |
| FR-2.2 | Lifecycle from Proposed to Archived, with archive and restore | 1 | A proposal cannot become active without evaluation and approval |
| FR-2.3 | Table, board, timeline and calendar with search, sort, filter and saved views | 5 | |
| FR-2.4 | Project workspace with nine tabs | 5 | |
| FR-2.5 | Flag inactive, overdue, unowned, unmeasured, blocked and over-budget projects | 5, 9 | |
| FR-3.1 | Tasks, subtasks, dependencies, recurrence, comments, blockers, links, hours | 5 | Attachments are links, not uploads |
| FR-3.2 | My Workspace: today, overdue, waiting on others, workload | 9 | Needs a user linked to a person |
| FR-3.3 | Reject circular dependencies | 5 | Tasks and projects |
| FR-4.1 | Score 1 to 5 against a rubric and calculate 0 to 100 | 1 | |
| FR-4.2 | Edit weights, preview the ranking, compare projects, test sensitivity | 1 | |
| FR-4.3 | Override with a written reason and keep history | 1 | Executive Director only |
| FR-5.1 | Weekly heatmap, department load, conflicts, suggested people | 2, 3 | |
| FR-5.2 | Optimize the portfolio under budget, hours, skills, dependencies and required projects | 1, 2 | |
| FR-5.3 | Explain deferrals, limits and infeasible plans | 1, 2 | |
| FR-6.1 | Budgets, expenses, funding, commitments, forecast, variance, burn rate, waterfall | 3, 4, 5 | |
| FR-6.2 | ROI only where revenue is expected and recorded, otherwise cost-effectiveness | 4, 10 | |
| FR-7.1 | Seven department workspaces on shared data | 6 | Youth, Marketing and Real Estate are deepest |
| FR-8.1 | Objectives, KPIs, comparisons, cohorts and a results chain | 6, 10 | |
| FR-9.1 | Scenarios with ten kinds of change, compared with the live plan | 7 | Live records change only on approval |
| FR-10.1 | Rule-based warnings, spending forecast, pace-based finish dates | 5, 8 | |
| FR-10.2 | Optional delay models that switch off when data or accuracy is not enough | 5 | Both are off in the demo, by design |
| FR-11.1 | Assistant answers with metrics, sources, interpretation, action and limits | All | Offline by default |
| FR-12.1 | Ten reports with period and department, as PDF, Excel and CSV | All | |
| FR-12.2 | Eight automation rules and a notification center | 9 | Optional signed webhook |
| FR-13.1 | Import CSV and Excel with templates, mapping, validation, duplicates, preview and history | All | |
| FR-14.1 | Seven roles, user management and an audit trail | All | |
