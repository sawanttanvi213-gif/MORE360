from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics.portfolio import DEFAULT_SETTINGS
from ..core.config import get_settings
from ..core.permissions import ROLES
from ..core.security import CurrentUser, current_user, get_db, hash_password, require
from ..core.util import clean
from ..services import records as rec
from ..services.audit import audit
from ..services.automation import run_workspace
from ..services.portfolio_loader import load_settings

router = APIRouter(tags=["settings"])
LIMITS = {"inactive_days": (1, 180), "budget_warning_percent": (1, 100), "overrun_tolerance_percent": (0, 50), "overallocation_percent": (50, 200), "underutilization_percent": (0, 100), "milestone_window_days": (1, 120), "schedule_slip_points": (1, 100), "horizon_weeks": (4, 26),
          "forward_budget": (0, 1e10), "planning_percent": (10, 100), "threshold_prioritize": (0, 100), "threshold_proceed": (0, 100), "threshold_reassess": (0, 100), "retention_audit_days": (365, 36500), "retention_participant_days": (30, 3650)}


@router.get("/settings")
def read(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    s, env = load_settings(db), get_settings()
    if user.finance_scope != "all":
        s.pop("forward_budget")
    return {"analysis": s, "limits": LIMITS, "can_edit": user.can("settings.write"), "privacy_review": rec.privacy_review(db), "can_review": user.data_origin == "operational" and user.can("decisions.approve"), "integrations": {"language_model": bool(env.ai_provider == "openai" and env.openai_api_key and env.openai_model), "webhook": bool(env.webhook_url and env.webhook_secret), "scheduler": env.scheduler_enabled, "sign_in": env.auth_provider}}


@router.put("/settings")
def write(values: dict, db: Session = Depends(get_db), user: CurrentUser = Depends(require("settings.write"))):
    current = load_settings(db)
    changes = {}
    for k, v in values.items():
        if k not in DEFAULT_SETTINGS:
            raise HTTPException(422, f"Unknown setting: {k}")
        if k == "forward_budget":
            if user.finance_scope != "all":
                raise HTTPException(403, "The available budget is restricted for your role.")
            if v is None:
                changes[k] = v
                continue
        lo, hi = LIMITS[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise HTTPException(422, f"{k.replace('_', ' ').capitalize()}: enter a number between {lo:g} and {hi:g}.")
        if current[k] != v:
            changes[k] = v
    new = current | changes
    if not new["threshold_prioritize"] > new["threshold_proceed"] > new["threshold_reassess"]:
        raise HTTPException(422, "Thresholds must go down in order: Prioritize, Proceed with Conditions, Reassess.")
    row = db.scalar(select(m.OrgSetting).where(m.OrgSetting.key == "analysis"))
    if row is None:
        db.add(m.OrgSetting(key="analysis", value=new))
    else:
        row.value = new
    audit(db, user, "updated", "settings", None, "Changed settings: " + ", ".join(k.replace("_", " ") for k in changes), changes={k: [None if k == "forward_budget" else current[k], "changed (restricted)" if k == "forward_budget" else v] for k, v in changes.items()})
    rec.commit(db)
    return {"ok": True}


class ReviewIn(BaseModel):
    reviewer: str = Field(min_length=2, max_length=200)
    reviewed_on: date
    reference: str = Field(min_length=10, max_length=1000)


@router.put("/settings/privacy-review")
def record_review(body: ReviewIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("decisions.approve"))):
    """Until this exists, neither the API nor the database accepts participant records in the organization workspace."""
    if user.data_origin != "operational":
        raise HTTPException(422, "The demonstration workspace holds synthetic participants only, so it needs no review.")
    if body.reviewed_on > user.today:
        raise HTTPException(422, "Reviewed on: enter a date that is not in the future.")
    value = body.model_dump(mode="json") | {"recorded_by": user.name}
    row = db.scalar(select(m.OrgSetting).where(m.OrgSetting.key == "privacy_review"))
    if row is None:
        db.add(m.OrgSetting(key="privacy_review", value=value))
    else:
        row.value = value
    audit(db, user, "approved", "settings", None, f"Recorded the privacy and security review by {body.reviewer}")
    rec.commit(db)
    return {"ok": True}


@router.delete("/settings/privacy-review", status_code=204)
def withdraw_review(db: Session = Depends(get_db), user: CurrentUser = Depends(require("decisions.approve"))):
    row = db.scalar(select(m.OrgSetting).where(m.OrgSetting.key == "privacy_review"))
    if row:
        db.delete(row)
        audit(db, user, "updated", "settings", None, "Withdrew the privacy and security review. New participant records are refused")
        rec.commit(db)


# ---------------------------------------------------------------- users
@router.get("/users")
def users(db: Session = Depends(get_db), _u: CurrentUser = Depends(require("users.write"))):
    departments = dict(db.execute(select(m.Department.id, m.Department.name)).all())
    return {"users": [{"id": u.id, "name": u.name, "email": u.email, "role": u.role, "role_name": ROLES[u.role]["name"], "department_id": u.department_id, "department": departments.get(u.department_id), "employee_id": u.employee_id, "is_active": u.is_active} for u in db.scalars(select(m.User).order_by(m.User.name))],
            "roles": [{"key": k, "name": r["name"], "scope": r["scope"], "finance": r["finance"], "participants": r["participants"], "permissions": sorted(r["permissions"])} for k, r in ROLES.items()]}


class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    role: str
    department_id: int | None = None
    employee_id: int | None = None
    password: str | None = Field(None, min_length=12, max_length=200)
    is_active: bool = True


def check_user(body: UserIn) -> None:
    if body.role not in ROLES:
        raise HTTPException(422, "Choose a valid role.")
    if ROLES[body.role]["scope"] == "department" and body.department_id is None:
        raise HTTPException(422, f"{ROLES[body.role]['name']} needs a department.")


@router.post("/users", status_code=201)
def add_user(body: UserIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("users.write"))):
    check_user(body)
    if get_settings().auth_provider == "local" and not body.password:
        raise HTTPException(422, "Password: at least 12 characters.")
    u = m.User(name=body.name, email=body.email.lower(), role=body.role, department_id=body.department_id, employee_id=body.employee_id, is_active=body.is_active, password_hash=hash_password(body.password) if body.password else "")
    db.add(u)
    rec.flush(db)
    audit(db, user, "created", "users", u.id, f"Added user {u.name} as {ROLES[u.role]['name']}")
    rec.commit(db)
    return {"id": u.id}


