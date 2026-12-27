"""End-to-end behavior through the API, one test per requirement in the product brief where possible."""
import io
import json
from datetime import timedelta

import pytest
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from app.core.db import DbContext, scoped_session, system_session
from app.models import Participant, Project

from .conftest import AS_OF, SEEDED, sign_in

pytestmark = pytest.mark.usefixtures("database")


def new_project(client, ids, name="Test initiative", **extra):
    body = {"name": name, "department_id": ids["departments"]["COMMUNITY"], "business_objective": "Test objective", "start_date": str(AS_OF), "target_date": str(AS_OF + timedelta(weeks=10)), "estimated_hours": 100, "requested_budget": 5000} | extra
    r = client.post("/api/projects", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


FULL = {"strategic_alignment": 4, "expected_impact": 4, "financial_feasibility": 4, "resource_availability": 4, "implementation_feasibility": 4, "time_sensitivity": 4}


def activate(client, ids, name="Test initiative"):
    pid = new_project(client, ids, name)
    assert client.post(f"/api/prioritization/projects/{pid}/evaluate", json={"scores": FULL}).status_code == 201
    for s in ("Approved", "Active"):
        r = client.post(f"/api/projects/{pid}/status", json={"status": s})
        assert r.status_code == 200, r.text
    return pid


# 1
def test_new_project_updates_dashboard(executive, ids):
    before = executive.get("/api/overview").json()["kpis"]["active_projects"]
    activate(executive, ids)
    assert executive.get("/api/overview").json()["kpis"]["active_projects"] == before + 1


def test_proposal_cannot_skip_evaluation(executive, ids):
    pid = new_project(executive, ids)
    assert executive.post(f"/api/projects/{pid}/status", json={"status": "Active"}).status_code == 422
    executive.post(f"/api/projects/{pid}/status", json={"status": "Under Evaluation"})
    r = executive.post(f"/api/projects/{pid}/status", json={"status": "Approved"})
    assert r.status_code == 422 and "evaluation" in r.json()["detail"]


# 2
def test_assigning_a_task_changes_workload(executive, ids):
    pid, who = activate(executive, ids), ids["people"]["Marcus Bell"]["id"]
    hours = lambda: next(r for r in executive.get("/api/resources/capacity?weeks=6").json()["people"] if r["employee_id"] == who)["allocated"]  # noqa: E731
    before = hours()
    r = executive.post("/api/tasks", json={"project_id": pid, "title": "Analyze results", "assignee_id": who, "estimated_hours": 20, "start_date": str(AS_OF), "due_date": str(AS_OF + timedelta(days=11))})
    assert r.status_code == 201
    assert hours() == pytest.approx(before + 20, abs=0.1)


# 3
def test_expense_updates_budget_utilization(executive, ids):
    pid = activate(executive, ids)
    executive.post("/api/records/budgets", json={"project_id": pid, "category": "Materials", "amount": 1000, "approved_on": str(AS_OF)})
    r = executive.post("/api/records/expenses", json={"reference": "T-1", "project_id": pid, "category": "Materials", "description": "Paint", "amount": 250, "expense_date": str(AS_OF)})
    assert r.status_code == 201, r.text
    assert executive.get(f"/api/projects/{pid}").json()["finance"]["budget_utilization"] == 25
    dup = executive.post("/api/records/expenses", json={"reference": "T-1", "project_id": pid, "category": "Materials", "description": "Paint", "amount": 250, "expense_date": str(AS_OF)})
    assert dup.status_code == 409


# 4
def test_milestones_and_tasks_drive_progress(executive, ids):
    pid = activate(executive, ids)
    progress = lambda: executive.get(f"/api/projects/{pid}").json()["progress"]  # noqa: E731
    assert progress() is None
    m = [executive.post("/api/records/milestones", json={"project_id": pid, "name": f"M{i}", "due_date": str(AS_OF), "weight": w}).json()["id"] for i, w in enumerate((1, 3))]
    assert progress() == 0
    executive.patch(f"/api/records/milestones/{m[1]}", json={"completed_date": str(AS_OF)})
    assert progress() == 0.75
    for h, s in ((10, "Done"), (30, "To Do")):
        executive.post("/api/tasks", json={"project_id": pid, "title": f"Task {h}", "estimated_hours": h, "status": s})
    assert progress() == 0.5  # (0.75 milestones + 0.25 tasks) / 2


# 5
def test_weights_change_ranking_and_are_validated(executive):
    base = executive.get("/api/prioritization").json()
    keys = [c["key"] for c in base["criteria"]]
    heavy = {k: 0.0 for k in keys} | {"implementation_feasibility": 1.0}
    preview = executive.get("/api/prioritization", params={"weights": ",".join(f"{k}:{v}" for k, v in heavy.items())}).json()
    assert preview["preview"] and [p["project_id"] for p in preview["projects"]] != [p["project_id"] for p in base["projects"]]
    assert executive.get("/api/prioritization").json()["projects"][0]["score"] == base["projects"][0]["score"]
    assert executive.put("/api/prioritization/weights", json={"weights": {k: 0.2 for k in keys}}).status_code == 422
    assert executive.put("/api/prioritization/weights", json={"weights": heavy}).status_code == 200
    assert executive.get("/api/prioritization").json()["projects"][0]["project_id"] == preview["projects"][0]["project_id"]
    executive.put("/api/prioritization/weights", json={"weights": {c["key"]: c["saved_weight"] for c in base["criteria"]}})


def test_incomplete_evaluation_has_no_score(executive, ids):
    pid = new_project(executive, ids)
    r = executive.post(f"/api/prioritization/projects/{pid}/evaluate", json={"scores": {"expected_impact": 5}}).json()
    assert r["score"] is None and len(r["missing"]) == 5
    assert pid in [p["project_id"] for p in executive.get("/api/prioritization").json()["unscored"]]


def test_override_needs_justification_and_keeps_history(executive, ids):
    pid = ids["projects"]["Quarterly Print Magazine"]["id"]
    assert executive.post(f"/api/prioritization/projects/{pid}/override", json={"recommendation": "Reassess", "justification": "short"}).status_code == 422
    assert executive.post(f"/api/prioritization/projects/{pid}/override", json={"recommendation": "Reassess", "justification": "Donors value the printed edition highly."}).status_code == 201
    assert executive.get(f"/api/projects/{pid}").json()["recommendation"] == "Reassess"
    executive.delete(f"/api/prioritization/projects/{pid}/override")
    assert executive.get(f"/api/projects/{pid}").json()["recommendation"] == "Defer"
    assert len(executive.get(f"/api/projects/{pid}/evaluations").json()["overrides"]) == 1


# 6, 19
def test_optimizer_limits_and_infeasibility(executive):
    r = executive.post("/api/prioritization/optimize", json={"keep_active": False}).json()
    assert r["status"] == "optimal" and r["totals"]["forward_cost"] <= r["totals"]["budget"]
    assert all(p["used"] <= p["available"] + 0.1 for p in r["people"])
    assert all(p["reason"] for p in r["deferred"])
    bad = executive.post("/api/prioritization/optimize", json={"capacity_percent": 20}).json()
    assert bad["status"] == "infeasible" and bad["shortages"]


# 7
def snapshot(tables=("projects", "project_assignments", "employees", "project_financials", "org_settings", "expenses")):
    with system_session() as db:
        return {t: db.execute(text(f"SELECT md5(string_agg(x::text, '|' ORDER BY id)) FROM {t} x")).scalar() for t in tables}


def test_scenarios_never_touch_live_records(executive, ids):
    before = snapshot()
    p, q = ids["projects"]["Quarterly Print Magazine"]["id"], ids["projects"]["MOREtv Season 2"]["id"]
    body = {"name": "Everything", "assumptions": [
        {"kind": "add_project", "params": {"name": "New", "department_id": ids["departments"]["YOUTH"], "start_date": str(AS_OF), "target_date": str(AS_OF + timedelta(weeks=6)), "estimated_hours": 100, "cost": 900, "skills": {"Program Facilitation": 1}}},
        {"kind": "postpone_project", "params": {"project_id": p, "weeks": 6}}, {"kind": "budget_change", "params": {"amount": -10000}}, {"kind": "add_employee", "params": {"weekly_hours": 10, "skills": ["Social Media"], "hourly_cost": 20}},
        {"kind": "availability_change", "params": {"employee_id": ids["people"]["Leo Martins"]["id"], "weekly_hours": 30}}, {"kind": "deadline_change", "params": {"project_id": q, "target_date": str(AS_OF + timedelta(weeks=20))}},
        {"kind": "reallocate_staff", "params": {"employee_id": ids["people"]["Leo Martins"]["id"], "from_project_id": q, "to_project_id": p, "weekly_hours": 5}}, {"kind": "priority_change", "params": {"project_id": p, "score": 80}}, {"kind": "cost_change", "params": {"project_id": q, "percent": 20}},
    ]}
    assert executive.post("/api/scenarios/simulate", json=body).status_code == 200
    saved = executive.post("/api/scenarios", json=body)
    assert saved.status_code == 201, saved.text
    assert snapshot() == before
    executive.delete(f"/api/scenarios/{saved.json()['id']}")


def test_seeded_scenarios_tell_the_expected_story(executive):
    a, b, c = executive.get("/api/scenarios").json()[:3]
    assert not a["results"]["feasible"] and "Program Facilitation" in a["results"]["shortages"][0]
    assert b["results"]["feasible"] and c["results"]["feasible"]
    assert b["results"]["metrics"]["hire_cost"] > 0


def test_only_the_executive_can_apply_a_scenario(executive, analyst, ids):
    body = {"name": "Pause magazine", "assumptions": [{"kind": "pause_project", "params": {"project_id": ids["projects"]["Quarterly Print Magazine"]["id"]}}]}
    sid = analyst.post("/api/scenarios", json=body).json()["id"]
    approve = {"confirm": True, "rationale": "Frees content time for enrollment."}
    assert analyst.post(f"/api/scenarios/{sid}/apply", json=approve).status_code == 403
    assert executive.post(f"/api/scenarios/{sid}/apply", json={"confirm": False, "rationale": "Frees content time."}).status_code == 422
    assert executive.post(f"/api/scenarios/{sid}/apply", json=approve).status_code == 200
    pid = body["assumptions"][0]["params"]["project_id"]
    assert executive.get(f"/api/projects/{pid}").json()["status"] == "On Hold"
    assert executive.post(f"/api/scenarios/{sid}/apply", json=approve).status_code == 409
    executive.post(f"/api/projects/{pid}/status", json={"status": "Active"})


# 8
def test_decision_report_keeps_the_plan_that_was_decided_on(executive, ids):
    body = {"name": "Add an impact check", "assumptions": [{"kind": "budget_change", "params": {"amount": 1000}}]}
    applied, waiting = (executive.post("/api/scenarios", json=body | {"name": n}).json()["id"] for n in ("Decided option", "Waiting option"))
    before = executive.get("/api/scenarios/baseline").json()["metrics"]["budget_remaining"]
    assert not next(s for s in executive.get("/api/scenarios").json() if s["id"] == waiting)["outdated"]
    assert executive.post(f"/api/scenarios/{applied}/apply", json={"confirm": True, "rationale": "A small reserve is sensible"}).status_code == 200
    report = executive.get("/api/reports/executive_decision").json()
    options = next(s for s in report["sections"] if s["title"] == "Options compared")["table"]["rows"]
    assert options[0][0] == "Plan before the decision" and options[0][4] == pytest.approx(before)
    assert next(s for s in executive.get("/api/scenarios").json() if s["id"] == waiting)["outdated"]
    assert executive.post(f"/api/scenarios/{waiting}/recalculate").status_code == 200
    assert not next(s for s in executive.get("/api/scenarios").json() if s["id"] == waiting)["outdated"]
    for s in executive.get("/api/scenarios").json():  # leave the shared workspace as it was
        if s["id"] == waiting:
            executive.delete(f"/api/scenarios/{waiting}")
    executive.put("/api/settings", json={"forward_budget": executive.get("/api/settings").json()["analysis"]["forward_budget"] - 1000})


def test_reports_reconcile_with_source_records(executive):
    r = executive.get("/api/reports/financial_variance").json()
    totals = {x["label"]: x["value"] for x in r["sections"][0]["metrics"]}
    rows = r["sections"][1]["table"]["rows"]
    with system_session() as db:
        spent = float(db.execute(text("SELECT sum(e.amount) FROM expenses e JOIN projects p ON p.id = e.project_id JOIN organizations o ON o.id = p.org_id WHERE o.data_origin = 'synthetic' AND e.status = 'Actual' AND p.status IN ('Active','Approved','On Hold') AND EXISTS (SELECT 1 FROM budgets b WHERE b.project_id = p.id)")).scalar())
    assert totals["Spent"] == pytest.approx(spent, abs=0.01)
    assert executive.get("/api/finance").json()["totals"]["actual_cost"] == pytest.approx(spent, abs=0.01)
    assert sum(x[3] or 0 for x in rows) == pytest.approx(totals["Approved budget"], abs=0.01)


@pytest.mark.parametrize("key", ["weekly_briefing", "monthly_performance", "project_status", "financial_variance", "resource_utilization", "portfolio_recommendation", "executive_decision", "youth_impact", "marketing_performance", "leadership_agenda"])
def test_every_report_exports(executive, key):
    assert executive.get(f"/api/reports/{key}").json()["sections"]
    assert executive.get(f"/api/reports/{key}?format=pdf").content.startswith(b"%PDF")
    book = load_workbook(io.BytesIO(executive.get(f"/api/reports/{key}?format=xlsx").content))
    assert book.sheetnames[0] == "Summary" and len(book["Summary"]._images) == 1  # The logo.
    assert "synthetic" in executive.get(f"/api/reports/{key}?format=csv").text.lower()


# 9
def test_role_restrictions(clients, ids):
    viewer, employee, coordinator, manager, analyst = (clients(r) for r in ("viewer", "employee", "coordinator", "manager", "analyst"))
    for path in ("/api/finance", "/api/records/expenses", "/api/records/property_opportunities", "/api/reports/financial_variance"):
        assert viewer.get(path).status_code == 403, path
    assert viewer.post("/api/tasks", json={"project_id": ids["projects"]["MOREtv Season 2"]["id"], "title": "Nope"}).status_code == 403
    assert all(p["approved_budget"] is None for p in viewer.get("/api/projects").json())
    assert all(p["hourly_cost"] is None for p in manager.get("/api/resources/people").json())
    assert analyst.get("/api/records/participants").status_code == 403
    assert coordinator.get("/api/records/participants").json()["total"] > 100
    assert manager.get("/api/records/participants").status_code == 403
    visible = [p for p in manager.get("/api/projects").json() if p["finance_visible"]]
    assert {p["department"] for p in visible} == {"Marketing & MOREtv"}
    assert {e["_labels"]["project_id"] for e in manager.get("/api/records/expenses").json()["items"]} <= {f"{p['code']} {p['name']}" for p in visible}
    assert manager.patch(f"/api/projects/{ids['projects']['Community Garden Network']['id']}", json={"next_action": "x"}).status_code == 403
    assert manager.get("/api/scenarios").status_code == 403
    assert employee.get("/api/users").status_code == 403
    assert employee.get("/api/audit").status_code == 403


def test_employee_can_update_only_own_tasks(clients, executive, ids):
    employee = clients("employee")
    mine = employee.get("/api/tasks", params={"assignee_id": ids["people"]["Leo Martins"]["id"], "status": "open"}).json()["items"][0]
    other = executive.get("/api/tasks", params={"assignee_id": ids["people"]["Lucia Moretti"]["id"], "status": "open"}).json()["items"][0]
    assert employee.patch(f"/api/tasks/{mine['id']}", json={"status": "Blocked", "blocker": "Waiting for footage"}).status_code == 200
    assert employee.patch(f"/api/tasks/{mine['id']}", json={"assignee_id": 1}).status_code == 403
    assert employee.patch(f"/api/tasks/{other['id']}", json={"status": "In Progress"}).status_code == 403


def test_row_level_security_holds_without_the_api(orgs):
    """Even a query with no filter returns nothing the role may not see."""
    base = {"org_id": orgs["synthetic"], "data_origin": "synthetic", "user_id": 1, "department_id": None}
    with scoped_session(DbContext(**base, finance_scope="none", participant_access=False, role="viewer")) as db:
        for table in ("expenses", "budgets", "employee_rates", "participants", "surveys", "attendance", "property_opportunities", "scenarios"):
            assert db.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0, table
        assert db.execute(text("SELECT count(*) FROM projects")).scalar() > 0
        assert db.execute(text("SELECT sum(amount) FROM analytics.fact_expense")).scalar() is None
        with pytest.raises(DBAPIError):
            db.execute(text("DELETE FROM audit_logs"))
    with scoped_session(DbContext(orgs["operational"], "operational", 1, None, "all", True, "executive")) as db:
        assert db.execute(text("SELECT count(*) FROM projects")).scalar() == 0
        assert db.execute(text("SELECT count(*) FROM analytics.v_program_outcomes")).scalar() == 0


def test_sign_in_protections(database):
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    assert c.get("/api/projects").status_code == 401
    assert c.post("/api/auth/login", json={"email": "viewer@demo.more360", "password": "wrong"}).status_code == 401
    good = sign_in("viewer@demo.more360")
    assert good.post("/api/views", json={"page": "p", "name": "v", "filters": {}}, headers={"x-more360": ""}).status_code == 403


@pytest.fixture
def supabase(monkeypatch, database):
    """Sign-in through a stand-in for the Supabase token endpoint. No live project is contacted."""
    import httpx
    import jwt
    from cryptography.hazmat.primitives.asymmetric import ec

    from app.api import auth
    from app.core import security
    from app.core.config import get_settings
    from app.models import User
    s, private = get_settings(), ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(s, "auth_provider", "supabase")
    monkeypatch.setattr(s, "supabase_url", "https://project.example")
    monkeypatch.setattr(s, "supabase_anon_key", "anon")
    monkeypatch.setattr(security, "supabase_keys", lambda _url: type("Keys", (), {"get_signing_key_from_jwt": lambda self, _t: type("Key", (), {"key": private.public_key()})()})())
    state = {"confirmed": "2026-01-01T00:00:00Z", "audience": "authenticated", "down": False}

    def answer(request: httpx.Request) -> httpx.Response:
        if state["down"]:
            raise httpx.ConnectError("down")
        body = json.loads(request.content)
        if body["password"] != "right":
            return httpx.Response(400, json={"error": "invalid_grant"})
        token = jwt.encode({"sub": "sub-" + body["email"], "aud": state["audience"], "exp": 4102444800}, private, algorithm="ES256")
        return httpx.Response(200, json={"access_token": token, "expires_in": 3600, "user": {"id": "sub-" + body["email"], "email": body["email"], "email_confirmed_at": state["confirmed"]}})

    monkeypatch.setattr(auth, "supabase_client", lambda: httpx.Client(transport=httpx.MockTransport(answer)))
    yield state
    with system_session() as db:
        db.query(User).update({User.auth_subject: None})
        db.commit()


def test_supabase_sign_in(supabase):
    from fastapi.testclient import TestClient

    from app.main import app

    def attempt(email, password="right"):
        c = TestClient(app, headers={"x-more360": "1"})
        return c, c.post("/api/auth/login", json={"email": email, "password": password}).status_code

    assert attempt("viewer@demo.more360", "wrong")[1] == 401
    assert attempt("stranger@example.org")[1] == 403
    supabase["confirmed"] = None
    assert attempt("viewer@demo.more360")[1] == 403, "an unconfirmed address must not be linked to a user"
    supabase["confirmed"] = "2026-01-01T00:00:00Z"
    client, status = attempt("viewer@demo.more360")
    assert status == 200 and client.get("/api/auth/me").json()["role"] == "viewer"
    supabase["audience"] = "someone-else"
    client, _ = attempt("viewer@demo.more360")
    assert client.get("/api/auth/me").status_code == 401
    supabase["down"] = True
    assert attempt("viewer@demo.more360")[1] == 503


def test_closed_projects_leave_no_open_work(executive):
    closed = {p["id"] for p in executive.get("/api/projects").json() if p["status"] in ("Completed", "Cancelled")}
    items = executive.get("/api/tasks", params={"status": "open", "limit": 1000}).json()["items"]
    assert closed and items and not closed & {t["project_id"] for t in items}
    one = executive.get(f"/api/tasks/{items[0]['id']}").json()
    assert one["title"] == items[0]["title"]
    assert executive.get("/api/tasks/999999").status_code == 404
    assert executive.patch(f"/api/tasks/{items[0]['id']}", json={"link": "javascript:alert(1)"}).status_code == 422


# 10
def test_synthetic_rows_cannot_enter_the_organization_workspace(orgs, clients):
    with system_session() as db, pytest.raises(IntegrityError):
        dept = db.execute(text("SELECT id FROM departments WHERE org_id = :o LIMIT 1"), {"o": orgs["operational"]}).scalar()
        db.add(Project(org_id=orgs["operational"], data_origin="synthetic", code="X", name="Bad", department_id=dept))
        db.commit()
    org = clients("executive", "org")
    demo_project = clients("executive").get("/api/projects").json()[0]["id"]
    r = org.post("/api/tasks", json={"project_id": demo_project, "title": "Cross-workspace"})
    assert r.status_code == 422
    r = org.post("/api/records/kpis", json={"name": "K", "project_id": demo_project})
    assert r.status_code == 422 and "does not exist" in r.json()["detail"]
    r = upload(org, "funding_sources", "name,total_amount\nSynthetic demo data grant,100\n")
    assert r["valid_count"] == 0 and "synthetic" in r["errors"][0]["errors"][0]


# 11
def upload(client, key, content, mapping=None, name="file.csv"):
    r = client.post("/api/imports/preview", data={"resource_key": key, "mapping": json.dumps(mapping) if mapping else ""}, files={"file": (name, content if isinstance(content, bytes) else content.encode())})
    assert r.status_code == 200, r.text
    return r.json()


def test_import_preview_validation_and_commit(executive):
    csv = "reference,project_id,category,description,amount,expense_date\nIMP-1,PRJ-001,Materials,Good,120.50,2026-01-05\nIMP-1,PRJ-001,Materials,Repeat,1,2026-01-05\nIMP-2,PRJ-999,Materials,Bad project,10,2026-01-05\nIMP-3,PRJ-001,Snacks,Bad category,10,2026-01-05\nIMP-4,PRJ-001,Materials,Bad date,ten,05/01/2026\n"
    p = upload(executive, "expenses", csv)
    assert (p["valid_count"], p["duplicate_count"], p["error_count"]) == (1, 1, 3)
    text_ = " ".join(e for x in p["errors"] for e in x["errors"])
    for part in ("PRJ-999", "Snacks", "not a date", "not a number"):
        assert part in text_
    total = lambda: executive.get("/api/records/expenses?limit=1").json()["total"]  # noqa: E731
    before = total()
    assert executive.post(f"/api/imports/{p['id']}/commit").json() == {"imported": 1}
    assert total() == before + 1
    assert executive.post(f"/api/imports/{p['id']}/commit").status_code == 409
    assert upload(executive, "expenses", csv)["valid_count"] == 0


def test_import_rejects_unusable_files(executive):
    post = lambda name, raw: executive.post("/api/imports/preview", data={"resource_key": "expenses"}, files={"file": (name, raw)})  # noqa: E731
    assert post("a.exe", b"x").status_code == 422 and post("a.xlsx", b"not a workbook").status_code == 422 and post("a.csv", b"").status_code == 422
    assert "Map a column" in upload(executive, "expenses", "foo,bar\n1,2\n")["errors"][0]["errors"][0]


def test_templates_round_trip(executive):
    for t in executive.get("/api/imports/types").json():
        r = executive.get(f"/api/imports/template/{t['key']}")
        assert [c.value for c in load_workbook(io.BytesIO(r.content))["Data"][1]] == [f["name"] for f in t["fields"]]


# 12, 20
QUESTIONS = {"Which projects require immediate attention?": "attention", "Why is the marketing department overallocated?": "overallocation", "Which team has the most work?": "overallocation", "Which projects have been inactive for two weeks?": "inactive", "Can we accommodate another initiative next month?": "accommodate",
             "Which department has the largest budget variance?": "variance", "What were our major accomplishments this month?": "accomplishments", "What should leadership discuss in its next meeting?": "agenda", "Summarize the youth entrepreneurship program.": "program_summary",
             "Compare the current portfolio with Scenario B.": "compare_scenario", "Explain the recommended scenario.": "explain_recommendation"}


@pytest.mark.parametrize("question,expected", QUESTIONS.items())
def test_assistant_offline_answers_with_real_records(executive, question, expected):
    r = executive.post("/api/assistant/ask", json={"question": question}).json()
    assert r["analysis"] == expected and r["written_by"] == "rules"
    assert r["answer"] and r["metrics"] and r["records"] and r["recommendation"] and r["limitations"]
    for x in r["records"]:
        if x["link"].startswith("/projects/"):
            assert executive.get(f"/api/projects/{x['link'].split('/')[2].split('?')[0]}").status_code == 200


def test_assistant_respects_permissions_and_admits_limits(clients):
    r = clients("viewer").post("/api/assistant/ask", json={"question": "Which department has the largest budget variance?"}).json()
    assert "restricted" in r["answer"] and not r["metrics"]
    assert clients("executive").post("/api/assistant/ask", json={"question": "What is the weather in Paris?"}).json()["analysis"] is None


def test_language_model_text_is_rejected_when_it_invents_numbers():
    import httpx

    from app.services.ai_provider import OpenAIProvider, grounded
    assert grounded("There are 12 projects", '{"a": "12 of 1,200"}') and not grounded("There are 13 projects", '{"a": "12"}')
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"answer": "Spending rose 47%.", "interpretation": "", "recommendation": ""})}}]})

    provider = OpenAIProvider(httpx.Client(base_url="https://model.invalid/v1", transport=httpx.MockTransport(handler)))
    assert provider.rewrite("q", {"answer": "Spending is 40"}) is None
    assert sent[0]["response_format"]["type"] == "json_schema"


