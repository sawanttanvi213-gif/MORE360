"""Transparent forecasts and an optional, gated machine-learning model.

Forecasts choose between three simple methods by rolling-origin backtest and always report the error of the
naive method, so a reader can see whether the forecast beats "same as last month".
"""
import numpy as np
import pandas as pd

from .portfolio import ProjectFacts

MIN_MONTHS = 9
MIN_PROJECTS_FOR_DELAY_MODEL = 60
MIN_TASKS_FOR_DELAY_MODEL = 300


def _naive(y, h):
    return np.repeat(y[-1], h)


def _average(y, h):
    return np.repeat(y[-3:].mean(), h)


def _trend(y, h):
    n = min(len(y), 12)
    slope, intercept = np.polyfit(np.arange(n), y[-n:], 1)
    return np.maximum(intercept + slope * np.arange(n, n + h), 0)


METHODS = {"Same as last month": _naive, "Three-month average": _average, "Twelve-month trend": _trend}


def forecast_series(values: list[float], horizon: int = 3) -> dict:
    """Values are complete months, oldest first."""
    y = np.asarray(values, dtype=float)
    if len(y) < MIN_MONTHS:
        return {"available": False, "reason": f"Needs {MIN_MONTHS} complete months of history. {len(y)} available."}
    errors: dict[str, list[float]] = {k: [] for k in METHODS}
    first = max(6, len(y) - 8)
    for t in range(first, len(y)):
        for name, f in METHODS.items():
            errors[name].append(float(y[t] - f(y[:t], 1)[0]))
    mae = {k: float(np.mean(np.abs(v))) for k, v in errors.items()}
    best = min(mae, key=mae.get)
    point = METHODS[best](y, horizon)
    spread = float(np.quantile(np.abs(errors[best]), 0.8))
    widths = spread * np.sqrt(np.arange(1, horizon + 1))
    return {
        "available": True, "method": best, "tested_months": len(y) - first, "mae": mae, "baseline_mae": mae["Same as last month"],
        "points": [{"value": float(p), "low": float(max(p - w, 0)), "high": float(p + w)} for p, w in zip(point, widths, strict=True)],
        "note": "The range covers about 80% of recent one-month forecast errors and widens with distance. It is indicative, not a guarantee.",
    }


def completion_estimate(p: ProjectFacts, today) -> dict:
    """Pace-based finish date: elapsed time divided by progress so far."""
    if p.status != "Active" or not p.start or p.progress is None:
        return {"available": False, "reason": "Needs an active project with a start date and measurable progress."}
    elapsed = (today - p.start).days
    if p.progress < 0.15 or elapsed < 21:
        return {"available": False, "reason": "Too early: needs three weeks of work and 15% progress."}
    if p.progress >= 1:
        return {"available": False, "reason": "All tracked work is complete."}
    finish = p.start + pd.Timedelta(days=round(elapsed / p.progress))
    slip = (finish - p.target).days if p.target else None
    return {"available": True, "date": finish, "days_from_target": slip, "note": "Assumes the rest of the work goes at the average pace so far."}


FEATURES = ["estimated_hours", "planned_days", "is_high_priority", "has_dependency", "open_tasks_of_assignee"]
FEATURE_LABELS = {"estimated_hours": "Estimated hours", "planned_days": "Planned duration", "is_high_priority": "High or critical priority",
                  "has_dependency": "Depends on another task", "open_tasks_of_assignee": "Assignee's other open tasks at start"}


def task_delay_model(tasks: pd.DataFrame, open_tasks: pd.DataFrame, synthetic: bool) -> dict:
    """Probability that a task finishes after its due date. Trained on older tasks and tested on newer ones.

    Only shown when it beats the base-rate forecast on the later, unseen period.
    """
    data = tasks.dropna(subset=FEATURES).sort_values("due_date")
    base = {"name": "Late task probability", "data_label": "Synthetic demonstration data" if synthetic else "Organization records",
            "minimum": f"{MIN_TASKS_FOR_DELAY_MODEL} finished tasks with at least 40 late", "records": int(len(data))}
    if len(data) < MIN_TASKS_FOR_DELAY_MODEL or data["late"].sum() < 40 or (~data["late"].astype(bool)).sum() < 40:
        return base | {"available": False, "reason": f"Not enough finished tasks yet: {len(data)} of {MIN_TASKS_FOR_DELAY_MODEL} needed."}
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import brier_score_loss, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    cut = int(len(data) * 0.7)
    train, test = data.iloc[:cut], data.iloc[cut:]
    if test["late"].nunique() < 2:
        return base | {"available": False, "reason": "The most recent period has no mix of late and on-time tasks to test against."}
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(train[FEATURES], train["late"])
    prob = model.predict_proba(test[FEATURES])[:, 1]
    rate = float(train["late"].mean())
    brier, base_brier = float(brier_score_loss(test["late"], prob)), float(brier_score_loss(test["late"], np.full(len(test), rate)))
    metrics = {
        "auc": float(roc_auc_score(test["late"], prob)), "brier": brier, "baseline_brier": base_brier, "train_size": cut, "test_size": len(test),
        "train_until": train["due_date"].max(), "late_rate_train": rate, "late_rate_test": float(test["late"].mean()),
    }
    coefs = model[-1].coef_[0]
    importance = sorted(({"feature": FEATURE_LABELS[f], "effect": float(c)} for f, c in zip(FEATURES, coefs, strict=True)), key=lambda d: -abs(d["effect"]))
    limits = [
        "Effects are associations. They do not show what causes delay.",
        "Trained on tasks, not people. It must not be used to assess an employee.",
        "Accuracy will change when real records replace the current data.",
    ]
    if brier >= base_brier * 0.98:
        return base | {"available": False, "metrics": metrics, "importance": importance, "limitations": limits,
                       "reason": "Trained, but not better than the average late rate on newer tasks. Predictions are switched off."}
    rng, pool = np.random.default_rng(360), []
    ready = open_tasks.dropna(subset=FEATURES)
    if len(ready):
        for _ in range(60):  # bootstrap spread of the prediction
            s = train.iloc[rng.integers(0, len(train), len(train))]
            if s["late"].nunique() == 2:
                pool.append(make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(s[FEATURES], s["late"]).predict_proba(ready[FEATURES])[:, 1])
    predictions = []
    if pool:
        lo, hi = np.quantile(pool, [0.1, 0.9], axis=0)
        for (_, t), p, a, b in zip(ready.iterrows(), model.predict_proba(ready[FEATURES])[:, 1], lo, hi, strict=True):
            predictions.append({"task_id": int(t["id"]), "title": t["title"], "project_id": int(t["project_id"]), "project": t["project"], "due_date": t["due_date"],
                                "probability": float(p), "low": float(a), "high": float(b)})
        predictions.sort(key=lambda d: -d["probability"])
    return base | {"available": True, "metrics": metrics, "importance": importance, "limitations": limits, "predictions": predictions[:15]}


def project_delay_gate(finished: int) -> dict:
    return {"name": "Project delay probability", "available": False, "records": finished, "minimum": f"{MIN_PROJECTS_FOR_DELAY_MODEL} finished projects",
            "reason": f"Switched off: {finished} finished projects are too few to train and test a model. Rule-based warnings and pace-based dates are used instead."}
