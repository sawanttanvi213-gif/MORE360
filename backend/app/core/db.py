"""Database sessions.

Two kinds of session exist:

* `system_session` runs as the database owner. Only sign-in, migrations, seeding and the
  scheduler use it.
* `scoped_session` runs every transaction as the restricted `more360_app` role with the
  signed-in user's context, so row-level security policies apply.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10, max_overflow=10)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@dataclass(frozen=True)
class DbContext:
    org_id: int
    data_origin: str
    user_id: int
    department_id: int | None
    finance_scope: str  # all | department | none
    participant_access: bool
    role: str


@event.listens_for(Session, "after_begin")
def _apply_context(session, _transaction, connection):
    ctx: DbContext | None = session.info.get("ctx")
    if ctx is None:
        return
    connection.exec_driver_sql(f'SET LOCAL ROLE "{get_settings().db_app_role}"')
    connection.execute(
        text(
            "SELECT set_config('app.org_id', :org, true), set_config('app.data_origin', :origin, true),"
            " set_config('app.user_id', :usr, true), set_config('app.department_id', :dept, true),"
            " set_config('app.finance_scope', :fin, true), set_config('app.participants', :part, true), set_config('app.role', :role, true)"
        ),
        {
            "org": str(ctx.org_id),
            "origin": ctx.data_origin,
            "usr": str(ctx.user_id),
            "dept": str(ctx.department_id or 0),
            "fin": ctx.finance_scope,
            "part": "yes" if ctx.participant_access else "no",
            "role": ctx.role,
        },
    )


@event.listens_for(Session, "before_flush")
def _guard_tenant(session, _flush_context, _instances):
    """New rows inherit the session's workspace, and references must point inside it."""
    ctx: DbContext | None = session.info.get("ctx")
    if ctx is None:
        return
    for obj in session.new:
        if hasattr(obj, "data_origin") and hasattr(obj, "org_id"):
            obj.org_id = ctx.org_id
            obj.data_origin = ctx.data_origin
    with session.no_autoflush:
        for obj in [*session.new, *session.dirty]:
            _check_references(session, obj)


def _check_references(session, obj) -> None:
    """Foreign keys ignore row-level security, so confirm that this user can see each target."""
    state = inspect(obj)
    for column in state.mapper.local_table.columns:
        for fk in column.foreign_keys:
            target = fk.column.table
            if "org_id" not in target.columns or column.name in ("org_id", "data_origin"):
                continue
            attr = state.mapper.get_property_by_column(column).key
            history = state.attrs[attr].history
            value = getattr(obj, attr)
            if value is None or not history.has_changes():
                continue
            if session.execute(select(target.c.id).where(target.c.id == value)).first() is None:
                raise InvalidReference(column.name)


class InvalidReference(ValueError):
    def __init__(self, column: str):
        super().__init__(f"The selected {column.removesuffix('_id').replace('_', ' ')} does not exist in this workspace.")


@contextmanager
def system_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@contextmanager
def scoped_session(ctx: DbContext) -> Iterator[Session]:
    with SessionLocal(info={"ctx": ctx}) as session:
        yield session