# 13
def test_empty_workspace_makes_no_claims(clients):
    org = clients("executive", "org")
    o = org.get("/api/overview").json()
    assert o["insights"] == [] and o["kpis"]["on_time_rate"] is None and o["kpis"]["budget_utilization"] is None and not o["has_data"]
    for path in ("/api/finance", "/api/performance/kpis", "/api/performance/early-warnings", "/api/performance/cohorts", "/api/prioritization", "/api/prioritization/sensitivity", "/api/resources/capacity", "/api/departments/youth", "/api/departments/marketing", "/api/departments/realestate",
                 "/api/departments/energy", "/api/departments/digital", "/api/departments/community", "/api/departments/admin", "/api/finance/cost-effectiveness", "/api/reports/weekly_briefing", "/api/reports/youth_impact", "/api/scenarios"):
        assert org.get(path).status_code == 200, path
    assert "no records" in org.post("/api/assistant/ask", json={"question": "Which projects need attention?"}).json()["answer"]
    assert org.post("/api/prioritization/optimize", json={}).status_code == 422


# 15, 18
def test_date_filters_change_history(executive):
    now = executive.get("/api/overview").json()["kpis"]
    past = executive.get("/api/overview", params={"date_from": str(AS_OF - timedelta(days=500)), "date_to": str(AS_OF - timedelta(days=400))}).json()["kpis"]
    assert past["active_ids"] != now["active_ids"] and not past["is_current"]
    long, short = (executive.get("/api/finance", params={"date_from": str(AS_OF - timedelta(days=d))}).json()["period"]["spent"] for d in (365, 30))
    assert long > short > 0


