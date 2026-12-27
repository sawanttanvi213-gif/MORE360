"""Automation rules. Each run is idempotent: a dedupe key stops the same notice being sent twice.

Findings are calculated in a workspace-scoped session. Notifications are then written with the owner session
because they belong to other users. Outgoing webhooks stay off until WEBHOOK_URL and WEBHOOK_SECRET are set.
"""
import hashlib
import hmac
import json
import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select, text

from .. import models as m
from ..analytics import capacity
from ..core.config import get_settings
from ..core.db import DbContext, scoped_session, system_session
from ..core.permissions import ROLES
from .portfolio_loader import load_portfolio

log = logging.getLogger("more360.automation")


@dataclass
class Notice:
    rule: str
    key: str
    severity: str
    title: str
    body: str
    link: str
    employees: tuple = ()
    roles: tuple = ()
    department_id: int | None = None  # managers of this department are included
    finance: bool = False


def run_workspace(org_id: int, origin: str, today: date) -> dict:
    ctx = DbContext(org_id, origin, 0, None, "all", False, "analyst")
    with scoped_session(ctx) as db:
        rules = {r.key: r for r in db.scalars(select(m.AutomationRule).where(m.AutomationRule.is_enabled))}
        pf = load_portfolio(db, today)
        notices: list[Notice] = []
        by_id = {p.id: p for p in pf.projects}
        live = {p.id for p in pf.projects if p.status in ("Active", "Approved")}
        week = f"{today.isocalendar().year}-W{today.isocalendar().week:02d}"
        tasks = list(db.scalars(select(m.Task).where(m.Task.status != "Done", m.Task.project_id.in_(live or {0}), m.Task.due_date.is_not(None))))
        if r := rules.get("upcoming_deadlines"):
            for t in tasks:
                if t.assignee_id and today <= t.due_date <= today + timedelta(days=int(r.threshold or 3)):
                    notices.append(Notice(r.key, f"due-{t.id}-{t.due_date}", "info", f"Due {t.due_date:%d %b}: {t.title}", by_id[t.project_id].name, f"/tasks?open={t.id}", (t.assignee_id,)))
        if r := rules.get("overdue_tasks"):
            for t in tasks:
                if t.due_date <= today - timedelta(days=int(r.threshold or 1)):
                    who = tuple(x for x in (t.assignee_id, by_id[t.project_id].owner_id) if x)
                    notices.append(Notice(r.key, f"overdue-{t.id}-{t.due_date}", "warning", f"Overdue: {t.title}", f"{by_id[t.project_id].name}, due {t.due_date:%d %b}", f"/tasks?open={t.id}", who))
        if r := rules.get("inactive_projects"):
            for p in pf.projects:
                idle = p.days_since_update(today)
                if p.status == "Active" and idle is not None and idle >= (r.threshold or 14):
                    notices.append(Notice(r.key, f"inactive-{p.id}-{p.last_update}", "warning", f"No update for {idle} days: {p.name}", "Post an update or place the project on hold.", f"/projects/{p.id}", (p.owner_id,) if p.owner_id else (), ("executive",)))
        if r := rules.get("budget_threshold"):
            for p in pf.projects:
                if p.status in ("Active", "On Hold") and p.approved_budget:
                    used = p.actual_cost / p.approved_budget * 100
                    if used >= (r.threshold or 85):
                        level = "over" if used > 100 else "near"
                        notices.append(Notice(r.key, f"budget-{p.id}-{level}", "critical" if used > 100 else "warning", f"{used:.0f}% of budget used: {p.name}", "Review remaining cost before approving new spending.", f"/projects/{p.id}?tab=budget", roles=("executive", "analyst"), department_id=p.department_id, finance=True))
        if r := rules.get("overallocation"):
            for x in capacity.capacity_table(pf, pf.weeks(4)):
                if (x["utilization"] or 0) > (r.threshold or 100):
                    notices.append(Notice(r.key, f"over-{x['employee_id']}-{week}", "warning", f"{x['name']} is planned at {x['utilization']:.0f}% for the next 4 weeks", "Reassign or postpone part of this work.", f"/resources?employee={x['employee_id']}", roles=("analyst",), department_id=x["department_id"]))
        if r := rules.get("missing_reports"):
            last = db.scalar(select(m.GeneratedReport.generated_on).where(m.GeneratedReport.report_key == "weekly_briefing").order_by(m.GeneratedReport.generated_on.desc()).limit(1))
            if pf.projects and (last is None or (today - last).days >= (r.threshold or 7)):
                notices.append(Notice(r.key, f"report-{week}", "info", "This week's executive briefing has not been generated", "Open Reports to create it.", "/reports", roles=("executive", "analyst")))
        if r := rules.get("recurring_items"):
            for a in db.scalars(select(m.AdminItem).where(m.AdminItem.status != "Done", m.AdminItem.due_date.is_not(None), m.AdminItem.due_date <= today + timedelta(days=int(r.threshold or 5)))):
                notices.append(Notice(r.key, f"admin-{a.id}-{a.due_date}", "warning" if a.due_date < today else "info", f"{'Overdue' if a.due_date < today else 'Due ' + format(a.due_date, '%d %b')}: {a.title}", a.item_type, "/departments/admin", (a.owner_id,) if a.owner_id else ()))
        if (r := rules.get("weekly_summary")) and pf.projects:
            active = [p for p in pf.projects if p.status == "Active"]
            late = [p for p in active if p.is_overdue(today)]
            notices.append(Notice(r.key, f"summary-{week}", "info", f"Weekly summary: {len(active)} active projects, {len(late)} overdue", "Open the overview for decisions that need attention.", "/", roles=("executive",)))
        keys = list(rules)
    sent = deliver(org_id, origin, today, notices)
    with system_session() as db:
        db.execute(m.AutomationRule.__table__.update().where(m.AutomationRule.org_id == org_id, m.AutomationRule.key.in_(keys)).values(last_run_at=datetime.now(UTC)))
        db.commit()
    return {"checked": len(keys), "found": len(notices), "sent": sent}


