# Data dictionary

Generated from the models by `python -m scripts.data_docs`. 60 tables.

Every table except `organizations` and `roles` also has:

| Column | Type | Meaning |
|---|---|---|
| id | integer | Primary key |
| org_id | integer | Workspace |
| data_origin | text | synthetic or operational. With `org_id` it is a foreign key to `organizations`, so the database rejects a row in the wrong workspace |
| created_at | timestamp | When the row was added |

## Tenancy and access

### organizations

One row per workspace. `data_origin` is synthetic or operational.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| data_origin | text(20) | Yes |  |
| as_of_date | date | No | Pins the demo to a date. Empty for the organization workspace |

Checks: `data_origin = 'synthetic' OR as_of_date IS NULL`; `data_origin IN ('synthetic','operational')`.

Unique: id + data_origin.

### roles

The seven roles and their permissions.

| Column | Type | Required | Notes |
|---|---|---|---|
| key | text(20) | Yes |  |
| name | text(200) | Yes |  |
| permissions | json | Yes |  |

### users

People who can sign in.

| Column | Type | Required | Notes |
|---|---|---|---|
| email | text(200) | Yes |  |
| name | text(200) | Yes |  |
| role | text(20) | Yes | Links to roles |
| password_hash | text(255) | Yes | Argon2. Empty with Supabase |
| auth_subject | text(64) | No | Supabase user id |
| department_id | integer | No | Links to departments |
| employee_id | integer | No | Links to employees. Links sign-in to My Workspace |
| is_active | boolean | Yes | Off hides it from new work |
| token_version | integer | Yes | Raising it signs the person out everywhere |
| failed_logins | integer | Yes |  |
| locked_until | timestamp | No |  |

Unique: auth_subject; email.

### org_settings

Analysis settings, and the recorded privacy review.

| Column | Type | Required | Notes |
|---|---|---|---|
| key | text(60) | Yes |  |
| value | json | Yes | JSON |

Unique: org_id + key.

### audit_logs

Who changed what. The application role can add rows but never change or delete them.

| Column | Type | Required | Notes |
|---|---|---|---|
| user_id | integer | No | Links to users |
| user_name | text(200) | Yes |  |
| action | text(40) | Yes |  |
| entity | text(60) | Yes |  |
| entity_id | integer | No |  |
| project_id | integer | No |  |
| summary | text | No |  |
| changes | json | Yes | Old and new values. Money is not stored here |
| occurred_on | date | Yes |  |

## People

### departments

The seven departments.

| Column | Type | Required | Notes |
|---|---|---|---|
| code | text(20) | Yes | Short unique code |
| name | text(200) | Yes |  |
| description | text | No |  |

Unique: org_id + code.

### employees

Staff, contractors and interns whose time is planned.

| Column | Type | Required | Notes |
|---|---|---|---|
| code | text(20) | Yes | Short unique code |
| name | text(200) | Yes |  |
| title | text(200) | Yes |  |
| department_id | integer | Yes | Links to departments |
| employment_type | text(40) | Yes | One of: Employee, Contractor, Intern |
| weekly_hours | decimal(8, 2) | Yes | Contracted hours |
| working_days | text(40) | Yes |  |
| start_date | date | No |  |
| end_date | date | No |  |
| is_active | boolean | Yes | Off hides it from new work |

Checks: `employment_type IN ('Employee', 'Contractor', 'Intern')`; `weekly_hours >= 0 AND weekly_hours <= 80`.

Unique: org_id + code.

### employee_rates

Internal hourly cost. Separate so row policy can restrict it to organization-wide finance access.

| Column | Type | Required | Notes |
|---|---|---|---|
| employee_id | integer | Yes | Links to employees |
| hourly_cost | decimal(14, 2) | Yes |  |

Checks: `hourly_cost >= 0`.

Unique: employee_id.

### skills

Skill list used for matching and optimization.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |

Unique: org_id + name.