# 16
def test_circular_dependencies_are_rejected(executive, ids):
    a, b, c = (new_project(executive, ids, f"Dep {x}") for x in "ABC")
    link = lambda x, y: executive.post("/api/records/project_dependencies", json={"project_id": x, "depends_on_id": y}).status_code  # noqa: E731
    assert (link(a, b), link(b, c), link(c, a), link(a, a)) == (201, 201, 422, 422)
    pid = activate(executive, ids)
    t = [executive.post("/api/tasks", json={"project_id": pid, "title": f"T{i}"}).json()["id"] for i in range(3)]
    dep = lambda x, y: executive.patch(f"/api/tasks/{x}", json={"depends_on": [y]})  # noqa: E731
    assert dep(t[0], t[1]).status_code == 200 and dep(t[1], t[2]).status_code == 200
    r = dep(t[2], t[0])
    assert r.status_code == 422 and "Circular" in r.json()["detail"]
    assert executive.patch(f"/api/tasks/{t[0]}", json={"status": "Done"}).status_code == 422


# operations
def test_recurring_task_creates_the_next_one(executive, ids):
    pid = activate(executive, ids)
    t = executive.post("/api/tasks", json={"project_id": pid, "title": "Report", "recurrence": "Monthly", "due_date": "2026-01-31"}).json()
    assert executive.patch(f"/api/tasks/{t['id']}", json={"status": "Done"}).json()["next_occurrence"] == "2026-02-28"


