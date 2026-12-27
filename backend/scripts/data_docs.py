"""Writes the ERD, data dictionary and KPI dictionary from the models and the seeded demonstration workspace.

Run from backend/ after seeding: python -m scripts.data_docs. Run it again after a schema change.
"""
from pathlib import Path

from sqlalchemy import CheckConstraint, UniqueConstraint, select

from app.core.db import system_session
from app.models import Base, Kpi

DOCS = Path(__file__).resolve().parents[2] / "docs"
SYSTEM = {"id", "org_id", "data_origin", "created_at"}

GROUPS: dict[str, tuple[str, list[str]]] = {
    "Tenancy and access": ("Workspaces, people who sign in, settings and the audit trail.", ["organizations", "roles", "users", "org_settings", "audit_logs"]),
    "People": ("Who can do the work and when.", ["departments", "employees", "employee_rates", "skills", "employee_skills", "resource_availability"]),
    "Projects and work": ("The operational core.", ["strategic_objectives", "projects", "project_assignments", "project_skill_needs", "project_dependencies", "milestones", "tasks", "task_dependencies", "task_comments", "time_entries"]),
    "Money": ("Kept apart from projects so row policy can restrict it.", ["project_financials", "funding_sources", "budgets", "expenses", "revenues"]),
    "Decisions": ("Evaluations, scenarios, recommendations and the decisions taken.", ["evaluation_criteria", "project_evaluations", "evaluation_scores", "score_overrides", "scenarios", "scenario_assumptions", "portfolio_recommendations", "decisions"]),
    "Measurement": ("KPIs and the results chain.", ["kpis", "kpi_observations", "impact_records"]),
    "Youth programs": ("Participants are pseudonymous. There is no column for a name, contact detail or date of birth.", ["programs", "program_teams", "participants", "attendance", "deliverables", "surveys"]),
    "Other departments": ("Records only one or two departments use.", ["partners", "community_events", "campaigns", "marketing_posts", "marketing_metrics", "property_opportunities", "research_opportunities", "web_pages", "content_requests", "admin_items"]),
    "Shared": ("Used across the application.", ["documents", "meeting_notes", "notifications", "automation_rules", "saved_views", "generated_reports", "import_batches"]),
}

PURPOSE = {
    "organizations": "One row per workspace. `data_origin` is synthetic or operational.",
    "roles": "The seven roles and their permissions.",
    "users": "People who can sign in.",
    "org_settings": "Analysis settings, and the recorded privacy review.",
    "audit_logs": "Who changed what. The application role can add rows but never change or delete them.",
    "departments": "The seven departments.",
    "employees": "Staff, contractors and interns whose time is planned.",
    "skills": "Skill list used for matching and optimization.",
    "employee_skills": "Skills each person holds, level 1 to 5.",
    "strategic_objectives": "Objectives that projects and KPIs support.",
    "projects": "The project registry. Calculated values such as progress are not stored here.",
    "project_assignments": "Weekly hours reserved for a person on a project.",
    "project_dependencies": "A project that must finish before another can. Cycles are rejected.",
    "milestones": "Dated checkpoints with a weight.",
    "tasks": "Tasks and subtasks.",
    "task_dependencies": "A task that must finish before another can. Cycles are rejected.",
    "task_comments": "Comments on tasks.",
    "time_entries": "Hours worked.",
    "project_financials": "Requested budget, estimated remaining cost and whether revenue is expected.",
    "funding_sources": "Grants, donations and other funds.",
    "expenses": "Money spent (Actual) or promised (Committed).",
    "revenues": "Money received by a project.",
    "evaluation_criteria": "Criteria, weights and the 1 to 5 rubric.",
    "project_evaluations": "One evaluation of a project with the weights used. Older ones are kept.",
    "evaluation_scores": "The score and evidence for each criterion.",
    "score_overrides": "A leadership override with a written reason of at least 20 characters.",
    "scenarios": "A saved what-if plan, its baseline and results.",
    "scenario_assumptions": "The changes a scenario makes, in order.",
    "portfolio_recommendations": "Saved optimizer results waiting for a decision.",
    "decisions": "Leadership decisions, pending and taken.",
    "kpis": "KPI definitions.",
    "kpi_observations": "One recorded value per KPI and period.",
    "program_teams": "Teams within a cohort.",
    "attendance": "One row per participant and week.",
    "deliverables": "Weekly team deliverables.",
    "surveys": "Pre and post surveys, scored 0 to 100.",
    "partners": "Partner organizations.",
    "community_events": "Events, volunteers and beneficiaries.",
    "campaigns": "Campaigns with spending and funnel counts.",
    "marketing_posts": "Content calendar and post results.",
    "property_opportunities": "Real estate deals and their assumptions.",
    "research_opportunities": "Green energy studies.",
    "web_pages": "Website page inventory.",
    "content_requests": "Requested website changes.",
    "admin_items": "Recurring responsibilities, deadlines and internal requests.",
    "documents": "Links to documents, with an access level.",
    "meeting_notes": "Meeting records. Action items are tasks that point back here.",
    "notifications": "In-app notices, visible only to the person they are for.",
    "automation_rules": "Rules, thresholds and when they last ran.",
    "saved_views": "A person's saved filters.",
    "generated_reports": "Log of reports produced.",
    "import_batches": "Import previews, results and errors. Valid rows are cleared after commit or discard.",
}

