export type Role = "executive" | "analyst" | "manager" | "coordinator" | "employee" | "viewer" | "admin";
export interface Me {
  id: number; name: string; email: string; role: Role; role_name: string; department_id: number | null; department_code: string | null; employee_id: number | null; today: string;
  workspace: { name: string; is_demo: boolean; more_departments?: boolean }; permissions: string[]; scope: string; finance_scope: "all" | "department" | "none"; sees_participants: boolean; title?: string | null;
}
export interface Flag { key: string; severity: "critical" | "warning" | "info"; text: string }
export interface ProjectRow {
  id: number; code: string; name: string; department_id: number; department: string; status: string; owner_id: number | null; owner: string | null; objective_id: number | null; objective: string | null;
  start_date: string | null; target_date: string | null; completed_date: string | null; last_update: string | null; next_action: string; progress: number | null; planned_progress: number | null; health: string; flags: Flag[];
  score: number | null; recommendation: string | null; override: string | null; estimated_hours: number | null; actual_hours: number; tasks: number; tasks_done: number; tasks_overdue: number; blockers: string;
  mandatory: boolean; finance_visible: boolean; approved_budget: number | null; actual_cost: number | null; budget_utilization: number | null; requested_budget: number | null; estimate_at_completion: number | null;
}
export interface Insight { key: string; severity: "critical" | "warning" | "info"; title: string; evidence: string[]; impact: string; action: string; link: string; link_label: string; category: string; project_ids: number[]; department: string | null }
export interface Task {
  id: number; title: string; description: string; project_id: number; project: string; department_id: number; parent_id: number | null; meeting_id: number | null; assignee_id: number | null; assignee: string | null; status: string; priority: string;
  start_date: string | null; due_date: string | null; completed_date: string | null; estimated_hours: number | null; actual_hours: number; recurrence: string; blocker: string; link: string; depends_on: { id: number; title: string; done: boolean }[];
  waiting: boolean; overdue: boolean; subtasks: number; subtasks_done: number;
}
export interface Lookup { id: number; label: string }
export interface FieldMeta { name: string; label: string; type: string; options: string[] | null; ref: string | null; required: boolean; default: unknown; help: string | null; money: boolean }
export interface Meta { key: string; label: string; fields: FieldMeta[]; can_write: boolean; importable: boolean }
export type Row = Record<string, any> & { id: number };
export interface WeekCell { week: string; available: number; allocated: number; utilization: number | null; remaining: number; overallocated: number; leave: number }
export interface PersonLoad { employee_id: number; name: string; title: string; department_id: number; department: string; employment_type: string; skills: Record<string, number>; weekly_hours: number; weeks: WeekCell[]; available: number; allocated: number; utilization: number | null; remaining: number; overallocated: number; peak_utilization: number | null; projects: { project_id: number; code: string; name: string; hours_per_week: number }[] }
export interface Brief { project_id: number; code: string; name: string; department: string; status: string; score: number | null }
export interface ScenarioMetrics { projects: number; total_cost: number; hire_cost: number; budget_remaining: number | null; hours_available: number; hours_needed: number; utilization: number | null; unmet_hours: number; named_overallocated_hours: number; achievable_value: number | null; committed_value: number; projects_postponed: number; projects_delayed: number }
export interface ScenarioResult { feasible: boolean; message: string; shortages: string[]; postponed: (Brief & { weekly_hours: number; forward_cost: number })[]; timeline: (Brief & { target: string | null; projected: string; delay_weeks: number; staffed_share: number })[]; skills: { skill: string; needed: number; available: number; people: number; load: number | null }[]; metrics: ScenarioMetrics }
export interface Assumption { kind: string; label?: string; params: Record<string, any> }
export interface Scenario { id: number; name: string; description: string; status: string; results: ScenarioResult | null; calculated_at: string | null; created_by: string; approved_by: string | null; approved_on: string | null; outdated: boolean; assumptions: Assumption[] }
export interface Criterion { key: string; name: string; weight: number; saved_weight: number; rubric: Record<string, string> }
export interface RankedProject { project_id: number; code: string; name: string; department: string; department_id: number; status: string; score: number | null; saved_score: number | null; calculated: string | null; recommendation: string | null; override: string | null; breakdown: { key: string; weight: number; score: number | null; points: number | null; max_points: number }[]; missing: string[]; impact: number | null; alignment: number | null; effort_hours: number | null; cost: number | null; objective: string | null; mandatory: boolean; rank: number; rank_change: number }
export interface Ranking { criteria: Criterion[]; projects: RankedProject[]; unscored: RankedProject[]; preview: boolean; thresholds: { prioritize: number; proceed: number; reassess: number } }
export interface Evaluations { history: { id: number; date: string; evaluator: string; note: string; score: number | null; is_current: boolean; scores: { key: string; score: number; evidence: string }[] }[]; overrides: { id: number; recommendation: string; justification: string; by: string; date: string; is_active: boolean }[] }
export interface Kpi { id: number; name: string; definition: string; formula: string; unit: string; baseline: number | null; target: number | null; benchmark: number | null; benchmark_source: string; direction: string; frequency: string; owner: string | null; data_source: string; department: string | null; objective: string | null; project_id: number | null; actual: number | null; period: string | null; target_met: boolean | null; progress_to_target: number | null; trend: string | null; mom: Change | null; qoq: Change | null; yoy: Change | null; history: { period: string; value: number }[] }
export interface Change { previous: number; change: number; percent: number | null; improved: boolean | null }
export interface ProjectDetail extends ProjectRow { description: string; business_objective: string; sponsor: string | null; sponsor_id: number | null; expected_impact: string; success_metrics: string; next_action_date: string | null; progress_method: string; is_mandatory: boolean; depends_on?: { id: number; name: string; status: string }[]; transitions?: string[]; can_edit?: boolean }
export interface ProjectDetail { finance: Record<string, any> | null; skills: Record<string, number>; remaining_hours: number | null; weekly_need: number | null; required_by: { id: number; name: string; status: string }[]; completion_estimate: { available: boolean; date?: string; days_from_target?: number; note?: string; reason?: string }; can_edit_tasks: boolean }