def test_archive_and_restore(executive, ids):
    pid = new_project(executive, ids)
    executive.post(f"/api/projects/{pid}/status", json={"status": "Cancelled", "reason": "Duplicate"})
    assert executive.post(f"/api/projects/{pid}/archive").json()["status"] == "Archived"
    assert executive.patch(f"/api/projects/{pid}", json={"name": "Changed"}).status_code == 409
    assert executive.post(f"/api/projects/{pid}/restore").json()["status"] == "Cancelled"
    assert any("Archived" in a["summary"] for a in executive.get(f"/api/projects/{pid}/activity").json())


def test_every_insight_is_complete():
    items = SEEDED["insights"]
    assert len(items) >= 8
    assert all(i["title"] and i["evidence"] and i["impact"] and i["action"] and i["link"] for i in items)
    keys = " ".join(i["key"] for i in items)
    for expected in ("inactive", "capacity", "conflict", "budget", "overdue", "dependency", "no_owner", "low-value", "proposal"):
        assert expected in keys, expected


def test_automation_is_idempotent(executive):
    executive.post("/api/automation/run")
    assert executive.post("/api/automation/run").json()["sent"] == 0
    assert executive.get("/api/notifications").json()["unread"] > 0


def test_audit_trail_hides_money(clients, executive, ids):
    pid = ids["projects"]["MOREtv Season 2"]["id"]
    f = executive.get(f"/api/projects/{pid}/money").json()["financial_id"]
    executive.patch(f"/api/records/project_financials/{f}", json={"remaining_cost": 13579})
    assert "13579" not in clients("admin").get("/api/audit?limit=500").text


