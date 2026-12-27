"""Shared request helpers: the portfolio for this user, and global filters."""
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from ..analytics.portfolio import Portfolio, ProjectFacts
from ..core.security import CurrentUser, current_user, get_db
from ..services.portfolio_loader import load_portfolio


def get_portfolio(db: Session = Depends(get_db), user: CurrentUser = Depends(current_user)) -> Portfolio:
    return load_portfolio(db, user.today, finance_scope=user.finance_scope, department_id=user.department_id)


@dataclass
class Filters:
    date_from: date
    date_to: date
    department_id: int | None = None
    project_id: int | None = None
    owner_id: int | None = None
    status: str | None = None

    def keep(self, p: ProjectFacts) -> bool:
        return ((not self.department_id or p.department_id == self.department_id) and (not self.project_id or p.id == self.project_id)
                and (not self.owner_id or p.owner_id == self.owner_id) and (not self.status or p.status == self.status))

    def projects(self, pf: Portfolio) -> list[ProjectFacts]:
        return [p for p in pf.projects if self.keep(p)]


def get_filters(user: CurrentUser = Depends(current_user), date_from: date | None = None, date_to: date | None = None, department_id: int | None = None,
                project_id: int | None = None, owner_id: int | None = None, status: str | None = Query(None)) -> Filters:
    end = date_to or user.today
    start = date_from or end - timedelta(days=365)
    return Filters(min(start, end), end, department_id, project_id, owner_id, status)