### employee_skills

Skills each person holds, level 1 to 5.

| Column | Type | Required | Notes |
|---|---|---|---|
| employee_id | integer | Yes | Links to employees |
| skill_id | integer | Yes | Links to skills |
| level | integer | Yes |  |

Checks: `level BETWEEN 1 AND 5`.

Unique: employee_id + skill_id.

### resource_availability

Planned leave and other time away.

| Column | Type | Required | Notes |
|---|---|---|---|
| employee_id | integer | Yes | Links to employees |
| start_date | date | Yes |  |
| end_date | date | Yes |  |
| hours_per_week | decimal(8, 2) | Yes | Hours away per full week |
| reason | text(40) | Yes | One of: Annual leave, Training, Public holiday, Other |

Checks: `end_date >= start_date`; `hours_per_week > 0`; `reason IN ('Annual leave', 'Training', 'Public holiday', 'Other')`.

## Projects and work

### strategic_objectives

Objectives that projects and KPIs support.

| Column | Type | Required | Notes |
|---|---|---|---|
| code | text(20) | Yes | Short unique code |
| name | text(200) | Yes |  |
| description | text | No |  |
| priority | integer | Yes |  |

### projects

The project registry. Calculated values such as progress are not stored here.

| Column | Type | Required | Notes |
|---|---|---|---|
| code | text(20) | Yes | Short unique code |
| name | text(200) | Yes |  |
| description | text | No |  |
| business_objective | text | No |  |
| department_id | integer | Yes | Links to departments |
| owner_id | integer | No | Links to employees |
| sponsor_id | integer | No | Links to employees. Executive sponsor |
| objective_id | integer | No | Links to strategic_objectives |
| status | text(40) | Yes | One of: Proposed, Under Evaluation, Approved, Active, On Hold, Completed, Cancelled, Archived |
| status_before_archive | text(40) | No | Used by Restore |
| start_date | date | No |  |
| target_date | date | No | Planned completion |
| completed_date | date | No | Actual completion |
| estimated_hours | double | No | Total effort, internal hours |
| expected_impact | text | No |  |
| success_metrics | text | No | How success will be judged |
| blockers | text | No |  |
| next_action | text | No |  |
| next_action_date | date | No |  |
| progress_method | text(40) | Yes | How progress is calculated. One of: Blended, Tasks, Milestones |
| is_mandatory | boolean | Yes | The optimizer must keep it |
| last_update | date | No | Drives the inactivity alert |

Checks: `estimated_hours IS NULL OR estimated_hours >= 0`; `progress_method IN ('Blended', 'Tasks', 'Milestones')`; `status IN ('Proposed', 'Under Evaluation', 'Approved', 'Active', 'On Hold', 'Completed', 'Cancelled', 'Archived')`; `target_date IS NULL OR start_date IS NULL OR target_date >= start_date`.

Unique: org_id + code.

### project_assignments

Weekly hours reserved for a person on a project.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| employee_id | integer | Yes | Links to employees |
| role | text(200) | Yes |  |
| weekly_hours | decimal(8, 2) | Yes |  |
| start_date | date | Yes |  |
| end_date | date | Yes |  |

Checks: `end_date >= start_date`; `weekly_hours > 0`.

### project_skill_needs

Share of the project's effort that needs each skill. Shares are normalized when used.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| skill_id | integer | Yes | Links to skills |
| effort_share | float | Yes |  |

Checks: `effort_share > 0 AND effort_share <= 1`.

Unique: project_id + skill_id.

### project_dependencies

A project that must finish before another can. Cycles are rejected.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| depends_on_id | integer | Yes | Links to projects |
| note | text | No |  |

Checks: `project_id <> depends_on_id`.

Unique: project_id + depends_on_id.

### milestones

Dated checkpoints with a weight.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| name | text(200) | Yes |  |
| due_date | date | Yes |  |
| completed_date | date | No |  |
| weight | double | Yes | Relative weight |
| is_critical | boolean | Yes |  |