def test_all_pages_load_for_every_role(clients):
    paths = ["/api/overview", "/api/my-workspace", "/api/projects", "/api/tasks", "/api/resources/capacity", "/api/resources/people", "/api/prioritization", "/api/prioritization/sensitivity", "/api/performance/kpis", "/api/performance/departments", "/api/performance/impact", "/api/performance/cohorts",
             "/api/performance/early-warnings", "/api/departments", "/api/notifications", "/api/automation", "/api/settings", "/api/assistant/info", *(f"/api/departments/{d}" for d in ("realestate", "youth", "community", "marketing", "energy", "digital", "admin"))]
    for role in ("executive", "analyst", "manager", "coordinator", "employee", "viewer", "admin"):
        for p in paths:
            r = clients(role).get(p)
            assert r.status_code == 200, (role, p, r.text[:300])


def test_seed_volumes_and_reproducibility(orgs):
    minimum = {"projects": 40, "tasks": 500, "milestones": 100, "expenses": 1500, "time_entries": 3000, "campaigns": 30, "marketing_posts": 250, "property_opportunities": 15, "research_opportunities": 5, "employees": 20, "departments": 7}
    with system_session() as db:
        for t, n in minimum.items():
            assert db.execute(text(f"SELECT count(*) FROM {t} WHERE org_id = :o"), {"o": orgs["synthetic"]}).scalar() >= n, t
        assert db.execute(text("SELECT count(*) FROM participants p JOIN programs g ON g.id = p.program_id WHERE g.cohort = 'Cohort 5'")).scalar() == 30
        from app.seed.generator import seed_demo
        query = text("SELECT md5(string_agg(reference || amount::text || expense_date::text, '|' ORDER BY reference)) FROM expenses WHERE org_id = :o AND reference LIKE 'EXP-%'")
        first = db.execute(query, {"o": orgs["synthetic"]}).scalar()
        db.execute(text("ALTER TABLE users DROP CONSTRAINT uq_users_email"))
        # A real task without an estimate must neither stop the demonstration from being rebuilt nor be touched by it.
        from app import models as m
        base = {"org_id": orgs["operational"], "data_origin": "operational"}
        dept = db.query(m.Department).filter_by(org_id=orgs["operational"], code="ADMIN").one()
        project = m.Project(code="REAL-1", name="Real project", department_id=dept.id, **base)
        db.add(project)
        db.flush()
        db.add(m.Task(project_id=project.id, title="No estimate", status="In Progress", start_date=AS_OF, **base))
        db.flush()
        again = seed_demo(db, AS_OF, "x" * 12)
        assert db.execute(query, {"o": again.id}).scalar() == first
        db.rollback()