@router.put("/users/{user_id}")
def edit_user(user_id: int, body: UserIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("users.write"))):
    check_user(body)
    u = db.get(m.User, user_id)
    if u is None:
        raise HTTPException(404, "User not found.")
    if u.id == user.id and (not body.is_active or body.role != u.role):
        raise HTTPException(422, "You cannot remove your own access.")
    if u.role != body.role or u.is_active != body.is_active or body.password:
        u.token_version += 1  # signs the person out everywhere
    old = {"role": u.role, "is_active": u.is_active, "department_id": u.department_id}
    u.name, u.email, u.role, u.department_id, u.employee_id, u.is_active = body.name, body.email.lower(), body.role, body.department_id, body.employee_id, body.is_active
    if body.password:
        u.password_hash = hash_password(body.password)
    audit(db, user, "updated", "users", u.id, f"Changed user {u.name}", changes={k: [v, getattr(u, k)] for k, v in old.items() if getattr(u, k) != v})
    rec.commit(db)
    return {"ok": True}


# ---------------------------------------------------------------- automation and notifications
@router.get("/automation")
def rules(db: Session = Depends(get_db)):
    return clean([{"id": r.id, "key": r.key, "name": r.name, "description": r.description, "is_enabled": r.is_enabled, "threshold": r.threshold, "threshold_label": r.threshold_label, "last_run_at": r.last_run_at} for r in db.scalars(select(m.AutomationRule).order_by(m.AutomationRule.id))])