Checks: `weight > 0`.

### tasks

Tasks and subtasks.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| parent_id | integer | No | Links to tasks. Set on subtasks |
| meeting_id | integer | No | Links to meeting_notes. Set on meeting action items |
| title | text(200) | Yes |  |
| description | text | No |  |
| assignee_id | integer | No | Links to employees |
| status | text(40) | Yes | One of: To Do, In Progress, Blocked, Done |
| priority | text(40) | Yes | One of: Low, Medium, High, Critical |
| start_date | date | No |  |
| due_date | date | No |  |
| completed_date | date | No |  |
| estimated_hours | double | No |  |
| recurrence | text(40) | Yes | Completing the task creates the next one. One of: None, Weekly, Monthly, Quarterly |
| blocker | text | No | Why the task is stuck |
| link | text | No |  |

Checks: `estimated_hours IS NULL OR estimated_hours >= 0`; `priority IN ('Low', 'Medium', 'High', 'Critical')`; `recurrence IN ('None', 'Weekly', 'Monthly', 'Quarterly')`; `status IN ('To Do', 'In Progress', 'Blocked', 'Done')`.

### task_dependencies

A task that must finish before another can. Cycles are rejected.

| Column | Type | Required | Notes |
|---|---|---|---|
| task_id | integer | Yes | Links to tasks |
| depends_on_id | integer | Yes | Links to tasks |

Checks: `task_id <> depends_on_id`.

Unique: task_id + depends_on_id.

### task_comments

Comments on tasks.

| Column | Type | Required | Notes |
|---|---|---|---|
| task_id | integer | Yes | Links to tasks |
| author | text(200) | Yes |  |
| body | text | No |  |
| posted_on | date | Yes |  |

### time_entries

Hours worked.

| Column | Type | Required | Notes |
|---|---|---|---|
| employee_id | integer | Yes | Links to employees |
| project_id | integer | Yes | Links to projects |
| task_id | integer | No | Links to tasks |
| entry_date | date | Yes |  |
| hours | decimal(8, 2) | Yes |  |
| note | text | No |  |

Checks: `hours > 0 AND hours <= 24`.

## Money

### project_financials

Requested budget, estimated remaining cost and whether revenue is expected.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| requested_budget | decimal(14, 2) | No |  |
| remaining_cost | decimal(14, 2) | No | Owner's estimate of cost still to come |
| revenue_expected | boolean | Yes | Turns on financial ROI |

Checks: `coalesce(requested_budget,0) >= 0 AND coalesce(remaining_cost,0) >= 0`.

Unique: project_id.

### funding_sources

Grants, donations and other funds.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| source_type | text(40) | Yes | One of: Grant, Donation, Operating revenue, Sponsorship, Reserve |
| total_amount | decimal(14, 2) | Yes |  |
| start_date | date | No |  |
| end_date | date | No |  |

Checks: `source_type IN ('Grant', 'Donation', 'Operating revenue', 'Sponsorship', 'Reserve')`.

### budgets

Approved budget lines. A project's approved budget is the sum of its lines.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| category | text(40) | Yes | One of: Personnel, Contractors, Materials, Venue & Events, Advertising, Software, Travel, Professional Services, Other |
| amount | decimal(14, 2) | Yes |  |
| funding_source_id | integer | No | Links to funding_sources |
| approved_on | date | Yes |  |

Checks: `amount >= 0`; `category IN ('Personnel', 'Contractors', 'Materials', 'Venue & Events', 'Advertising', 'Software', 'Travel', 'Professional Services', 'Other')`.

### expenses

Money spent (Actual) or promised (Committed).

