from dataclasses import asdict, is_dataclass
from datetime import date, datetime

import numpy as np


def clean(value):
    """Plain JSON values: NumPy scalars, dates, sets and dataclasses converted, floats rounded, NaN to None."""
    if isinstance(value, dict):
        return {k if isinstance(k, str) else str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return None if value != value or value in (float("inf"), float("-inf")) else round(value, 4)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if is_dataclass(value) and not isinstance(value, type):
        return clean(asdict(value))
    return value


def find_cycle(edges: list[tuple[int, int]], new_edge: tuple[int, int]) -> bool:
    """Would adding `new_edge` (a depends on b) close a loop?"""
    graph: dict[int, list[int]] = {}
    for a, b in edges:
        graph.setdefault(a, []).append(b)
    start, goal = new_edge[1], new_edge[0]
    stack, seen = [start], set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node not in seen:
            seen.add(node)
            stack += graph.get(node, [])
    return False