class RuleIn(BaseModel):
    is_enabled: bool
    threshold: float | None = Field(None, ge=0, le=1000)


@router.put("/automation/{rule_id}")
def edit_rule(rule_id: int, body: RuleIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("settings.write"))):
    r = db.get(m.AutomationRule, rule_id)
    if r is None:
        raise HTTPException(404, "Rule not found.")
    if r.threshold_label and body.threshold is None:
        raise HTTPException(422, "Enter a threshold.")
    r.is_enabled, r.threshold = body.is_enabled, body.threshold if r.threshold_label else None
    audit(db, user, "updated", "automation_rules", r.id, f"Changed rule: {r.name}")
    rec.commit(db)
    return {"ok": True}


@router.post("/automation/run")
def run_now(user: CurrentUser = Depends(require("settings.write"))):
    return run_workspace(user.org_id, user.data_origin, user.today)


@router.get("/notifications")
def notifications(db: Session = Depends(get_db)):
    rows = list(db.scalars(select(m.Notification).order_by(m.Notification.read_at.is_not(None), m.Notification.id.desc()).limit(60)))
    unread = db.scalar(select(func.count(m.Notification.id)).where(m.Notification.read_at.is_(None)))
    return clean({"unread": unread, "items": [{"id": n.id, "severity": n.severity, "title": n.title, "body": n.body, "link": n.link, "date": n.notified_on, "read": n.read_at is not None} for n in rows]})


@router.post("/notifications/read")
def mark_read(ids: list[int] | None = None, db: Session = Depends(get_db)):
    q = update(m.Notification).where(m.Notification.read_at.is_(None))
    if ids:
        q = q.where(m.Notification.id.in_(ids))
    db.execute(q.values(read_at=datetime.now(UTC)))
    rec.commit(db)
    return {"ok": True}


# ---------------------------------------------------------------- audit trail and saved views
@router.get("/audit")
def audit_log(search: str = "", entity: str = "", limit: int = 100, offset: int = 0, db: Session = Depends(get_db), _u: CurrentUser = Depends(require("audit.read"))):
    where = []
    if search:
        where.append(or_(m.AuditLog.summary.ilike(f"%{search}%"), m.AuditLog.user_name.ilike(f"%{search}%")))
    if entity:
        where.append(m.AuditLog.entity == entity)
    rows = db.scalars(select(m.AuditLog).where(*where).order_by(m.AuditLog.occurred_on.desc(), m.AuditLog.id.desc()).limit(max(1, min(limit, 500))).offset(max(offset, 0)))
    return clean({"total": db.scalar(select(func.count(m.AuditLog.id)).where(*where)), "items": [{"id": a.id, "user": a.user_name, "action": a.action, "entity": a.entity, "summary": a.summary, "changes": a.changes, "date": a.occurred_on, "at": a.created_at} for a in rows]})


class ViewIn(BaseModel):
    page: str = Field(max_length=40)
    name: str = Field(min_length=1, max_length=80)
    filters: dict


@router.get("/views/{page}")
def saved_views(page: str, db: Session = Depends(get_db)):
    return [{"id": v.id, "name": v.name, "filters": v.filters} for v in db.scalars(select(m.SavedView).where(m.SavedView.page == page).order_by(m.SavedView.name))]


@router.post("/views", status_code=201)
def save_view(body: ViewIn, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    v = m.SavedView(user_id=user.id, **body.model_dump())
    db.add(v)
    rec.commit(db)
    return {"id": v.id}


@router.delete("/views/{view_id}", status_code=204)
def delete_view(view_id: int, db: Session = Depends(get_db)):
    v = db.get(m.SavedView, view_id)
    if v:
        db.delete(v)
        rec.commit(db)
