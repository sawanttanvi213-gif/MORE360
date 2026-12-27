from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.security import CurrentUser, current_user, get_db
from ..models import Department, Employee, Task
from ..services import records as svc

router = APIRouter(tags=["records"])


@router.get("/meta/{key}")
def meta(key: str, user: CurrentUser = Depends(current_user)):
    res = svc.get_resource(key)
    return {"key": key, "label": res.label, "fields": svc.fields_of(res), "can_write": user.can(res.permission), "importable": res.importable}


@router.get("/lookups/{table}")
def lookup(table: str, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), project_id: int | None = None):
    if table == "users":
        raise HTTPException(403, "Not available.")
    model = {"departments": Department, "tasks": Task}.get(table) or svc.get_resource(table).model
    if table in svc.RESOURCES:
        svc.check_read(user, svc.RESOURCES[table])
    query = select(model)
    if project_id and "project_id" in model.__table__.columns:
        query = query.where(model.project_id == project_id)
    if model is Employee:
        query = query.where(Employee.is_active)
    rows = [{"id": o.id, "label": svc.label_of(o)} for o in db.scalars(query)]
    return sorted(rows, key=lambda r: r["label"].lower())


@router.get("/records/{key}")
def list_records(key: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), limit: int = 500, offset: int = 0, search: str = ""):
    filters = {k: v for k, v in request.query_params.items() if k not in ("limit", "offset", "search")}
    return svc.list_records(db, user, key, filters, search, max(1, min(limit, 1000)), max(offset, 0))


@router.post("/records/{key}", status_code=201)
def create(key: str, data: dict = Body(), db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    if key in ("projects", "tasks"):
        raise HTTPException(400, f"Use /{key} to create {key}.")
    obj = svc.create_record(db, user, key, data)
    return svc.serialize(db, user, svc.RESOURCES[key], [obj])[0]


@router.patch("/records/{key}/{record_id}")
def update(key: str, record_id: int, data: dict = Body(), db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    if key in ("projects", "tasks"):
        raise HTTPException(400, f"Use /{key} to change {key}.")
    obj = svc.update_record(db, user, key, record_id, data)
    return svc.serialize(db, user, svc.RESOURCES[key], [obj])[0]


@router.delete("/records/{key}/{record_id}", status_code=204)
def delete(key: str, record_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)):
    if key in ("projects", "tasks"):
        raise HTTPException(400, "Projects are archived, not deleted." if key == "projects" else "Use /tasks to delete tasks.")
    svc.delete_record(db, user, key, record_id)
