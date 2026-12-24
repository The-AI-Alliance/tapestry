"""Does a patient satisfy a rule's antecedent? A small, explicit condition grammar.

An antecedent is a list of conditions, all of which must hold. Four condition kinds:

``value``: an aggregate of a feature compared to a threshold::

    {"feature": "hba1c", "agg": "last", "op": ">=", "value": 6.5}

  ``agg`` is one of ``last``, ``first``, ``min``, ``max``, ``mean``, ``any``
  (``any`` = at least one observation satisfies the comparison).

``exists``: the feature was observed at least once (e.g. a diagnosis event)::

    {"feature": "statin_start", "exists": true}

``trend``: the feature rose or fell by at least ``min_change`` within ``window_days``::

    {"feature": "egfr", "trend": "falling", "min_change": 10, "window_days": 365}

``sequence``: a temporal pattern, each step satisfied at a time no earlier than the
previous step, with the whole sequence inside ``within_days``::

    {"sequence": [{"feature": "weight", "op": ">", "value": 100},
                  {"feature": "hba1c", "op": ">=", "value": 6.5}],
     "within_days": 365}

A different rule-card format can be supported by passing any callable with the
signature of :func:`matches` to the checks (see ``run.py --matcher``).
"""

from __future__ import annotations

import operator
from collections.abc import Callable
from typing import Any

from rulecard_privacy.formats import Observation, Patient

_OPS: dict[str, Callable[[float, float], bool]] = {
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
}

Matcher = Callable[[Patient, list[dict[str, Any]]], bool]


class ConditionError(ValueError):
    """A condition the grammar does not understand. Never silently treated as false."""


def _numeric(obs: list[Observation]) -> list[tuple[float, float]]:
    return [(t, v) for t, v in obs if v is not None]


def _compare(cond: dict[str, Any], value: float) -> bool:
    try:
        op = _OPS[cond["op"]]
    except KeyError as exc:
        raise ConditionError(f"unknown or missing op in {cond!r}") from exc
    return op(value, float(cond["value"]))


def _value_condition(patient: Patient, cond: dict[str, Any]) -> bool:
    obs = _numeric(patient.observations(cond["feature"]))
    if not obs:
        return False
    values = [v for _, v in obs]
    agg = cond.get("agg", "last")
    if agg == "any":
        return any(_compare(cond, v) for v in values)
    aggregates = {
        "last": lambda: values[-1],
        "first": lambda: values[0],
        "min": lambda: min(values),
        "max": lambda: max(values),
        "mean": lambda: sum(values) / len(values),
    }
    if agg not in aggregates:
        raise ConditionError(f"unknown agg {agg!r}")
    return _compare(cond, aggregates[agg]())


def _trend_condition(patient: Patient, cond: dict[str, Any]) -> bool:
    obs = _numeric(patient.observations(cond["feature"]))
    direction = cond["trend"]
    if direction not in ("rising", "falling"):
        raise ConditionError(f"trend must be rising or falling, got {direction!r}")
    min_change = float(cond["min_change"])
    window = float(cond.get("window_days", float("inf")))
    for i, (t1, v1) in enumerate(obs):
        for t2, v2 in obs[i + 1 :]:
            if t2 - t1 > window:
                break
            delta = v2 - v1
            if (direction == "rising" and delta >= min_change) or (direction == "falling" and -delta >= min_change):
                return True
    return False


def _step_times(patient: Patient, step: dict[str, Any]) -> list[float]:
    """Times at which a single sequence step is satisfied."""
    obs = patient.observations(step["feature"])
    if step.get("exists"):
        return [t for t, _ in obs]
    return [t for t, v in obs if v is not None and _compare(step, v)]


def _sequence_condition(patient: Patient, cond: dict[str, Any]) -> bool:
    steps = cond["sequence"]
    within = float(cond.get("within_days", float("inf")))
    times = [_step_times(patient, s) for s in steps]

    def search(i: int, start: float | None, prev: float) -> bool:
        if i == len(steps):
            return True
        for t in times[i]:
            if t < prev:
                continue
            origin = t if start is None else start
            if t - origin > within:
                continue
            if search(i + 1, origin, t):
                return True
        return False

    return search(0, None, float("-inf"))


def condition_holds(patient: Patient, cond: dict[str, Any]) -> bool:
    """Whether one condition holds for the patient. Unknown conditions raise :class:`ConditionError`."""
    if "sequence" in cond:
        return _sequence_condition(patient, cond)
    if "trend" in cond:
        return _trend_condition(patient, cond)
    if cond.get("exists"):
        return bool(patient.observations(cond["feature"]))
    if "op" in cond:
        return _value_condition(patient, cond)
    raise ConditionError(f"unrecognized condition {cond!r}")


def matches(patient: Patient, conditions: list[dict[str, Any]]) -> bool:
    """True when the patient satisfies every condition."""
    return all(condition_holds(patient, c) for c in conditions)
