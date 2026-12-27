"""Passwords, tokens and the signed-in user."""
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from ..models import Department, Organization, User
from .config import get_settings
from .db import DbContext, scoped_session, system_session
from .permissions import ALL_DEPARTMENTS, OWN_DEPARTMENT, ROLES

COOKIE = "more360_session"
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except Argon2Error:
        return False


def create_token(user: User) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    claims = {"sub": str(user.id), "ver": user.token_version, "iat": now, "exp": now + timedelta(minutes=s.session_minutes)}
    return jwt.encode(claims, s.jwt_secret, algorithm="HS256")


@lru_cache
def supabase_keys(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{url.rstrip('/')}/auth/v1/.well-known/jwks.json", cache_keys=True, timeout=10)


def decode_supabase(token: str) -> dict:
    """Projects on the older shared secret set SUPABASE_JWT_SECRET. Newer projects publish their public signing keys."""
    s = get_settings()
    if s.supabase_jwt_secret:
        return jwt.decode(token, s.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
    key = supabase_keys(s.supabase_url).get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["ES256", "RS256"], audience="authenticated")


@dataclass(frozen=True)
class CurrentUser:
    id: int
    name: str
    email: str
    role: str
    org_id: int
    org_name: str
    data_origin: str
    department_id: int | None
    department_code: str | None
    employee_id: int | None
    today: date

    @property
    def definition(self) -> dict:
        return ROLES[self.role]

    @property
    def finance_scope(self) -> str:
        return self.definition["finance"]

    @property
    def sees_participants(self) -> bool:
        if not self.definition["participants"]:
            return False
        return self.definition["scope"] == ALL_DEPARTMENTS or self.department_code == "YOUTH"

    def can(self, permission: str) -> bool:
        return permission in self.definition["permissions"]

    def can_edit_department(self, department_id: int | None) -> bool:
        scope = self.definition["scope"]
        if scope == ALL_DEPARTMENTS:
            return True
        return scope == OWN_DEPARTMENT and department_id is not None and department_id == self.department_id

    def sees_finance(self, department_id: int | None = None) -> bool:
        if self.finance_scope == ALL_DEPARTMENTS:
            return True
        return self.finance_scope == OWN_DEPARTMENT and department_id is not None and department_id == self.department_id

    @property
    def db_context(self) -> DbContext:
        return DbContext(
            org_id=self.org_id,
            data_origin=self.data_origin,
            user_id=self.id,
            department_id=self.department_id,
            finance_scope=self.finance_scope,
            participant_access=self.sees_participants,
            role=self.role,
        )


def build_current_user(session, user: User) -> CurrentUser:
    org = session.get(Organization, user.org_id)
    dept = session.get(Department, user.department_id) if user.department_id else None
    return CurrentUser(
        id=user.id, name=user.name, email=user.email, role=user.role, org_id=org.id, org_name=org.name,
        data_origin=org.data_origin, department_id=user.department_id, department_code=dept.code if dept else None,
        employee_id=user.employee_id, today=org.as_of_date or date.today(),
    )


def _user_from_token(token: str) -> CurrentUser:
    s = get_settings()
    try:
        if s.auth_provider == "supabase":
            claims = decode_supabase(token)
            condition = User.auth_subject == claims["sub"]
        else:
            claims = jwt.decode(token, s.jwt_secret, algorithms=["HS256"])
            condition = User.id == int(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(401, "Your session has expired. Sign in again.") from exc
    with system_session() as session:
        user = session.scalar(select(User).where(condition, User.is_active))
        if user is None or (s.auth_provider == "local" and claims.get("ver") != user.token_version):
            raise HTTPException(401, "Your session has expired. Sign in again.")
        return build_current_user(session, user)


def current_user(request: Request) -> CurrentUser:
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else None
    if token is None:
        token = request.cookies.get(COOKIE)
        # Cookies are sent automatically, so changes also need a header a foreign site cannot set.
        if token and request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-more360") != "1":
            raise HTTPException(403, "Request blocked: missing application header.")
    if not token:
        raise HTTPException(401, "Sign in to continue.")
    return _user_from_token(token)


def get_db(user: CurrentUser = Depends(current_user)):
    with scoped_session(user.db_context) as session:
        yield session


def require(*permissions: str):
    """Dependency: the user must hold at least one of the permissions."""

    def check(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if not any(user.can(p) for p in permissions):
            raise HTTPException(403, f"Your role ({user.definition['name']}) does not allow this action.")
        return user

    return check


def require_finance(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if user.finance_scope == "none":
        raise HTTPException(403, "Financial information is restricted for your role.")
    return user


def require_all_finance(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if user.finance_scope != "all":
        raise HTTPException(403, "This analysis needs organization-wide financial access.")
    return user
