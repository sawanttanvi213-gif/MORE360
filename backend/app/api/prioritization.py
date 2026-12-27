from itertools import combinations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..analytics import optimizer
from ..analytics import prioritization as pz
from ..analytics.portfolio import Portfolio, ProjectFacts
from ..core.security import CurrentUser, current_user, get_db, require
from ..core.util import clean
from ..services import records as rec
from ..services.audit import audit
from ..services.decision_support import default_rules
from ..services.portfolio_loader import load_criteria
from .context import get_portfolio

router = APIRouter(prefix="/prioritization", tags=["prioritization"])
RANKED = ("Proposed", "Under Evaluation", "Approved", "Active", "On Hold")


def pool(pf: Portfolio) -> list[ProjectFacts]:
    return [p for p in pf.projects if p.status in RANKED]


def parse_weights(raw: str | None, saved: dict[str, float]) -> dict[str, float]:
    """`weights=key:0.3,key:0.2` previews other weights without saving them."""
    if not raw:
        return saved
    try:
        given = {k: float(v) for k, v in (part.split(":") for part in raw.split(","))}
    except ValueError as exc:
        raise HTTPException(422, "Weights are not readable.") from exc
    if set(given) != set(saved):
        raise HTTPException(422, "Give a weight for every criterion.")
    try:
        pz.check_weights(given)
    except pz.WeightError as exc:
        raise HTTPException(422, str(exc)) from exc
    return given


@router.get("")
def ranking(weights: str | None = None, db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    criteria = load_criteria(db)
    saved = {c.key: c.weight for c in criteria}
    w = parse_weights(weights, saved)
    items = []
    for p in pool(pf):
        score = pz.priority_score(p.scores, w)
        items.append({
            "project_id": p.id, "code": p.code, "name": p.name, "department": p.department, "department_id": p.department_id, "status": p.status, "score": score, "saved_score": p.score, "calculated": pz.classify(score, pf.settings),
            "recommendation": p.override or pz.classify(score, pf.settings), "override": p.override, "breakdown": pz.breakdown(p.scores, w), "missing": [c.name for c in criteria if c.key not in p.scores],
            "impact": p.scores.get("expected_impact"), "alignment": p.scores.get("strategic_alignment"), "effort_hours": p.remaining_hours if p.status in ("Active", "On Hold") else p.estimated_hours, "cost": p.forward_cost if p.finance_visible else None, "objective": p.objective, "mandatory": p.mandatory,
        })
    ranked = sorted((i for i in items if i["score"] is not None), key=lambda i: -i["score"])
    for n, i in enumerate(ranked, 1):
        i["rank"] = n
    old = {i["project_id"]: n for n, i in enumerate(sorted(ranked, key=lambda i: -(i["saved_score"] or 0)), 1)}
    for i in ranked:
        i["rank_change"] = old[i["project_id"]] - i["rank"]
    return clean({
        "criteria": [{"key": c.key, "name": c.name, "weight": w[c.key], "saved_weight": c.weight, "rubric": c.rubric} for c in criteria], "projects": ranked, "unscored": [i for i in items if i["score"] is None], "preview": w != saved,
        "thresholds": {k: pf.settings[f"threshold_{k}"] for k in ("prioritize", "proceed", "reassess")},
    })


class Weights(BaseModel):
    weights: dict[str, float]


@router.put("/weights")
def save_weights(body: Weights, db: Session = Depends(get_db), user: CurrentUser = Depends(require("weights.write"))):
    criteria = load_criteria(db)
    if set(body.weights) != {c.key for c in criteria}:
        raise HTTPException(422, "Give a weight for every criterion.")
    try:
        pz.check_weights(body.weights)
    except pz.WeightError as exc:
        raise HTTPException(422, str(exc)) from exc
    changes = {c.key: [c.weight, body.weights[c.key]] for c in criteria if c.weight != body.weights[c.key]}
    for c in criteria:
        c.weight = body.weights[c.key]
    audit(db, user, "updated", "evaluation_criteria", None, "Changed evaluation weights", changes=changes)
    rec.commit(db)
    return {"ok": True}


class EvaluationIn(BaseModel):
    scores: dict[str, int]
    evidence: dict[str, str] = {}
    note: str = ""


@router.post("/projects/{project_id}/evaluate", status_code=201)
def evaluate(project_id: int, body: EvaluationIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("evaluation.write"))):
    p = db.get(m.Project, project_id)
    if p is None:
        raise HTTPException(404, "Project not found.")
    if not user.can_edit_department(p.department_id):
        raise HTTPException(403, "You can only evaluate projects in your own department.")
    if p.status not in RANKED:
        raise HTTPException(409, f"A project that is {p.status.lower()} is not evaluated.")
    weights = {c.key: c.weight for c in load_criteria(db)}
    if not set(body.scores) <= set(weights) or any(not 1 <= s <= 5 for s in body.scores.values()):
        raise HTTPException(422, "Scores must be whole numbers from 1 to 5.")
    if not body.scores:
        raise HTTPException(422, "Score at least one criterion.")
    score = pz.priority_score(body.scores, weights)
    db.execute(update(m.ProjectEvaluation).where(m.ProjectEvaluation.project_id == project_id).values(is_current=False))
    ev = m.ProjectEvaluation(project_id=project_id, evaluator=user.name, evaluated_on=user.today, note=body.note, weights=weights, priority_score=score, is_current=True)
    db.add(ev)
    db.flush()
    db.add_all(m.EvaluationScore(evaluation_id=ev.id, criterion_key=k, score=s, evidence=body.evidence.get(k, "")) for k, s in body.scores.items())
    if p.status == "Proposed":
        p.status = "Under Evaluation"
    p.last_update = user.today
    audit(db, user, "evaluated", "projects", p.id, f"Evaluated {p.name}" + (f": {score:.0f} of 100" if score is not None else ": incomplete"), project_id=p.id)
    rec.commit(db)
    return clean({"score": score, "missing": [k for k in weights if k not in body.scores]})