| Column | Type | Required | Notes |
|---|---|---|---|
| reference | text(40) | Yes | Unique per workspace, stops double entry |
| project_id | integer | Yes | Links to projects |
| category | text(40) | Yes | One of: Personnel, Contractors, Materials, Venue & Events, Advertising, Software, Travel, Professional Services, Other |
| description | text(200) | Yes |  |
| amount | decimal(14, 2) | Yes |  |
| expense_date | date | Yes |  |
| status | text(40) | Yes | Actual is spent, Committed is promised. One of: Actual, Committed |
| funding_source_id | integer | No | Links to funding_sources |

Checks: `amount > 0`; `category IN ('Personnel', 'Contractors', 'Materials', 'Venue & Events', 'Advertising', 'Software', 'Travel', 'Professional Services', 'Other')`; `status IN ('Actual', 'Committed')`.

Unique: org_id + reference.

### revenues

Money received by a project.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| description | text(200) | Yes |  |
| amount | decimal(14, 2) | Yes |  |
| received_on | date | Yes |  |

Checks: `amount > 0`.

## Decisions

### evaluation_criteria

Criteria, weights and the 1 to 5 rubric.

| Column | Type | Required | Notes |
|---|---|---|---|
| key | text(40) | Yes |  |
| name | text(200) | Yes |  |
| weight | double | Yes | Relative weight |
| rubric | json | Yes |  |
| position | integer | Yes | Display order |

Checks: `weight BETWEEN 0 AND 1`.

Unique: org_id + key.

### project_evaluations

One evaluation of a project with the weights used. Older ones are kept.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| evaluator | text(200) | Yes |  |
| evaluated_on | date | Yes |  |
| note | text | No |  |
| weights | json | Yes | Weights at the time of the evaluation |
| priority_score | double | No | 0 to 100, empty if any criterion is unscored |
| is_current | boolean | Yes |  |

### evaluation_scores

The score and evidence for each criterion.

| Column | Type | Required | Notes |
|---|---|---|---|
| evaluation_id | integer | Yes | Links to project_evaluations |
| criterion_key | text(40) | Yes |  |
| score | integer | Yes |  |
| evidence | text | No |  |

Checks: `score BETWEEN 1 AND 5`.

Unique: evaluation_id + criterion_key.

### score_overrides

A leadership override with a written reason of at least 20 characters.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| recommendation | text(40) | Yes | One of: Prioritize, Proceed with Conditions, Reassess, Defer |
| justification | text | No |  |
| decided_by | text(200) | Yes |  |
| decided_on | date | Yes |  |
| is_active | boolean | Yes | Off hides it from new work |

Checks: `length(justification) >= 20`; `recommendation IN ('Prioritize', 'Proceed with Conditions', 'Reassess', 'Defer')`.

### scenarios

A saved what-if plan, its baseline and results.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| description | text | No |  |
| status | text(40) | Yes | One of: Draft, Applied, Discarded |
| settings | json | Yes | The live plan when the scenario was calculated |
| results | json | No | Stored results |
| calculated_at | timestamp | No |  |
| created_by | text(200) | Yes |  |
| approved_by | text(200) | No |  |
| approved_on | date | No |  |
| updated_at | timestamp | No |  |

Checks: `status IN ('Draft', 'Applied', 'Discarded')`.

### scenario_assumptions

The changes a scenario makes, in order.

| Column | Type | Required | Notes |
|---|---|---|---|
| scenario_id | integer | Yes | Links to scenarios |
| position | integer | Yes | Display order |
| kind | text(40) | Yes |  |
| params | json | Yes |  |

### portfolio_recommendations

Saved optimizer results waiting for a decision.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| settings | json | Yes |  |
| results | json | Yes |  |
| status | text(40) | Yes | One of: Pending, Approved, Rejected |
| created_by | text(200) | Yes |  |
| decided_by | text(200) | No |  |
| decided_on | date | No |  |

Checks: `status IN ('Pending', 'Approved', 'Rejected')`.

### decisions

Leadership decisions, pending and taken.

