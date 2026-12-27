# Entity relationship diagram

Generated from the models by `python -m scripts.data_docs`. Every table except `organizations` and `roles` also belongs to one workspace through `(org_id, data_origin)`; those lines are left out to keep the diagrams readable. Column details are in the [data dictionary](12-data-dictionary.md).

## Tenancy and access

Workspaces, people who sign in, settings and the audit trail.

```mermaid
erDiagram
    organizations {
        int id PK
        text name
    }
    roles {
        text key
        text name
    }
    users {
        int id PK
        text name
        text role FK
        integer department_id FK
        integer employee_id FK
    }
    org_settings {
        int id PK
        text key
    }
    audit_logs {
        int id PK
        integer user_id FK
    }
    roles ||--o{ users : "role"
    departments |o--o{ users : "department"
    employees |o--o{ users : "employee"
    users |o--o{ audit_logs : "user"
```

## People

Who can do the work and when.

```mermaid
erDiagram
    departments {
        int id PK
        text code
        text name
    }
    employees {
        int id PK
        text code
        text name
        text title
        integer department_id FK
    }
    employee_rates {
        int id PK
        integer employee_id FK
    }
    skills {
        int id PK
        text name
    }
    employee_skills {
        int id PK
        integer employee_id FK
        integer skill_id FK
    }
    resource_availability {
        int id PK
        integer employee_id FK
    }
    departments ||--o{ employees : "department"
    employees ||--o{ employee_rates : "employee"
    employees ||--o{ employee_skills : "employee"
    skills ||--o{ employee_skills : "skill"
    employees ||--o{ resource_availability : "employee"
```

## Projects and work

The operational core.

```mermaid
erDiagram
    strategic_objectives {
        int id PK
        text code
        text name
    }
    projects {
        int id PK
        text code
        text name
        integer department_id FK
        integer owner_id FK
        integer sponsor_id FK
        integer objective_id FK
        text status
    }
    project_assignments {
        int id PK
        integer project_id FK
        integer employee_id FK
    }
    project_skill_needs {
        int id PK
        integer project_id FK
        integer skill_id FK
    }
    project_dependencies {
        int id PK
        integer project_id FK
        integer depends_on_id FK
    }
    milestones {
        int id PK
        integer project_id FK
        text name
    }
    tasks {
        int id PK
        integer project_id FK
        integer parent_id FK
        integer meeting_id FK
        text title
        integer assignee_id FK
        text status
    }
    task_dependencies {
        int id PK
        integer task_id FK
        integer depends_on_id FK
    }
    task_comments {
        int id PK
        integer task_id FK
    }
    time_entries {
        int id PK
        integer employee_id FK
        integer project_id FK
        integer task_id FK
    }
    departments ||--o{ projects : "department"
    employees |o--o{ projects : "owner"
    employees |o--o{ projects : "sponsor"
    strategic_objectives |o--o{ projects : "objective"
    projects ||--o{ project_assignments : "project"
    employees ||--o{ project_assignments : "employee"
    projects ||--o{ project_skill_needs : "project"
    skills ||--o{ project_skill_needs : "skill"
    projects ||--o{ project_dependencies : "project"
    projects ||--o{ project_dependencies : "depends on"
    projects ||--o{ milestones : "project"
    projects ||--o{ tasks : "project"
    tasks |o--o{ tasks : "parent"
    meeting_notes |o--o{ tasks : "meeting"
    employees |o--o{ tasks : "assignee"
    tasks ||--o{ task_dependencies : "task"
    tasks ||--o{ task_dependencies : "depends on"
    tasks ||--o{ task_comments : "task"
    employees ||--o{ time_entries : "employee"
    projects ||--o{ time_entries : "project"
    tasks |o--o{ time_entries : "task"
```

## Money

Kept apart from projects so row policy can restrict it.

```mermaid
erDiagram
    project_financials {
        int id PK
        integer project_id FK
    }
    funding_sources {
        int id PK
        text name
    }
    budgets {
        int id PK
        integer project_id FK
        decimal amount
        integer funding_source_id FK
    }
    expenses {
        int id PK
        integer project_id FK
        decimal amount
        text status
        integer funding_source_id FK
    }
    revenues {
        int id PK
        integer project_id FK
        decimal amount
    }
    projects ||--o{ project_financials : "project"
    projects ||--o{ budgets : "project"
    funding_sources |o--o{ budgets : "funding source"
    projects ||--o{ expenses : "project"
    funding_sources |o--o{ expenses : "funding source"
    projects ||--o{ revenues : "project"
```

## Decisions

Evaluations, scenarios, recommendations and the decisions taken.