class OverrideIn(BaseModel):
    recommendation: str
    justification: str = Field(min_length=20)


@router.post("/projects/{project_id}/override", status_code=201)
def override(project_id: int, body: OverrideIn, db: Session = Depends(get_db), user: CurrentUser = Depends(require("override.write"))):
    if body.recommendation not in pz.RECOMMENDATIONS:
        raise HTTPException(422, "Choose one of the recommendation categories.")
    p = db.get(m.Project, project_id)
    if p is None:
        raise HTTPException(404, "Project not found.")
    db.execute(update(m.ScoreOverride).where(m.ScoreOverride.project_id == project_id).values(is_active=False))
    db.add(m.ScoreOverride(project_id=project_id, recommendation=body.recommendation, justification=body.justification.strip(), decided_by=user.name, decided_on=user.today))
    audit(db, user, "override", "projects", project_id, f"Set recommendation to {body.recommendation}: {body.justification.strip()}", project_id=project_id)
    rec.commit(db)
    return {"ok": True}


@router.delete("/projects/{project_id}/override", status_code=204)
def clear_override(project_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(require("override.write"))):
    db.execute(update(m.ScoreOverride).where(m.ScoreOverride.project_id == project_id).values(is_active=False))
    audit(db, user, "override", "projects", project_id, "Removed the leadership override", project_id=project_id)
    rec.commit(db)


