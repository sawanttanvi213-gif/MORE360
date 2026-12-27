# Measuring Benefits

**No benefit has been measured.** This is the method for doing it.

## Rules

1. Record a baseline **before** the pilot. It cannot be rebuilt afterwards.
2. Use the same definition, period length and people before and after.
3. Write down everything else that changed, such as staffing or season.
4. Report the number of cases. With fewer than ten, give the cases and no percentage.
5. Say “changed after”, not “caused by”.

## Measures

| Benefit | Definition | Baseline, without MORE360 | Afterwards, in MORE360 |
|---|---|---|---|
| Reporting time | Staff hours to prepare one named report | Time the next three by stopwatch or diary | Time the same report. Record as KPI “Report preparation time” |
| Overdue tasks | Open tasks past due / open tasks with a due date | One-day count in two departments | Tasks & Milestones, overdue filter, same weekday each week |
| Resource utilization | Share of people between 60% and 100% of available hours | Four-week planned hours against contract, by manager interview | Resource utilization report |
| Inactive projects | Active projects without an update for 14 days | Ask each owner for the date of the last recorded update | Project Portfolio, inactive filter |
| Budget visibility | Active projects with an approved budget **and** a current forecast / active projects | Ask finance for both, per project | Financial variance report |
| On-time delivery | Projects finished by the target date / projects finished | Last 12 months, using the **first** agreed date | Executive Overview, same period length |

Higher utilization is not always better. The aim is fewer people above 100% and fewer below 60%.

## Steps

| When | Do |
|---|---|
| Week 0 | Agree definitions and who measures. Collect baselines and fill in the sheet below |
| Weeks 1 to 2 | Enter pilot projects. Check that 90% have owner, dates, effort and budget. If not, stop and fix that first |
| Weeks 3 to 8 | Measure on the same weekday each week |
| Week 9 | Compare, list other changes, interview users |
| Month 6 | Measure again. Early effort often fades |

## Repeatable queries

Run as the database owner on the organization workspace. Replace `:org` with its id.

```sql
-- Share of open tasks that are overdue
SELECT count(*) FILTER (WHERE t.due_date < current_date)::numeric / nullif(count(*), 0) AS overdue_share, count(*) AS open_tasks
FROM tasks t JOIN projects p ON p.id = t.project_id
WHERE t.org_id = :org AND t.status <> 'Done' AND t.due_date IS NOT NULL AND p.status IN ('Active', 'Approved', 'On Hold');

-- Active projects without an update for 14 days
SELECT count(*) FILTER (WHERE last_update IS NULL OR last_update <= current_date - 14) AS inactive, count(*) AS active
FROM projects WHERE org_id = :org AND status = 'Active';

-- On-time delivery in the last 12 months
SELECT count(*) FILTER (WHERE completed_date <= target_date) AS on_time, count(*) AS finished
FROM projects WHERE org_id = :org AND target_date IS NOT NULL AND completed_date BETWEEN current_date - 365 AND current_date;

-- Active projects with both a budget and a forecast
SELECT count(*) FILTER (WHERE f.approved_budget IS NOT NULL AND f.estimate_at_completion IS NOT NULL) AS visible, count(*) AS active
FROM projects p JOIN analytics.v_project_financials f ON f.project_id = p.id
WHERE p.org_id = :org AND p.status = 'Active';
```

A changed target date hides a delay. The audit trail keeps old dates, so check how often they moved.

## Record sheet

| Measure | Definition used | Baseline value | Cases | Period | Measured by | After value | Cases | Other changes |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Cost side

Add up hours for data entry, training and administration, plus hosting. A saving in reporting time that costs more in data entry is not a benefit.