NOTES = {
    "code": "Short unique code", "is_active": "Off hides it from new work", "position": "Display order", "weight": "Relative weight",
    "projects.is_mandatory": "The optimizer must keep it", "projects.progress_method": "How progress is calculated", "projects.last_update": "Drives the inactivity alert",
    "projects.estimated_hours": "Total effort, internal hours", "projects.status_before_archive": "Used by Restore", "projects.sponsor_id": "Executive sponsor",
    "projects.success_metrics": "How success will be judged", "projects.target_date": "Planned completion", "projects.completed_date": "Actual completion",
    "tasks.parent_id": "Set on subtasks", "tasks.meeting_id": "Set on meeting action items", "tasks.blocker": "Why the task is stuck", "tasks.recurrence": "Completing the task creates the next one",
    "project_financials.remaining_cost": "Owner's estimate of cost still to come", "project_financials.revenue_expected": "Turns on financial ROI",
    "expenses.status": "Actual is spent, Committed is promised", "expenses.reference": "Unique per workspace, stops double entry",
    "project_evaluations.priority_score": "0 to 100, empty if any criterion is unscored", "project_evaluations.weights": "Weights at the time of the evaluation",
    "scenarios.settings": "The live plan when the scenario was calculated", "scenarios.results": "Stored results", "org_settings.value": "JSON",
    "participants.pseudonym": "A code such as YP-0001, never a name", "surveys.knowledge_score": "0 to 100", "surveys.confidence": "1 to 5, self-reported", "surveys.satisfaction": "1 to 5, self-reported", "surveys.feedback": "Free text. Must not contain names",
    "campaigns.attributed_revenue": "Empty unless revenue can be attributed", "campaigns.ad_spend": "Paid advertising only", "impact_records.level": "Step in the results chain", "impact_records.evidence_type": "How strong the evidence is",
    "users.token_version": "Raising it signs the person out everywhere", "users.auth_subject": "Supabase user id", "users.password_hash": "Argon2. Empty with Supabase", "users.employee_id": "Links sign-in to My Workspace",
    "documents.access": "Who may see it", "notifications.dedupe_key": "Stops repeat notices", "audit_logs.changes": "Old and new values. Money is not stored here",
    "property_opportunities.vacancy_rate": "0 to 1", "organizations.as_of_date": "Pins the demo to a date. Empty for the organization workspace",
    "resource_availability.hours_per_week": "Hours away per full week", "employees.weekly_hours": "Contracted hours", "kpis.benchmark_source": "Required context for a benchmark",
}


def type_name(col) -> str:
    return str(col.type).replace("VARCHAR", "text").replace("NUMERIC", "decimal").replace("DATETIME", "timestamp").lower()


def erd() -> str:
    out = ["# Entity relationship diagram", "",
           "Generated from the models by `python -m scripts.data_docs`. Every table except `organizations` and `roles` also belongs to one workspace through `(org_id, data_origin)`; those lines are left out to keep the diagrams readable. Column details are in the [data dictionary](12-data-dictionary.md).", ""]
    tables = Base.metadata.tables
    for group, (text, names) in GROUPS.items():
        out += [f"## {group}", "", text, "", "```mermaid", "erDiagram"]
        for n in names:
            keys = [c for c in tables[n].columns if c.name not in SYSTEM and (c.foreign_keys or c.name in ("code", "name", "title", "status", "key", "amount", "pseudonym"))]
            out += [f"    {n} {{", "        int id PK"] if "id" in tables[n].columns else [f"    {n} {{"]
            out += [f"        {type_name(c).split('(')[0]} {c.name}{' FK' if c.foreign_keys else ''}" for c in keys] + ["    }"]
        for n in names:
            for c in tables[n].columns:
                for fk in c.foreign_keys:
                    if fk.column.table.name != "organizations":
                        left = "|o" if c.nullable else "||"
                        out.append(f"    {fk.column.table.name} {left}--o{{ {n} : \"{c.name.removesuffix('_id').replace('_', ' ')}\"")
        out += ["```", ""]
    return "\n".join(out)