@router.get("/compare")
def compare(ids: list[int] = Query(), db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    chosen = [p for i in dict.fromkeys(ids) if (p := pf.project(i))]
    if not 2 <= len(chosen) <= 5:
        raise HTTPException(422, "Choose between two and five projects.")
    criteria = load_criteria(db)
    weights, labels = {c.key: c.weight for c in criteria}, {c.key: c.name for c in criteria}
    chosen.sort(key=lambda p: -(p.score if p.score is not None else -1))
    return clean({
        "criteria": [{"key": c.key, "name": c.name, "weight": c.weight, "rubric": c.rubric} for c in criteria],
        "projects": [{"project_id": p.id, "code": p.code, "name": p.name, "department": p.department, "status": p.status, "score": p.score, "recommendation": p.recommendation, "scores": p.scores, "forward_cost": p.forward_cost if p.finance_visible else None,
                      "remaining_hours": p.remaining_hours, "weekly_hours": p.weekly_need(pf.today), "target": p.target, "objective": p.objective} for p in chosen],
        "pairs": [{"a": a.name, "b": b.name, **pz.compare({"name": a.name, "scores": a.scores}, {"name": b.name, "scores": b.scores}, weights, labels)} for a, b in combinations(chosen, 2)],
    })


@router.get("/sensitivity")
def sensitivity(change: float = 0.5, db: Session = Depends(get_db), pf: Portfolio = Depends(get_portfolio)):
    criteria = load_criteria(db)
    if not criteria:
        return {"criteria": [], "stability": [], "note": "No evaluation criteria are configured."}
    result = pz.sensitivity([{"id": p.id, "name": p.name, "scores": p.scores} for p in pool(pf)], {c.key: c.weight for c in criteria}, max(0.1, min(change, 1)))
    names = {c.key: c.name for c in criteria}
    for c in result["criteria"]:
        c["name"] = names[c["key"]]
    return clean(result)


# ---------------------------------------------------------------- optimization
class OptimizeIn(BaseModel):
    budget: float | None = Field(None, ge=0)
    use_budget: bool = True
    keep_active: bool = True
    min_score: float = Field(40, ge=0, le=100)
    capacity_percent: float = Field(80, ge=10, le=100)
    horizon_weeks: int = Field(13, ge=4, le=26)
    mandatory: list[int] = []
    excluded: list[int] = []


@router.post("/optimize")
def optimize(body: OptimizeIn, user: CurrentUser = Depends(require("optimizer.run")), pf: Portfolio = Depends(get_portfolio)):
    if user.finance_scope != "all":
        raise HTTPException(403, "The optimizer needs organization-wide financial access.")
    if not pf.people:
        raise HTTPException(422, "Add people and their skills first. Without them there is no capacity to plan with.")
    clash = set(body.mandatory) & set(body.excluded)
    if clash:
        raise HTTPException(422, f"{pf.project(clash.pop()).name} is both required and excluded.")
    base = default_rules(pf)
    budget = (body.budget if body.budget is not None else base.budget) if body.use_budget else None
    rules = optimizer.Rules(budget, body.keep_active, body.min_score, set(body.mandatory), set(body.excluded), body.capacity_percent)
    return clean(optimizer.optimize(pf, rules, pf.weeks(body.horizon_weeks)))


class SaveRun(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    settings: OptimizeIn


@router.post("/recommendations", status_code=201)
def save_run(body: SaveRun, db: Session = Depends(get_db), user: CurrentUser = Depends(require("optimizer.run")), pf: Portfolio = Depends(get_portfolio)):
    """Runs again on the server so a stored recommendation always matches its settings."""
    result = optimize(body.settings, user, pf)
    row = m.PortfolioRecommendation(name=body.name, settings=body.settings.model_dump(), results=result, created_by=user.name)
    db.add(row)
    db.flush()
    audit(db, user, "created", "portfolio_recommendations", row.id, f"Saved portfolio recommendation: {body.name}")
    rec.commit(db)
    return {"id": row.id}


@router.get("/recommendations")
def list_runs(db: Session = Depends(get_db), _user: CurrentUser = Depends(current_user)):
    return clean([{"id": r.id, "name": r.name, "status": r.status, "created_by": r.created_by, "created_at": r.created_at, "decided_by": r.decided_by, "decided_on": r.decided_on, "settings": r.settings, "outcome": r.results.get("status"), "totals": r.results.get("totals"),
                   "selected": [x["name"] for x in r.results.get("selected", [])], "deferred": [x["name"] for x in r.results.get("deferred", [])]} for r in db.scalars(select(m.PortfolioRecommendation).order_by(m.PortfolioRecommendation.id.desc()))])


class Verdict(BaseModel):
    approve: bool


@router.post("/recommendations/{run_id}/decide")
def decide(run_id: int, body: Verdict, db: Session = Depends(get_db), user: CurrentUser = Depends(require("decisions.approve"))):
    """Records the decision. Project statuses are changed one by one by a person, never by the optimizer."""
    r = db.get(m.PortfolioRecommendation, run_id)
    if r is None:
        raise HTTPException(404, "Recommendation not found.")
    if r.status != "Pending":
        raise HTTPException(409, "This recommendation has already been decided.")
    r.status, r.decided_by, r.decided_on = "Approved" if body.approve else "Rejected", user.name, user.today
    audit(db, user, "decided", "portfolio_recommendations", r.id, f"{r.status} portfolio recommendation: {r.name}")
    rec.commit(db)
    return {"status": r.status}