def test_production_settings_are_safe():
    from pydantic import ValidationError

    from app.core.config import DEV_SECRET, Settings
    for bad in ({"jwt_secret": DEV_SECRET}, {"jwt_secret": "short"}, {"auth_provider": "supabase", "supabase_url": "", "supabase_anon_key": ""}):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, app_env="production", **bad)
    ok = Settings(_env_file=None, app_env="production", jwt_secret="x" * 40, database_url="postgres://u:p@host/db")
    assert ok.database_url == "postgresql+psycopg://u:p@host/db"


def test_retention_lists_first_and_deletes_only_expired_organization_records(orgs, database):
    from app import models as m
    from app.services import retention
    base = {"org_id": orgs["operational"], "data_origin": "operational"}
    with system_session() as db:
        kept = {}
        for name, days in (("Old", 2000), ("Recent", 100)):
            program = m.Program(name=name, cohort=name, start_date=AS_OF - timedelta(days=days + 40), end_date=AS_OF - timedelta(days=days), **base)
            db.add(program)
            db.flush()
            person = m.Participant(pseudonym=f"T-{name}", program_id=program.id, enrolled_on=program.start_date, status="Completed", **base)
            db.add(person)
            db.flush()
            db.add(m.Attendance(participant_id=person.id, week=1, session=1, attended=True, participated=True, **base))
            kept[name] = person.id
        db.commit()
        demo = db.query(m.Participant).filter_by(data_origin="synthetic").count()
        assert retention.apply(db, AS_OF)[0][1]["participants"] == 1
        assert db.get(m.Participant, kept["Old"]) is not None, "listing must not delete"
        retention.apply(db, AS_OF, delete=True)
        db.expire_all()
        assert [p.pseudonym for p in db.query(m.Participant).filter_by(data_origin="operational")] == ["T-Recent"]
        assert db.query(m.Attendance).filter_by(data_origin="operational").count() == 1
        assert db.query(m.Participant).filter_by(data_origin="synthetic").count() == demo
        db.query(m.Program).filter_by(data_origin="operational").delete()
        db.commit()