| Column | Type | Required | Notes |
|---|---|---|---|
| title | text(200) | Yes |  |
| context | text | No |  |
| recommendation | text | No |  |
| status | text(40) | Yes | One of: Pending, Approved, Rejected, Deferred |
| outcome | text | No |  |
| project_id | integer | No | Links to projects |
| scenario_id | integer | No | Links to scenarios |
| raised_on | date | Yes |  |
| due_date | date | No |  |
| decided_by | text(200) | No |  |
| decided_on | date | No |  |

Checks: `status IN ('Pending', 'Approved', 'Rejected', 'Deferred')`.

## Measurement

### kpis

KPI definitions.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| definition | text | No |  |
| formula | text | No |  |
| unit | text(20) | Yes |  |
| baseline | double | No |  |
| target | double | No |  |
| benchmark | double | No |  |
| benchmark_source | text | No | Required context for a benchmark |
| direction | text(40) | Yes | One of: Higher is better, Lower is better |
| frequency | text(40) | Yes | One of: Monthly, Quarterly, Annually |
| owner_id | integer | No | Links to employees |
| data_source | text | No |  |
| department_id | integer | No | Links to departments |
| project_id | integer | No | Links to projects |
| objective_id | integer | No | Links to strategic_objectives |

Checks: `direction IN ('Higher is better', 'Lower is better')`; `frequency IN ('Monthly', 'Quarterly', 'Annually')`.

### kpi_observations

One recorded value per KPI and period.

| Column | Type | Required | Notes |
|---|---|---|---|
| kpi_id | integer | Yes | Links to kpis |
| period | date | Yes |  |
| value | double | Yes |  |
| note | text | No |  |

Unique: kpi_id + period.

### impact_records

One line of a results chain: input, activity, output, outcome or long-term impact.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | Yes | Links to projects |
| level | text(40) | Yes | Step in the results chain. One of: Input, Activity, Output, Outcome, Long-term impact |
| name | text(200) | Yes |  |
| target | double | No |  |
| actual | double | No |  |
| unit | text(40) | Yes |  |
| evidence | text | No |  |
| evidence_type | text(40) | Yes | How strong the evidence is. One of: Recorded count, Self-reported survey, Observed change, Not yet measured |

Checks: `evidence_type IN ('Recorded count', 'Self-reported survey', 'Observed change', 'Not yet measured')`; `level IN ('Input', 'Activity', 'Output', 'Outcome', 'Long-term impact')`.

## Youth programs

### programs

One cohort of a program.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| name | text(200) | Yes |  |
| cohort | text(200) | Yes |  |
| start_date | date | Yes |  |
| end_date | date | Yes |  |
| weeks | integer | Yes |  |
| capacity | integer | Yes |  |
| objectives | text | No |  |

### program_teams

Teams within a cohort.

| Column | Type | Required | Notes |
|---|---|---|---|
| program_id | integer | Yes | Links to programs |
| name | text(200) | Yes |  |
| venture | text(200) | Yes |  |
| budget | decimal(14, 2) | Yes |  |
| spent | decimal(14, 2) | Yes |  |
| project_completed | boolean | Yes |  |

### participants

Pseudonymous by design: there is no column for a name, contact detail or date of birth.

| Column | Type | Required | Notes |
|---|---|---|---|
| pseudonym | text(30) | Yes | A code such as YP-0001, never a name |
| program_id | integer | Yes | Links to programs |
| team_id | integer | No | Links to program_teams |
| enrolled_on | date | Yes |  |
| status | text(40) | Yes | One of: Enrolled, Completed, Withdrawn |

Checks: `status IN ('Enrolled', 'Completed', 'Withdrawn')`.

Unique: org_id + pseudonym.

### attendance

One row per participant and week.

| Column | Type | Required | Notes |
|---|---|---|---|
| participant_id | integer | Yes | Links to participants |
| week | integer | Yes |  |
| session | text(200) | Yes |  |
| attended | boolean | Yes |  |
| participated | boolean | Yes |  |

Unique: participant_id + week.

### deliverables

