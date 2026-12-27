import logging
from dataclasses import asdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..analytics.portfolio import Portfolio
from ..core.security import CurrentUser, current_user, get_db
from ..core.util import clean
from ..services import assistant_tools as tools
from ..services.ai_provider import get_provider
from .context import get_portfolio

router = APIRouter(prefix="/assistant", tags=["assistant"])
log = logging.getLogger("more360.ai")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.get("/info")
def info():
    provider = get_provider()
    return {"mode": provider.name if provider else "offline", "examples": [t.example for t in tools.TOOLS.values()]}


@router.post("/ask")
def ask(body: Question, db: Session = Depends(get_db), user: CurrentUser = Depends(current_user), pf: Portfolio = Depends(get_portfolio)):
    ctx = tools.Ctx(db, user, pf)
    name, args = tools.route(ctx, body.question)
    provider, written_by, notice = get_provider(), "rules", None
    if provider:
        try:
            name = provider.choose_tool(body.question, {k: t.description for k, t in tools.TOOLS.items()}) or name
        except Exception as exc:
            log.warning("Tool choice failed: %s", type(exc).__name__)
            provider, notice = None, "The language model was not reachable, so the built-in analysis answered."
    if not pf.projects and name:
        result = tools.NO_DATA
    else:
        result = tools.TOOLS[name].run(ctx, args) if name else tools.unsupported()
    out = asdict(result)
    if provider and name:
        try:
            better = provider.rewrite(body.question, out)
            if better:
                out |= better
                written_by = provider.name
        except Exception as exc:
            log.warning("Rewrite failed: %s", type(exc).__name__)
            notice = "The language model was not reachable, so the built-in analysis answered."
    return clean(out | {"question": body.question, "analysis": name, "analysis_label": tools.TOOLS[name].description if name else None, "written_by": written_by, "notice": notice, "data_label": "Synthetic demonstration data" if user.data_origin == "synthetic" else "Organization records", "as_of": user.today})
