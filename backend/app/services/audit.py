from sqlalchemy.orm import Session

from ..core.security import CurrentUser
from ..core.util import clean
from ..models import AuditLog

# The audit trail is readable by administrators, who may not see money. Record that a value changed, not the value.
SENSITIVE = {"budgets", "expenses", "revenues", "project_financials", "employee_rates", "funding_sources", "participants", "surveys", "attendance"}


def audit(db: Session, user: CurrentUser, action: str, entity: str, entity_id: int | None, summary: str, *, project_id: int | None = None, changes: dict | None = None) -> None:
    changes = clean(changes or {})
    if entity in SENSITIVE:
        changes = {k: "changed (restricted)" for k in changes}
    db.add(AuditLog(user_id=user.id, user_name=user.name, action=action, entity=entity, entity_id=entity_id, project_id=project_id, summary=summary, changes=changes, occurred_on=user.today))
