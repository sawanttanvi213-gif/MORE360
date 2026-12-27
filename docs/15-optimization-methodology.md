# Optimization Methodology

Code: `backend/app/analytics/optimizer.py`. Solver: HiGHS through `scipy.optimize.milp`.

## Question

Which set of projects gives the highest total priority score that the organization can staff and pay for?

## Model

| Symbol | Meaning |
|---|---|
| x[j] | 1 if project j is in the plan, otherwise 0 |
| a[j,s,e,w] | Hours of skill s that person e gives project j in week w |

**Maximize** the sum of priority score[j] × x[j]

| Constraint | Rule |
|---|---|
| Staffing | For each project, skill and four-week period, assigned hours equal needed hours when the project is chosen |
| Capacity | For each person and week, assigned hours stay within available hours × planning share |
| Budget | Money still needed by chosen projects stays within the available budget |
| Skills | Hours for a skill come only from people who hold it |
| Dependencies | A project needs its unfinished predecessor in the plan |
| Commitments | Mandatory, required and (by default) active projects are kept. Excluded ones are out |
| Deadlines | Needed hours per week = remaining hours / weeks to the target date |

Defaults: 13 weeks, 80% of each person's hours open for planning, lowest score for new projects equal to the Reassess threshold (40).

## Preparing the data

| Situation | Treatment |
|---|---|
| Target date has passed | Remaining work is spread over four weeks |
| No effort estimate | Current assignments are used and flagged. Without any, the project is left out with a reason |
| No score | A committed project stays and adds no value. A proposal is left out |
| No cost | A committed project counts as zero and is flagged. A proposal is left out |
| No skills listed | Anyone can do the work, and this is flagged |

## Explaining the result

- **Why was a project deferred?** It is forced into the plan and the model is solved again. The answer names what would leave, or what is short.
- **What limits the plan?** Prices of the relaxed linear model show which person's weeks or how much budget holds it back. They are indications, not exact values.
- **What if nothing fits?** Shortages are allowed at a high penalty and minimized. The result names the missing skill, hours a week and money.

## Scenarios

A scenario copies the portfolio, applies its changes in order, and asks whether every commitment can be kept. If not, it finds the postponements that lose the least priority value. The cost of a new hire is taken from the budget. Projected dates assume that unstaffed work extends the project in proportion.

## Limits

- The priority score is a ranking measure. Adding scores is a simplification: two projects at 40 are not certainly better than one at 80.
- Skill level, learning time and switching between tasks are not modeled.
- Work can move freely between people with the same skill. The heatmap shows named assignments instead, so one person can be overbooked in a plan that is feasible overall.
- The plan is a recommendation. A person approves it, and saving it changes no project.