def test_participant_records_need_a_recorded_privacy_review(clients, orgs):
    org, admin = clients("executive", "org"), clients("admin", "org")
    program = org.post("/api/records/programs", json={"name": "P", "cohort": "C", "start_date": "2026-01-05", "end_date": "2026-02-13"}).json()["id"]
    person = {"pseudonym": "YP-1", "program_id": program, "enrolled_on": "2026-01-05"}
    refused = org.post("/api/records/participants", json=person)
    assert refused.status_code == 403 and "privacy and security review" in refused.json()["detail"]
    r = org.post("/api/imports/preview", data={"resource_key": "participants"}, files={"file": ("p.csv", b"pseudonym,program_id,enrolled_on\nYP-2,C,2026-01-05\n")})
    assert r.status_code == 403, "nothing from the file may be stored, not even as a preview"
    ctx = DbContext(orgs["operational"], "operational", 0, None, "all", True, "executive")
    with scoped_session(ctx) as db, pytest.raises(ProgrammingError, match="row-level security"):
        db.add(Participant(pseudonym="YP-3", program_id=program, enrolled_on=AS_OF))
        db.flush()

    review = {"reviewer": "A. Reviewer", "reviewed_on": "2026-01-02", "reference": "Checklist version 1, signed"}
    assert admin.put("/api/settings/privacy-review", json=review).status_code == 403
    assert clients("executive").put("/api/settings/privacy-review", json=review).status_code == 422
    assert org.put("/api/settings/privacy-review", json=review).status_code == 200
    created = org.post("/api/records/participants", json=person)
    assert created.status_code == 201
    assert org.delete("/api/settings/privacy-review").status_code == 204
    assert org.post("/api/records/participants", json=person | {"pseudonym": "YP-4"}).status_code == 403
    assert org.delete(f"/api/records/participants/{created.json()['id']}").status_code == 204, "deletion must stay possible"
    assert org.delete(f"/api/records/programs/{program}").status_code == 204