def deliver(org_id: int, origin: str, today: date, notices: list[Notice]) -> int:
    from sqlalchemy.dialects.postgresql import insert

    sent, fresh = 0, []
    with system_session() as db:
        users = list(db.scalars(select(m.User).where(m.User.org_id == org_id, m.User.is_active)))
        for n in notices:
            for u in users:
                manager = u.role == "manager" and n.department_id is not None and u.department_id == n.department_id
                if not (u.role in n.roles or manager or (u.employee_id and u.employee_id in n.employees)):
                    continue
                if n.finance and ROLES[u.role]["finance"] == "none":
                    continue
                done = db.execute(insert(m.Notification).values(org_id=org_id, data_origin=origin, user_id=u.id, rule_key=n.rule, dedupe_key=n.key, severity=n.severity, title=n.title[:200], body=n.body, link=n.link, notified_on=today)
                                  .on_conflict_do_nothing(constraint="uq_notifications_dedupe").returning(m.Notification.id)).scalar()
                if done:
                    sent += 1
                    if n not in fresh:
                        fresh.append(n)
        db.commit()
    if fresh and origin == "operational":  # demo notices never leave the application
        send_webhook([{"rule": n.rule, "severity": n.severity, "title": n.title, "link": n.link} for n in fresh if not n.finance])
    return sent


def send_webhook(events: list[dict]) -> bool:
    s = get_settings()
    if not s.webhook_url or not s.webhook_secret or not events:
        return False
    body = json.dumps({"source": "more360", "sent_at": datetime.now(UTC).isoformat(), "events": events}).encode()
    signature = hmac.new(s.webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    try:
        httpx.post(s.webhook_url, content=body, headers={"Content-Type": "application/json", "X-MORE360-Signature": f"sha256={signature}"}, timeout=10).raise_for_status()
        return True
    except httpx.HTTPError:
        log.exception("Webhook delivery failed")
        return False


def run_all() -> list[dict]:
    """Safe with several server processes: an advisory lock lets only one run at a time."""
    out = []
    with system_session() as lock:
        if not lock.execute(text("SELECT pg_try_advisory_lock(360360)")).scalar():
            return []
        try:
            for org_id, origin, as_of in lock.execute(select(m.Organization.id, m.Organization.data_origin, m.Organization.as_of_date)).all():
                out.append({"org_id": org_id, **run_workspace(org_id, origin, as_of or date.today())})
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(360360)"))
    return out
