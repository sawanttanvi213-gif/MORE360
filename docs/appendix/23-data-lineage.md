# Data Lineage

```mermaid
flowchart LR
    F[Forms] --> V[Validation]
    I[CSV or Excel] --> P[Preview and confirm] --> V
    V --> T[(Operational tables)]
    T --> W[(analytics views)]
    T --> S[Portfolio snapshot]
    W --> S
    S --> C[Calculations]
    C --> O[Pages]
    C --> R[Reports]
    C --> A[Assistant]
    C --> N[Notifications]
    S -->|copy| X[Scenarios and optimizer]
    X -->|approval only| T
```

| Shown value | From tables | Through | Calculated in |
|---|---|---|---|
| Project progress | tasks, milestones | `v_project_progress` | SQL view |
| Budget, actual, committed, forecast | budgets, expenses, project_financials, revenues | `v_project_financials` | SQL view, `finance.py` |
| Monthly spending | expenses | `v_monthly_expenditure`, `fact_expense` | SQL view |
| Actual hours | time_entries | `v_project_hours` | SQL view |
| Utilization, conflicts | employees, resource_availability, project_assignments, tasks | Snapshot | `capacity.py` |
| Priority score, rank | evaluation_scores, evaluation_criteria | Snapshot | `prioritization.py` |
| Recommended portfolio | All of the above, project_skill_needs, project_dependencies | Snapshot | `optimizer.py` |
| Scenario results | Copy of the snapshot, scenario_assumptions | Stored in `scenarios.results` | `scenarios.py` |
| Health, issues | Snapshot, org_settings | None | `insights.py` |
| Program results | participants, attendance, surveys | `v_program_outcomes`, `v_program_attendance` | SQL view, totals only |
| Campaign rates | campaigns | None | `finance.py` |
| KPI comparison | kpis, kpi_observations | None | `kpis.py` |
| Forecast | expenses by month | Snapshot | `forecasting.py` |

## Calculated values that are stored

Only as a record of a moment: the score and weights of an evaluation, the results and starting plan of a scenario, and a saved optimizer run. Everything else is calculated on request.

KPI observations are entered or imported. They are **not** refreshed from operational tables, so a KPI can differ from a live figure with a similar name until its next observation is recorded.

## Synthetic data

`app/seed` creates the demonstration workspace with a fixed random seed. The same seed date gives the same data. Every row carries `data_origin = synthetic`, and the foreign key to `organizations` stops it from being saved in the organization workspace.