def test_marketing_uses_only_the_four_social_pages(executive):
    pages = {"LinkedIn", "YouTube", "Instagram", "TikTok"}
    assert {c["channel"] for c in executive.get("/api/departments/marketing").json()["special"]["channels"]} == pages
    for key in ("campaigns", "marketing_posts"):
        rows = executive.get(f"/api/records/{key}", params={"limit": 500}).json()["items"]
        assert {r["channel"] for r in rows} == pages
    post = {"title": "Test post", "content_type": "Image", "publish_date": str(AS_OF), "status": "Idea"}
    assert executive.post("/api/records/marketing_posts", json={**post, "channel": "Facebook"}).status_code == 422
    made = executive.post("/api/records/marketing_posts", json={**post, "channel": "TikTok"})
    assert made.status_code == 201
    executive.delete(f"/api/records/marketing_posts/{made.json()['id']}")


def test_focused_demonstration_holds_only_marketing_and_youth(database):
    """The default demonstration. Built in a separate session and rolled back."""
    from sqlalchemy import select

    from app import models as m
    from app.seed.configuration import FOCUS
    from app.seed.generator import seed_demo
    with system_session() as db:
        db.execute(text("ALTER TABLE users DROP CONSTRAINT uq_users_email"))
        org = seed_demo(db, AS_OF, "x" * 12, FOCUS)
        rows = lambda model: list(db.scalars(select(model).where(model.org_id == org.id)))  # noqa: E731
        departments = {d.id: d.code for d in rows(m.Department)}
        assert set(departments.values()) == set(FOCUS)
        for model in (m.Project, m.Employee, m.Kpi, m.Partner):
            assert {departments[x.department_id] for x in rows(model)} <= set(FOCUS)
        assert any(p.name.startswith("MOREtv") for p in rows(m.Project))
        team = {e.name for e in rows(m.Employee)}
        assert len(team) == 4 and {u.name for u in rows(m.User)} == team
        assert {e.evaluator for e in rows(m.ProjectEvaluation)} | {d.added_by for d in rows(m.Document)} | {a.user_name for a in rows(m.AuditLog)} <= team
        assert {p for n in rows(m.MeetingNote) for p in n.attendees.split(", ")} <= team
        for model in (m.PropertyOpportunity, m.ResearchOpportunity, m.CommunityEvent, m.WebPage, m.ContentRequest, m.AdminItem):
            assert rows(model) == []
        words = " ".join(str(getattr(x, k)) for model in (m.Project, m.Campaign, m.MarketingPost, m.FundingSource, m.StrategicObjective, m.Decision, m.Skill, m.MeetingNote) for x in rows(model) for k in ("name", "title", "description", "notes", "context") if hasattr(x, k)).lower()
        assert not [w for w in ("energy", "property", "solar", "renovation", "garden", "website relaunch") if w in words]
        db.rollback()


def test_a_department_report_lists_only_its_own_decisions(executive):
    projects = {p["name"]: p["department_id"] for p in executive.get("/api/projects").json()}
    waiting = {d["title"]: projects.get(d["project"]) for d in executive.get("/api/overview").json()["decisions"]}

    def listed(params):
        report = executive.get("/api/reports/leadership_agenda", params=params).json()
        found = next(s for s in report["sections"] if s["title"] == "Decisions needed")["table"]
        return {r[0] for r in found["rows"]} if found else set()

    assert listed({}) >= set(waiting)
    for department in set(projects.values()):
        assert listed({"department_id": department}) == {t for t, d in waiting.items() if d == department}
        issues = next(x for x in executive.get("/api/reports/leadership_agenda", params={"department_id": department}).json()["sections"] if x["title"] == "Issues to discuss")["table"]
        others = [n for n, d in projects.items() if d != department]
        assert not [r for r in (issues["rows"] if issues else []) if any(n in f"{r[1]} {r[2]}" for n in others)]