Weekly team deliverables.

| Column | Type | Required | Notes |
|---|---|---|---|
| team_id | integer | Yes | Links to program_teams |
| week | integer | Yes |  |
| name | text(200) | Yes |  |
| status | text(40) | Yes | One of: Not started, Submitted, Accepted, Late |

Checks: `status IN ('Not started', 'Submitted', 'Accepted', 'Late')`.

### surveys

Pre and post surveys, scored 0 to 100.

| Column | Type | Required | Notes |
|---|---|---|---|
| participant_id | integer | Yes | Links to participants |
| phase | text(40) | Yes | One of: Pre, Post |
| knowledge_score | double | Yes | 0 to 100 |
| confidence | integer | No | 1 to 5, self-reported |
| satisfaction | integer | No | 1 to 5, self-reported |
| feedback | text | No | Free text. Must not contain names |

Checks: `knowledge_score BETWEEN 0 AND 100`; `phase IN ('Pre', 'Post')`.

Unique: participant_id + phase.

## Other departments

### partners

Partner organizations.

| Column | Type | Required | Notes |
|---|---|---|---|
| name | text(200) | Yes |  |
| partner_type | text(40) | Yes | One of: Community, Education, Business, Government, Energy |
| department_id | integer | No | Links to departments |
| status | text(40) | Yes | One of: Prospective, Active, Paused |
| contribution | text | No |  |

Checks: `partner_type IN ('Community', 'Education', 'Business', 'Government', 'Energy')`; `status IN ('Prospective', 'Active', 'Paused')`.

### community_events

Events, volunteers and beneficiaries.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| partner_id | integer | No | Links to partners |
| name | text(200) | Yes |  |
| event_date | date | Yes |  |
| status | text(40) | Yes | One of: Planned, Held, Cancelled |
| volunteers | integer | Yes |  |
| volunteer_hours | decimal(8, 2) | Yes |  |
| beneficiaries | integer | Yes |  |
| target_beneficiaries | integer | Yes |  |
| outcome | text | No |  |

Checks: `status IN ('Planned', 'Held', 'Cancelled')`.

### campaigns

Campaigns with spending and funnel counts.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| program_id | integer | No | Links to programs |
| name | text(200) | Yes |  |
| channel | text(40) | Yes | One of: LinkedIn, YouTube, Instagram, TikTok |
| objective | text | No |  |
| status | text(40) | Yes | One of: Planned, Live, Completed, Paused |
| start_date | date | Yes |  |
| end_date | date | Yes |  |
| budget | decimal(14, 2) | Yes |  |
| ad_spend | decimal(14, 2) | Yes | Paid advertising only |
| other_spend | decimal(14, 2) | Yes |  |
| impressions | integer | Yes |  |
| reach | integer | Yes |  |
| engagements | integer | Yes |  |
| clicks | integer | Yes |  |
| landing_visits | integer | Yes |  |
| registrations | integer | Yes |  |
| enrollments | integer | Yes |  |
| target_registrations | integer | No |  |
| attributed_revenue | decimal(14, 2) | No | Empty unless revenue can be attributed |

Checks: `channel IN ('LinkedIn', 'YouTube', 'Instagram', 'TikTok')`; `status IN ('Planned', 'Live', 'Completed', 'Paused')`.

### marketing_posts

Content calendar and post results.

| Column | Type | Required | Notes |
|---|---|---|---|
| campaign_id | integer | No | Links to campaigns |
| title | text(200) | Yes |  |
| channel | text(40) | Yes | One of: LinkedIn, YouTube, Instagram, TikTok |
| content_type | text(40) | Yes | One of: Short video, Long video, Image, Carousel, Article |
| publish_date | date | Yes |  |
| status | text(40) | Yes | One of: Idea, Draft, Scheduled, Published |
| owner_id | integer | No | Links to employees |
| impressions | integer | Yes |  |
| reach | integer | Yes |  |
| engagements | integer | Yes |  |
| clicks | integer | Yes |  |

