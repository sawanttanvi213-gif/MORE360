# Analytics Methodology

Code: `backend/app/analytics/`. A value that cannot be calculated is shown as “Not available” with the reason. It is never replaced by zero.

## Priority score

```
Priority score = SUM( weight × (criterion score − 1) / 4 ) × 100
```

Weights are decimals that add up to 1. Every criterion is scored 1 to 5, and a higher score is always more favorable. All scores at 1 give 0. All at 5 give 100.

| Criterion | Default weight |
|---|---|
| Strategic Alignment | 25% |
| Expected Business or Community Impact | 25% |
| Financial Feasibility | 15% |
| Resource Availability | 15% |
| Implementation Feasibility | 10% |
| Time Sensitivity | 10% |

The rubric for each score is shown on the evaluation form. If one criterion is missing, the project has no score and is listed as not ranked.

| Score | Recommendation |
|---|---|
| 75 or more | Prioritize |
| 60 to 74.9 | Proceed with Conditions |
| 40 to 59.9 | Reassess |
| Below 40 | Defer |

Weights and thresholds are management assumptions and can be changed. No status changes because of a score. An override replaces the recommendation, not the score, and needs a written reason.

**Sensitivity.** Each weight is raised and lowered by half while the others are rescaled. Then all weights are varied together 500 times (Dirichlet draws around the current weights, fixed seed). The page shows the usual range of ranks for each project and how often it stays in the top five.

## Progress

```
Task progress      = estimated hours of finished tasks / estimated hours of all tasks
Milestone progress = weight of reached milestones / weight of all milestones
Blended (default)  = average of the two
```

Tasks with subtasks are counted through their subtasks. A task without an estimate counts as one hour. If only one of the two exists, it is used alone. A project may instead use tasks only or milestones only. A completed project is 100%.

## Capacity

```
Available capacity  = scheduled hours − unavailable hours
Utilization         = allocated hours / available capacity × 100
Remaining capacity  = available capacity − allocated hours
Overallocated hours = MAX(allocated hours − available capacity, 0)
```

Allocated hours, per person, project and week, are the **greater** of the hours reserved by an assignment and the remaining hours of that person's open tasks, spread evenly to the due date. Taking the greater avoids counting the same work twice. Overdue tasks are spread over two weeks. Proposals use no capacity. Overallocation is added up per person, so free time elsewhere does not hide it.

## Finance

| Measure | Formula |
|---|---|
| Actual expenditure | Sum of expenses with status Actual |
| Committed expenditure | Sum of expenses with status Committed |
| Estimate at completion | Actual + the greater of (estimated remaining cost, committed) |
| Budget utilization | Actual / approved budget × 100 |
| Budget variance | Approved budget − estimate at completion. Negative means over |
| Forecast overrun | MAX(estimate at completion − approved budget, 0) |
| Burn rate | Average spending of the last three complete months |
| Cost per participant | Actual project cost / enrolled participants |
| Cost per completed outcome | Actual project cost / participants who completed |
| Project ROI | (Revenue − actual cost) / actual cost × 100 |

ROI appears only when the project expects revenue **and** revenue is recorded. It excludes internal labor. Programs are measured by cost-effectiveness, and no money value is given to social impact. Without a remaining cost estimate there is no estimate at completion.

## Department measures

| Measure | Formula |
|---|---|
| Net operating income | Annual rent × (1 − vacancy) − operating expenses |
| Capitalization rate | Net operating income / acquisition cost × 100 |
| Yield on cost | Net operating income / (acquisition + renovation) × 100 |
| Property ROI | (Net operating income × years held + sale value − total investment) / total investment × 100. No financing, tax or sale costs |
| Engagement rate | Engagements / reach × 100 |
| Click-through rate | Clicks / impressions × 100 |
| Conversion rate | Registrations / landing visits × 100 |
| Cost per registration | (Ad spend + other spend) / registrations |
| ROAS | Attributed revenue / ad spend. Only when both exist |
| Payback period | Implementation cost / annual savings |
| Completion rate | Completed / enrolled × 100 |
| Knowledge gain | Average (post − pre), participants with both surveys only |

## Project health

| Flag | Raised when | Level |
|---|---|---|
| Overdue | Target date has passed | Critical |
| Over budget | Actual exceeds approved | Critical |
| Behind plan | Progress trails elapsed time by 15 points, 30 for critical | Warning or critical |
| Forecast overrun | Forecast exceeds budget by more than 5% | Warning |
| Near budget | 85% spent and under 90% complete | Warning |
| Inactive | No update for 14 days | Warning |
| On hold with overdue tasks | A paused project still has open tasks past their date | Warning |
| No owner, no next action, blocked, milestone missed | As named | Warning |
| No success metrics | As named | Information |

Any critical flag makes a project At risk. Any warning makes it Needs attention. Health for people without finance access ignores the money flags, and the page says so.

## Three levels of analysis

**Descriptive.** Past values with date filters. Active projects at a past date are rebuilt from project dates, so a past pause is not visible.

**Diagnostic.** Late rates of finished tasks with and without four characteristics. Each group needs 15 tasks. These are associations, not causes.

**Predictive.**

| Method | How | Minimum data | Safeguard |
|---|---|---|---|
| Spending forecast | Best of last month, three-month average and twelve-month trend | 9 complete months | Chosen by rolling back-test. Shows error against “same as last month” and a range of about 80% |
| Finish date | Time elapsed / progress | 3 weeks and 15% progress | Called an estimate at the current pace |
| Late task probability | Logistic regression on five task features | 300 finished tasks, 40 late | Trained on the older 70%, tested on the newer 30%. Shown only if its Brier score is at least 2% better than the average late rate. Ranges from 60 bootstrap fits |
| Project delay probability | Not built. The gate reports how much data exists | 60 finished projects | Always off in this version |

In the demonstration, the task model is trained and then **switched off**, because it does not beat the average on newer tasks. That is the intended behavior.

No model scores a person. Participant records are never used in a model.

## Impact

Results are recorded as inputs, activities, outputs, outcomes and long-term impact, each with a type of evidence. Pre and post surveys show change, not cause: there is no comparison group. The reports say so.