def dictionary() -> str:
    tables = Base.metadata.tables
    out = ["# Data dictionary", "", f"Generated from the models by `python -m scripts.data_docs`. {len(tables)} tables.", "",
           "Every table except `organizations` and `roles` also has:", "", "| Column | Type | Meaning |", "|---|---|---|",
           "| id | integer | Primary key |", "| org_id | integer | Workspace |", "| data_origin | text | synthetic or operational. With `org_id` it is a foreign key to `organizations`, so the database rejects a row in the wrong workspace |", "| created_at | timestamp | When the row was added |", ""]
    for group, (_, names) in GROUPS.items():
        out += [f"## {group}", ""]
        for n in names:
            t = tables[n]
            model = next(m.class_ for m in Base.registry.mappers if m.local_table is t)
            purpose = PURPOSE.get(n) or " ".join((model.__doc__ or "").split())
            assert purpose, f"{n} has no description"
            out += [f"### {n}", "", purpose, "", "| Column | Type | Required | Notes |", "|---|---|---|---|"]
            for c in t.columns:
                if c.name in SYSTEM and not (n == "organizations" and c.name == "data_origin"):
                    continue
                notes = []
                target = next((fk.column.table.name for fk in c.foreign_keys if fk.column.table.name != "organizations"), None)
                if target:
                    notes.append(f"Links to {target}")
                if NOTES.get(f"{n}.{c.name}") or NOTES.get(c.name):
                    notes.append(NOTES.get(f"{n}.{c.name}") or NOTES[c.name])
                if c.info.get("options"):
                    notes.append("One of: " + ", ".join(c.info["options"]))
                out.append(f"| {c.name} | {type_name(c)} | {'No' if c.nullable or c.server_default is not None else 'Yes'} | {'. '.join(notes)} |")
            rules = [f"{str(k.sqltext)}" for k in t.constraints if isinstance(k, CheckConstraint)]
            unique = [" + ".join(c.name for c in k.columns) for k in t.constraints if isinstance(k, UniqueConstraint)]
            if rules:
                out += ["", "Checks: " + "; ".join(f"`{r}`" for r in sorted(rules)) + "."]
            if unique:
                out += ["", "Unique: " + "; ".join(sorted(unique)) + "."]
            out.append("")
    return "\n".join(out)


def kpi_dictionary() -> str:
    out = ["# KPI dictionary", "",
           "Generated by `python -m scripts.data_docs`. Two groups: headline measures calculated from records, and KPIs whose values are recorded each period.", "",
           "## Headline measures", "", "Always calculated, never typed in. Shown on the Executive Overview.", "",
           "| Measure | Definition | Formula | Source |", "|---|---|---|---|",
           "| Active Projects | Projects with status Active | Count | projects |",
           "| On-Time Delivery Rate | Share of projects completed in the selected period by their target date | Completed on or before target / completed with a target date × 100 | projects |",
           "| Budget Utilization | Share of approved budget already spent, active projects with an approved budget | Actual expenditure / approved budget × 100 | budgets, expenses |",
           "| Resource Utilization | Share of available hours already planned, next six weeks | Allocated hours / available capacity × 100 | project_assignments, tasks, resource_availability |",
           "| Projects Requiring Attention | Open projects with at least one warning or critical flag | Count | See [analytics methodology](analytics-method.md#project-health) |", "",
           "A measure with a missing or zero denominator shows “Not available”, never 0.", "",
           "## Recorded KPIs in the demonstration workspace", "",
           "**The baselines and targets are fictional demonstration values.** MORE's own must be agreed with each KPI owner before use.", "",
           "| KPI | Definition | Formula | Unit | Baseline | Target | Desired direction | Frequency | Source |", "|---|---|---|---|---|---|---|---|---|"]
    with system_session() as db:
        rows = db.scalars(select(Kpi).where(Kpi.data_origin == "synthetic").order_by(Kpi.id)).all()
    for k in rows:
        values = {f: getattr(k, f) for f in ("name", "definition", "formula", "unit", "baseline", "target", "direction", "frequency", "data_source")}
        values["unit"] = k.unit or "count"
        out.append("| " + " | ".join(f"{v:g}" if isinstance(v, float) else str(v) for v in values.values()) + " |")
    out += ["", "Comparisons shown for each KPI: month over month and quarter over quarter (monthly KPIs), year over year, target variance, share of the way from baseline to target, and benchmark when a source is recorded. A comparison whose earlier period is missing is reported as missing.", ""]
    return "\n".join(out)


def main() -> None:
    listed = [n for _, names in GROUPS.values() for n in names]
    assert sorted(listed) == sorted(Base.metadata.tables), set(Base.metadata.tables) ^ set(listed)
    for name, text in (("appendix/11-entity-relationship-diagram.md", erd()), ("appendix/12-data-dictionary.md", dictionary()), ("kpi-dictionary.md", kpi_dictionary())):
        (DOCS / name).write_text(text)
        print(name)


if __name__ == "__main__":
    main()