Checks: `channel IN ('LinkedIn', 'YouTube', 'Instagram', 'TikTok')`; `content_type IN ('Short video', 'Long video', 'Image', 'Carousel', 'Article')`; `status IN ('Idea', 'Draft', 'Scheduled', 'Published')`.

### marketing_metrics

Monthly website and audience figures.

| Column | Type | Required | Notes |
|---|---|---|---|
| period | date | Yes |  |
| source | text(40) | Yes | One of: Organic search, Social, Paid, Direct, Referral |
| sessions | integer | Yes |  |
| registrations | integer | Yes |  |

Checks: `source IN ('Organic search', 'Social', 'Paid', 'Direct', 'Referral')`.

Unique: org_id + period + source.

### property_opportunities

Real estate deals and their assumptions.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| name | text(200) | Yes |  |
| location | text(200) | Yes |  |
| property_type | text(40) | Yes | One of: Residential, Multi-family, Commercial, Mixed use, Land |
| stage | text(40) | Yes | One of: Sourced, Screening, Due Diligence, Offer, Closed, Rejected |
| acquisition_cost | decimal(14, 2) | Yes |  |
| renovation_cost | decimal(14, 2) | Yes |  |
| annual_rent | decimal(14, 2) | Yes |  |
| vacancy_rate | double | Yes | 0 to 1 |
| annual_operating_expenses | decimal(14, 2) | Yes |  |
| expected_sale_value | decimal(14, 2) | No |  |
| holding_years | double | Yes |  |
| assumptions | text | No |  |

Checks: `acquisition_cost >= 0 AND renovation_cost >= 0`; `property_type IN ('Residential', 'Multi-family', 'Commercial', 'Mixed use', 'Land')`; `stage IN ('Sourced', 'Screening', 'Due Diligence', 'Offer', 'Closed', 'Rejected')`; `vacancy_rate BETWEEN 0 AND 1`.

### research_opportunities

Green energy studies.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| partner_id | integer | No | Links to partners |
| name | text(200) | Yes |  |
| technology | text(40) | Yes | One of: Solar, Storage, Efficiency, Heat pump, EV charging, Policy |
| stage | text(40) | Yes | One of: Idea, Researching, Feasibility, Recommended, Not pursued |
| findings | text | No |  |
| implementation_cost | decimal(14, 2) | No |  |
| annual_savings | decimal(14, 2) | No |  |
| annual_generation_kwh | double | No |  |
| feasibility | integer | No |  |

Checks: `implementation_cost IS NULL OR implementation_cost >= 0`; `stage IN ('Idea', 'Researching', 'Feasibility', 'Recommended', 'Not pursued')`; `technology IN ('Solar', 'Storage', 'Efficiency', 'Heat pump', 'EV charging', 'Policy')`.

### web_pages

Website page inventory.

| Column | Type | Required | Notes |
|---|---|---|---|
| title | text(200) | Yes |  |
| path | text(200) | Yes |  |
| owner_id | integer | No | Links to employees |
| last_reviewed | date | No |  |
| review_every_days | integer | Yes |  |
| broken_links | integer | Yes |  |
| monthly_views | integer | Yes |  |
| load_seconds | double | No |  |
| notes | text | No |  |

### content_requests

Requested website changes.

| Column | Type | Required | Notes |
|---|---|---|---|
| page_id | integer | Yes | Links to web_pages |
| request | text | No |  |
| requested_by | text(200) | Yes |  |
| requested_on | date | Yes |  |
| status | text(40) | Yes | One of: Open, In Progress, Published, Declined |
| completed_on | date | No |  |

Checks: `status IN ('Open', 'In Progress', 'Published', 'Declined')`.

### admin_items

Recurring responsibilities, deadlines and internal requests.

