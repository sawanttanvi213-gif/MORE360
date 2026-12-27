import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, get_db, require
from ..core.util import clean
from ..services import records as rec
from ..services import report_export, reports
from ..services.audit import audit
from .context import get_portfolio

router = APIRouter(prefix="/reports", tags=["reports"])
FORMATS = {"pdf": (report_export.to_pdf, "application/pdf"), "xlsx": (report_export.to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"), "csv": (report_export.to_csv, "text/csv; charset=utf-8")}


def allowed(user: CurrentUser, key: str) -> bool:
    if key not in reports.REPORTS:
        return False
    return not reports.REPORTS[key][4] or (user.finance_scope == "all" if key == "executive_decision" else user.finance_scope != "none")


@router.get("")
def catalogue(db: Session = Depends(get_db), user: CurrentUser = Depends(require("reports.read"))):
    history = [{"id": g.id, "report_key": g.report_key, "title": g.title, "by": g.generated_by, "date": g.generated_on, "params": g.params} for g in db.scalars(select(m.GeneratedReport).order_by(m.GeneratedReport.id.desc()).limit(15))]
    return clean({"reports": [{"key": k, "title": t, "description": d, "days": days} for k, (t, d, _b, days, _f) in reports.REPORTS.items() if allowed(user, k)], "history": history})


@router.get("/{key}")
def report(key: str, format: str = "json", date_from: date | None = None, date_to: date | None = None, department_id: int | None = None, project_id: int | None = None, db: Session = Depends(get_db), user: CurrentUser = Depends(require("reports.read")), pf: Portfolio = Depends(get_portfolio)):
    if key not in reports.REPORTS:
        raise HTTPException(404, "Report not found.")
    if not allowed(user, key):
        raise HTTPException(403, "This report contains financial information that is restricted for your role.")
    end = date_to or user.today
    start = date_from or end - timedelta(days=reports.REPORTS[key][3])
    if start > end:
        raise HTTPException(422, "The start date must be before the end date.")
    if department_id and db.get(m.Department, department_id) is None or project_id and pf.project(project_id) is None:
        raise HTTPException(404, "That department or project does not exist.")
    r = reports.build(key, reports.Ctx(db, user, pf, start, end, department_id, project_id))
    if format == "json":
        return clean(r)
    if format not in FORMATS:
        raise HTTPException(422, "Choose pdf, xlsx or csv.")
    render, media = FORMATS[format]
    data = render(r)
    db.add(m.GeneratedReport(report_key=key, title=r["title"], params=clean({"format": format, "from": start, "to": end, "department_id": department_id, "project_id": project_id, "scope": r["scope"]}), generated_by=user.name, generated_on=user.today))
    audit(db, user, "exported", "reports", None, f"Exported {r['title']} as {format.upper()}")
    rec.commit(db)
    name = re.sub(r"[^a-z0-9]+", "-", r["title"].lower()).strip("-")
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="more360-{name}-{end}.{format}"'})
