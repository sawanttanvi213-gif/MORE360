"""Removes participant records and audit entries that are past the retention period set in Settings.

It never runs on its own. An administrator starts it from the command line, sees the counts, then confirms.
"""
from datetime import date, timedelta

from sqlalchemy import delete as remove
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics.portfolio import DEFAULT_SETTINGS


def apply(db: Session, today: date, delete: bool = False) -> list[tuple[str, dict]]:
    """Organization workspaces only. The demonstration workspace holds no real records."""
    out = []
    for org in db.scalars(select(m.Organization).where(m.Organization.data_origin == "operational").order_by(m.Organization.id)).all():
        saved = db.scalar(select(m.OrgSetting.value).where(m.OrgSetting.org_id == org.id, m.OrgSetting.key == "analysis")) or {}
        days = DEFAULT_SETTINGS | saved
        ended = select(m.Program.id).where(m.Program.org_id == org.id, m.Program.end_date < today - timedelta(days=int(days["retention_participant_days"])))
        rules = {
            "participants": (m.Participant, [m.Participant.org_id == org.id, m.Participant.program_id.in_(ended)]),
            "audit_logs": (m.AuditLog, [m.AuditLog.org_id == org.id, m.AuditLog.occurred_on < today - timedelta(days=int(days["retention_audit_days"]))]),
        }
        out.append((org.name, {k: db.scalar(select(func.count()).select_from(t).where(*where)) for k, (t, where) in rules.items()}))
        if delete:
            for table, where in rules.values():
                db.execute(remove(table).where(*where))
    if delete:
        db.commit()
    return out