| Column | Type | Required | Notes |
|---|---|---|---|
| title | text(200) | Yes |  |
| item_type | text(40) | Yes | One of: Recurring responsibility, Deadline, Internal request, Follow-up |
| owner_id | integer | No | Links to employees |
| requested_by | text(200) | No |  |
| due_date | date | No |  |
| recurrence | text(40) | Yes | One of: None, Weekly, Monthly, Quarterly, Annually |
| status | text(40) | Yes | One of: Open, In Progress, Done |
| notes | text | No |  |

Checks: `item_type IN ('Recurring responsibility', 'Deadline', 'Internal request', 'Follow-up')`; `recurrence IN ('None', 'Weekly', 'Monthly', 'Quarterly', 'Annually')`; `status IN ('Open', 'In Progress', 'Done')`.

## Shared

### documents

Links to documents, with an access level.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| department_id | integer | No | Links to departments |
| title | text(200) | Yes |  |
| url | text | No |  |
| category | text(40) | Yes | One of: Plan, Report, Contract, Policy, Research, Other |
| access | text(40) | Yes | Who may see it. One of: Organization, Department, Leadership |
| added_by | text(200) | Yes |  |
| added_on | date | Yes |  |

Checks: `access IN ('Organization', 'Department', 'Leadership')`; `category IN ('Plan', 'Report', 'Contract', 'Policy', 'Research', 'Other')`.

### meeting_notes

Meeting records. Action items are tasks that point back here.

| Column | Type | Required | Notes |
|---|---|---|---|
| project_id | integer | No | Links to projects |
| department_id | integer | No | Links to departments |
| title | text(200) | Yes |  |
| held_on | date | Yes |  |
| attendees | text | No |  |
| notes | text | No |  |

### notifications

In-app notices, visible only to the person they are for.

| Column | Type | Required | Notes |
|---|---|---|---|
| user_id | integer | Yes | Links to users |
| rule_key | text(60) | Yes |  |
| dedupe_key | text(200) | Yes | Stops repeat notices |
| severity | text(40) | Yes | One of: info, warning, critical |
| title | text(200) | Yes |  |
| body | text | No |  |
| link | text | No |  |
| notified_on | date | Yes |  |
| read_at | timestamp | No |  |

Checks: `severity IN ('info', 'warning', 'critical')`.

Unique: user_id + dedupe_key.

### automation_rules

Rules, thresholds and when they last ran.

| Column | Type | Required | Notes |
|---|---|---|---|
| key | text(60) | Yes |  |
| name | text(200) | Yes |  |
| description | text | No |  |
| is_enabled | boolean | Yes |  |
| threshold | double | No |  |
| threshold_label | text(80) | Yes |  |
| last_run_at | timestamp | No |  |

Unique: org_id + key.

### saved_views

A person's saved filters.

| Column | Type | Required | Notes |
|---|---|---|---|
| user_id | integer | Yes | Links to users |
| page | text(40) | Yes |  |
| name | text(200) | Yes |  |
| filters | json | Yes |  |

### generated_reports

Log of reports produced.

| Column | Type | Required | Notes |
|---|---|---|---|
| report_key | text(60) | Yes |  |
| title | text(200) | Yes |  |
| params | json | Yes |  |
| generated_by | text(200) | Yes |  |
| generated_on | date | Yes |  |

### import_batches

Import previews, results and errors. Valid rows are cleared after commit or discard.

| Column | Type | Required | Notes |
|---|---|---|---|
| resource | text(60) | Yes |  |
| file_name | text(200) | Yes |  |
| status | text(40) | Yes | One of: Previewed, Committed, Discarded |
| mapping | json | Yes |  |
| valid_rows | json | Yes |  |
| errors | json | Yes |  |
| row_count | integer | Yes |  |
| valid_count | integer | Yes |  |
| duplicate_count | integer | Yes |  |
| created_by | text(200) | Yes |  |
| committed_at | timestamp | No |  |

Checks: `status IN ('Previewed', 'Committed', 'Discarded')`.
