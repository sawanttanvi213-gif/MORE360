# Proposed Future-State Process Map

```mermaid
flowchart TD
    A[Idea] --> B[Propose project: objective, dates, effort, skills, cost]
    B --> C[Score six criteria with evidence]
    C --> D{Every criterion scored?}
    D -- No --> C
    D -- Yes --> E[Rank against the portfolio]
    E --> F[Optimizer: does it fit people, skills and budget?]
    F -- Fits --> H
    F -- Does not fit --> G[Scenario Planner: later start, hire, postpone]
    G --> H{Leadership decision}
    H -- Approved --> I[Active: tasks, milestones, budget, team]
    H -- Deferred or rejected --> J[Reason recorded, project kept]
    I --> K[Weekly update, hours and expenses]
    K --> L[Alerts, overview and reports calculated]
    L --> M{Action needed?}
    M -- Yes --> H
    M -- No --> K
    I --> N[Completed: results and closure recorded]
    N --> C2[History informs later decisions]
```

| Step | Who | MORE360 | Change from today |
|---|---|---|---|
| Propose | Anyone with project rights | Project Portfolio, Propose project | One format, one place |
| Evaluate | Manager and analyst | Strategic Prioritization | Same rubric for every project |
| Check fit | Analyst | Portfolio optimizer | Capacity known before approval |
| Test options | Analyst, executive | Scenario Planner | Trade-offs visible before commitment |
| Decide | Executive Director | Approve, reject or defer with a reason | Recorded decision |
| Run | Managers and staff | Tasks & Milestones, My Workspace | Weekly rhythm |
| Review | Leadership | Executive Overview, Reports | No manual assembly |
| Close | Owner | Status Completed or Cancelled | Formal closure |

## Rollout suggestion

1. Validate this map and the open questions in the [requirements](01-business-requirements.md).
2. Record baselines ([measuring benefits](26-measuring-benefits.md)).
3. Pilot one department for six weeks with real projects and no participant data.
4. Review data quality, adjust weights and thresholds, then add departments one at a time.
