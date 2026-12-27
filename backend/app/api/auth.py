from datetime import UTC, datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.db import system_session
from ..core.security import COOKIE, CurrentUser, build_current_user, create_token, current_user, get_db, hash_password, verify_password
from ..models import Department, Employee, Organization, User
from ..seed.configuration import FOCUS

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_FAILURES, LOCK_MINUTES = 5, 15
_DUMMY_HASH = hash_password("timing-equalizer")


class Login(BaseModel):
    email: str
    password: str


def describe(user: CurrentUser) -> dict:
    return {
        "id": user.id, "name": user.name, "email": user.email, "role": user.role, "role_name": user.definition["name"], "department_id": user.department_id,
        "department_code": user.department_code, "employee_id": user.employee_id, "today": user.today, "workspace": {"name": user.org_name, "is_demo": user.data_origin == "synthetic"},
        "permissions": sorted(user.definition["permissions"]), "scope": user.definition["scope"], "finance_scope": user.finance_scope, "sees_participants": user.sees_participants,
    }


@router.get("/options")
def options():
    """What the sign-in page may show. Demo accounts are listed only when demo sign-in is enabled."""
    s = get_settings()
    accounts = []
    if s.demo_login_enabled and s.auth_provider == "local":
        with system_session() as db:
            rows = db.execute(select(User.email, User.name, User.role, Employee.title).join(Organization, Organization.id == User.org_id).outerjoin(Employee, Employee.id == User.employee_id).where(Organization.data_origin == "synthetic", User.is_active).order_by(User.id))
            from ..core.permissions import ROLES
            accounts = [{"email": e, "name": n, "role": title or ROLES[r]["name"]} for e, n, r, title in rows]
    return {"provider": s.auth_provider, "demo_accounts": accounts}


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    s = get_settings()
    if s.auth_provider == "supabase":
        return supabase_login(body, response)
    now = datetime.now(UTC)
    with system_session() as db:
        user = db.scalar(select(User).where(User.email == body.email.strip().lower(), User.is_active))
        if user and user.locked_until and user.locked_until > now:
            raise HTTPException(429, f"Too many attempts. Try again in {LOCK_MINUTES} minutes.")
        ok = verify_password(body.password, user.password_hash if user and user.password_hash else _DUMMY_HASH)
        if user is None or not ok:
            if user:
                user.failed_logins += 1
                if user.failed_logins >= MAX_FAILURES:
                    user.failed_logins, user.locked_until = 0, now + timedelta(minutes=LOCK_MINUTES)
                db.commit()
            raise HTTPException(401, "Email or password is incorrect.")
        user.failed_logins, user.locked_until = 0, None
        db.commit()
        described = describe(build_current_user(db, user))
        response.set_cookie(COOKIE, create_token(user), max_age=s.session_minutes * 60, httponly=True, samesite="lax", secure=s.app_env == "production", path="/")
        return described


def supabase_client() -> httpx.Client:
    return httpx.Client(timeout=10)


def supabase_login(body: Login, response: Response) -> dict:
    """Supabase checks the password. Access still needs a MORE360 user, linked by confirmed email the first time."""
    s = get_settings()
    try:
        with supabase_client() as client:
            r = client.post(f"{s.supabase_url.rstrip('/')}/auth/v1/token", params={"grant_type": "password"}, headers={"apikey": s.supabase_anon_key}, json={"email": body.email.strip().lower(), "password": body.password})
    except httpx.HTTPError as exc:
        raise HTTPException(503, "The sign-in service could not be reached. Try again in a moment.") from exc
    if r.status_code == 429:
        raise HTTPException(429, "Too many attempts. Try again later.")
    if r.status_code != 200:
        raise HTTPException(401, "Email or password is incorrect.")
    data = r.json()
    account = data["user"]
    with system_session() as db:
        user = db.scalar(select(User).where(User.auth_subject == account["id"], User.is_active))
        if user is None and account.get("email_confirmed_at"):
            user = db.scalar(select(User).where(User.email == account["email"].lower(), User.auth_subject.is_(None), User.is_active))
            if user:
                user.auth_subject = account["id"]
                db.commit()
        if user is None:
            raise HTTPException(403, "Your account has no access to MORE360 yet. Ask an administrator to add you.")
        described = describe(build_current_user(db, user))
    response.set_cookie(COOKIE, data["access_token"], max_age=int(data.get("expires_in", 3600)), httponly=True, samesite="lax", secure=s.app_env == "production", path="/")
    return described


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)):
    out = describe(user)
    # A workspace with only the focus departments has nothing more to switch to, so the app keeps to the simple view.
    out["workspace"]["more_departments"] = bool(db.scalar(select(func.count()).select_from(Department).where(Department.code.not_in(FOCUS))))
    out["title"] = db.scalar(select(Employee.title).where(Employee.id == user.employee_id)) if user.employee_id else None
    return out
