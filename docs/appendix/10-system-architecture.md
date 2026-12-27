# System Architecture

A modular monolith: one web app, one API, one database.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS, session cookie| W[Next.js web app]
    W -->|/api rewrite| A[FastAPI]
    A --> D[(PostgreSQL)]
    A -. optional .-> S[Supabase Auth]
    A -. optional .-> O[OpenAI-compatible API]
    A -. optional, signed .-> N[Webhook such as n8n]
    subgraph A2[Inside the API]
      direction TB
      H[api: HTTP, permissions, validation] --> V[services: workflows]
      V --> C[analytics: pure calculation]
      V --> M[models: tables]
    end
```

## One rule

**Every number is calculated in `analytics/` or in a SQL view.** Pages, reports, alerts, scenarios and the assistant call the same functions, so they cannot disagree.

## Request path

1. The browser calls `/api/...` on the web app's own address. Next.js forwards it to the API.
2. The API reads the session cookie, loads the user and checks the role.
3. A transaction starts, switches to the restricted database role and sets the user's workspace, department and rights.
4. Row-level security filters every query.
5. For analysis, the visible records are loaded into a `Portfolio` snapshot and calculated in memory.

## Main decisions

| Decision | Reason | Cost |
|---|---|---|
| Modular monolith | One team, one deployment, shared data | Scales as one unit |
| Snapshot in memory, scenarios on a deep copy | A scenario cannot modify live records | Loads the portfolio on each request. Fine for hundreds of projects |
| Row-level security beside API checks | A missed check in Python still leaks nothing | Policies must be maintained with the schema |
| `(org_id, data_origin)` foreign key | The database refuses mixed data | One extra column per table |
| Finance in separate tables | Whole rows can be restricted | More joins |
| Metadata-driven records engine | Seven departments share forms, validation and import | Special screens need their own code |
| HiGHS through SciPy | Open source and fast enough | Fewer modelling helpers than a commercial solver |
| Fixed list of assistant tools | Answers are grounded and testable | Cannot answer open-ended questions |

## Analytical layer

The `analytics` schema holds views only. Dimensions: `dim_date`, `dim_department`, `dim_employee`, `dim_project`. Facts: `fact_expense`, `fact_time_entry`, `fact_task`, `fact_kpi_observation`, `fact_campaign`. Reporting: `v_project_progress`, `v_project_financials`, `v_project_hours`, `v_monthly_expenditure`, `v_program_outcomes`, `v_program_attendance`. All but the two program views run with the caller's rights. Those two return only aggregates, filtered to the caller's workspace.

## Code map

| Path | Contents |
|---|---|
| `backend/app/analytics` | Portfolio, capacity, scoring, optimizer, scenarios, finance, forecasting, insights |
| `backend/app/services` | Loading, records, reports, assistant, automation, retention |
| `backend/app/api` | One module per area |
| `backend/app/seed` | Demonstration data |
| `backend/alembic` | Tables, row policies, views, participant review rule |
| `frontend/app` | Pages |
| `frontend/components` | Shared interface parts |

## Limits

Background jobs run inside the API process, guarded by a database lock. With several API instances, or a host that sleeps, call `python -m app.cli run-automations` from an external scheduler instead.
