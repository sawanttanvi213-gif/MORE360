"""Multi-criteria scoring.

Priority score = SUM(weight x (criterion score - 1) / 4) x 100, with weights that sum to 1.
A project with any unscored criterion has no score. It is flagged, never filled in.
"""
import numpy as np

RECOMMENDATIONS = ("Prioritize", "Proceed with Conditions", "Reassess", "Defer")


class WeightError(ValueError):
    pass


def check_weights(weights: dict[str, float]) -> None:
    if not weights or any(w < 0 or w > 1 for w in weights.values()):
        raise WeightError("Each weight must be between 0% and 100%.")
    total = sum(weights.values())
    if abs(total - 1) > 0.001:
        raise WeightError(f"Weights must add up to 100%. They currently add up to {total * 100:.1f}%.")


def priority_score(scores: dict[str, int], weights: dict[str, float]) -> float | None:
    if any(k not in scores for k in weights):
        return None
    return sum(w * (scores[k] - 1) / 4 for k, w in weights.items()) * 100


def classify(score: float | None, settings: dict) -> str | None:
    if score is None:
        return None
    if score >= settings["threshold_prioritize"]:
        return "Prioritize"
    if score >= settings["threshold_proceed"]:
        return "Proceed with Conditions"
    if score >= settings["threshold_reassess"]:
        return "Reassess"
    return "Defer"


def breakdown(scores: dict[str, int], weights: dict[str, float]) -> list[dict]:
    return [
        {"key": k, "weight": w, "score": scores.get(k), "points": None if k not in scores else w * (scores[k] - 1) / 4 * 100, "max_points": w * 100}
        for k, w in weights.items()
    ]


def compare(a: dict, b: dict, weights: dict[str, float], labels: dict[str, str]) -> dict:
    """Why one project ranks above another: point difference by criterion. a and b need `name` and `scores`."""
    sa, sb = priority_score(a["scores"], weights), priority_score(b["scores"], weights)
    if sa is None or sb is None:
        missing = [x["name"] for x, s in ((a, sa), (b, sb)) if s is None]
        return {"difference": None, "drivers": [], "explanation": f"{' and '.join(missing)} cannot be ranked until every criterion is scored."}
    drivers = [{"key": k, "name": labels.get(k, k), "a": a["scores"][k], "b": b["scores"][k],
                "points": w * (a["scores"][k] - b["scores"][k]) / 4 * 100} for k, w in weights.items()]
    drivers.sort(key=lambda d: -abs(d["points"]))
    diff = sa - sb
    if abs(diff) < 0.05:
        text = f"{a['name']} and {b['name']} have the same score. The order between them is not meaningful."
    else:
        hi, lo, sign = (a, b, 1) if diff > 0 else (b, a, -1)
        pros = [d for d in drivers if d["points"] * sign > 0][:2]
        cons = [d for d in drivers if d["points"] * sign < 0][:1]
        text = f"{hi['name']} ranks higher by {abs(diff):.1f} points, mainly because of " + " and ".join(
            f"{d['name'].lower()} (+{abs(d['points']):.1f})" for d in pros)
        if cons:
            text += f". {lo['name']} is stronger on {cons[0]['name'].lower()} ({abs(cons[0]['points']):.1f} points)"
        text += "."
    return {"difference": diff, "drivers": drivers, "explanation": text}


def sensitivity(projects: list[dict], weights: dict[str, float], change: float = 0.5, draws: int = 500, top_n: int = 5) -> dict:
    """How much the ranking depends on the weights.

    Part 1 raises and lowers one weight at a time, rescaling the others. Part 2 varies all weights at once
    (Dirichlet draws around the current weights, fixed seed) and counts how often a project stays in the top group.
    """
    scored = [p for p in projects if priority_score(p["scores"], weights) is not None]
    if len(scored) < 2:
        return {"criteria": [], "stability": [], "note": "At least two fully scored projects are needed."}
    keys = list(weights)
    matrix = np.array([[(p["scores"][k] - 1) / 4 * 100 for k in keys] for p in scored])
    base_w = np.array([weights[k] for k in keys])

    def ranks(w: np.ndarray) -> np.ndarray:
        order = np.argsort(-(matrix @ w), kind="stable")
        out = np.empty(len(order), dtype=int)
        out[order] = np.arange(1, len(order) + 1)
        return out

    base = ranks(base_w)
    criteria = []
    for i, k in enumerate(keys):
        for direction in (1 + change, 1 - change):
            new = min(base_w[i] * direction, 1.0)
            rest = base_w.sum() - base_w[i]
            w = base_w * ((1 - new) / rest) if rest else base_w.copy()
            w[i] = new
            r = ranks(w)
            shift = np.abs(r - base)
            j = int(shift.argmax())
            criteria.append({
                "key": k, "from": float(base_w[i]), "to": float(new), "average_rank_change": float(shift.mean()),
                "largest_change": int(shift[j]), "most_affected": scored[j]["name"] if shift[j] else None,
                "top_group_changes": int(np.sum((base <= top_n) & (r > top_n))),
            })
    rng = np.random.default_rng(360)
    samples = rng.dirichlet(np.maximum(base_w, 1e-6) * 30, size=draws)
    order = np.argsort(-(matrix @ samples.T), axis=0, kind="stable")
    all_ranks = np.empty_like(order)
    np.put_along_axis(all_ranks, order, np.arange(1, len(scored) + 1)[:, None] * np.ones((1, draws), dtype=int), axis=0)
    stability = [
        {"project_id": p["id"], "name": p["name"], "rank": int(base[i]), "best_rank": int(np.percentile(all_ranks[i], 5)),
         "worst_rank": int(np.percentile(all_ranks[i], 95)), "top_share": float((all_ranks[i] <= top_n).mean())}
        for i, p in enumerate(scored)
    ]
    stability.sort(key=lambda s: s["rank"])
    return {"criteria": criteria, "stability": stability, "draws": draws, "top_n": top_n, "change": change, "note": None}