```mermaid
erDiagram
    evaluation_criteria {
        int id PK
        text key
        text name
    }
    project_evaluations {
        int id PK
        integer project_id FK
    }
    evaluation_scores {
        int id PK
        integer evaluation_id FK
    }
    score_overrides {
        int id PK
        integer project_id FK
    }
    scenarios {
        int id PK
        text name
        text status
    }
    scenario_assumptions {
        int id PK
        integer scenario_id FK
    }
    portfolio_recommendations {
        int id PK
        text name
        text status
    }
    decisions {
        int id PK
        text title
        text status
        integer project_id FK
        integer scenario_id FK
    }
    projects ||--o{ project_evaluations : "project"
    project_evaluations ||--o{ evaluation_scores : "evaluation"
    projects ||--o{ score_overrides : "project"
    scenarios ||--o{ scenario_assumptions : "scenario"
    projects |o--o{ decisions : "project"
    scenarios |o--o{ decisions : "scenario"
```

## Measurement

KPIs and the results chain.

```mermaid
erDiagram
    kpis {
        int id PK
        text name
        integer owner_id FK
        integer department_id FK
        integer project_id FK
        integer objective_id FK
    }
    kpi_observations {
        int id PK
        integer kpi_id FK
    }
    impact_records {
        int id PK
        integer project_id FK
        text name
    }
    employees |o--o{ kpis : "owner"
    departments |o--o{ kpis : "department"
    projects |o--o{ kpis : "project"
    strategic_objectives |o--o{ kpis : "objective"
    kpis ||--o{ kpi_observations : "kpi"
    projects ||--o{ impact_records : "project"
```

## Youth programs

Participants are pseudonymous. There is no column for a name, contact detail or date of birth.

```mermaid
erDiagram
    programs {
        int id PK
        integer project_id FK
        text name
    }
    program_teams {
        int id PK
        integer program_id FK
        text name
    }
    participants {
        int id PK
        text pseudonym
        integer program_id FK
        integer team_id FK
        text status
    }
    attendance {
        int id PK
        integer participant_id FK
    }
    deliverables {
        int id PK
        integer team_id FK
        text name
        text status
    }
    surveys {
        int id PK
        integer participant_id FK
    }
    projects |o--o{ programs : "project"
    programs ||--o{ program_teams : "program"
    programs ||--o{ participants : "program"
    program_teams |o--o{ participants : "team"
    participants ||--o{ attendance : "participant"
    program_teams ||--o{ deliverables : "team"
    participants ||--o{ surveys : "participant"
```

## Other departments

Records only one or two departments use.

```mermaid
erDiagram
    partners {
        int id PK
        text name
        integer department_id FK
        text status
    }
    community_events {
        int id PK
        integer project_id FK
        integer partner_id FK
        text name
        text status
    }
    campaigns {
        int id PK
        integer project_id FK
        integer program_id FK
        text name
        text status
    }
    marketing_posts {
        int id PK
        integer campaign_id FK
        text title
        text status
        integer owner_id FK
    }
    marketing_metrics {
        int id PK
    }
    property_opportunities {
        int id PK
        integer project_id FK
        text name
    }
    research_opportunities {
        int id PK
        integer project_id FK
        integer partner_id FK
        text name
    }
    web_pages {
        int id PK
        text title
        integer owner_id FK
    }
    content_requests {
        int id PK
        integer page_id FK
        text status
    }
    admin_items {
        int id PK
        text title
        integer owner_id FK
        text status
    }
    departments |o--o{ partners : "department"
    projects |o--o{ community_events : "project"
    partners |o--o{ community_events : "partner"
    projects |o--o{ campaigns : "project"
    programs |o--o{ campaigns : "program"
    campaigns |o--o{ marketing_posts : "campaign"
    employees |o--o{ marketing_posts : "owner"
    projects |o--o{ property_opportunities : "project"
    projects |o--o{ research_opportunities : "project"
    partners |o--o{ research_opportunities : "partner"
    employees |o--o{ web_pages : "owner"
    web_pages ||--o{ content_requests : "page"
    employees |o--o{ admin_items : "owner"
```

## Shared

Used across the application.

```mermaid
erDiagram
    documents {
        int id PK
        integer project_id FK
        integer department_id FK
        text title
    }
    meeting_notes {
        int id PK
        integer project_id FK
        integer department_id FK
        text title
    }
    notifications {
        int id PK
        integer user_id FK
        text title
    }
    automation_rules {
        int id PK
        text key
        text name
    }
    saved_views {
        int id PK
        integer user_id FK
        text name
    }
    generated_reports {
        int id PK
        text title
    }
    import_batches {
        int id PK
        text status
    }
    projects |o--o{ documents : "project"
    departments |o--o{ documents : "department"
    projects |o--o{ meeting_notes : "project"
    departments |o--o{ meeting_notes : "department"
    users ||--o{ notifications : "user"
    users ||--o{ saved_views : "user"
```
