"""Roles and what each may do. Row-level security repeats the finance and participant limits."""

ALL_DEPARTMENTS = "all"
OWN_DEPARTMENT = "department"
NONE = "none"

ROLES: dict[str, dict] = {
    "executive": {
        "name": "Executive Director",
        "scope": ALL_DEPARTMENTS,
        "finance": ALL_DEPARTMENTS,
        "participants": True,
        "permissions": {
            "projects.write", "tasks.write", "records.write", "finance.write", "evaluation.write", "weights.write",
            "override.write", "optimizer.run", "scenarios.write", "scenarios.approve", "decisions.approve",
            "reports.read", "audit.read", "settings.write", "data.import",
        },
    },
    "analyst": {
        "name": "Business Analyst",
        "scope": ALL_DEPARTMENTS,
        "finance": ALL_DEPARTMENTS,
        "participants": False,
        "permissions": {
            "projects.write", "tasks.write", "records.write", "finance.write", "evaluation.write", "weights.write",
            "optimizer.run", "scenarios.write", "reports.read", "audit.read", "data.import",
        },
    },
    "manager": {
        "name": "Department Manager",
        "scope": OWN_DEPARTMENT,
        "finance": OWN_DEPARTMENT,
        "participants": True,  # only effective inside the department that runs the program
        "permissions": {"projects.write", "tasks.write", "records.write", "finance.write", "evaluation.write", "reports.read"},
    },
    "coordinator": {
        "name": "Program Coordinator",
        "scope": OWN_DEPARTMENT,
        "finance": NONE,
        "participants": True,
        "permissions": {"tasks.write", "records.write", "reports.read"},
    },
    "employee": {
        "name": "Employee or Intern",
        "scope": OWN_DEPARTMENT,
        "finance": NONE,
        "participants": False,
        "permissions": {"tasks.own"},
    },
    "viewer": {
        "name": "Read-Only Viewer",
        "scope": NONE,
        "finance": NONE,
        "participants": False,
        "permissions": {"reports.read"},
    },
    "admin": {
        "name": "System Administrator",
        "scope": ALL_DEPARTMENTS,
        "finance": NONE,
        "participants": False,
        "permissions": {"projects.write", "tasks.write", "records.write", "settings.write", "users.write", "audit.read", "data.import"},
    },
}
