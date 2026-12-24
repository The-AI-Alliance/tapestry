"""Condition grammar: each kind, the time logic, and loud failure on unknown input."""

# pylint: disable=wrong-import-position,redefined-outer-name

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rulecard_privacy.formats import Patient
from rulecard_privacy.matcher import ConditionError, condition_holds, matches


def _p(**series) -> Patient:
    return Patient("p", "S", {k: sorted(v) for k, v in series.items()})


P = _p(
    hba1c=[(0, 5.8), (100, 6.2), (300, 6.9)],
    weight=[(0, 104.0), (200, 98.0)],
    egfr=[(0, 80.0), (100, 75.0), (500, 55.0)],
    statin_start=[(320, None)],
)


@pytest.mark.parametrize(
    "agg,op,value,expected",
    [
        ("last", ">=", 6.5, True),
        ("first", ">=", 6.5, False),
        ("max", ">", 6.8, True),
        ("min", "<", 6.0, True),
        ("mean", ">", 6.5, False),
        ("any", ">", 6.8, True),
    ],
)
def test_value_aggregates(agg, op, value, expected):
    """Value aggregates."""
    assert condition_holds(P, {"feature": "hba1c", "agg": agg, "op": op, "value": value}) is expected


def test_missing_feature_never_matches():
    """Missing feature never matches."""
    assert not condition_holds(P, {"feature": "ldl", "op": ">", "value": 0})
    assert not condition_holds(P, {"feature": "ldl", "exists": True})


def test_exists():
    """Exists."""
    assert condition_holds(P, {"feature": "statin_start", "exists": True})


def test_trend_respects_window():
    """Trend respects window."""
    falling = {"feature": "egfr", "trend": "falling", "min_change": 20}
    assert condition_holds(P, falling)  # 75 -> 55
    assert not condition_holds(P, {**falling, "window_days": 365})  # drop took 400 days
    assert condition_holds(P, {"feature": "hba1c", "trend": "rising", "min_change": 1.0, "window_days": 300})


def test_sequence_order_and_window():
    """Sequence order and window."""
    seq = {"sequence": [{"feature": "weight", "op": ">", "value": 100}, {"feature": "hba1c", "op": ">=", "value": 6.5}]}
    assert condition_holds(P, {**seq, "within_days": 365})
    assert not condition_holds(P, {**seq, "within_days": 200})
    backwards = {"sequence": list(reversed(seq["sequence"])), "within_days": 1000}
    assert not condition_holds(P, backwards)  # high HbA1c never precedes weight > 100
    with_event = {
        "sequence": [{"feature": "hba1c", "op": ">=", "value": 6.5}, {"feature": "statin_start", "exists": True}],
        "within_days": 30,
    }
    assert condition_holds(P, with_event)


def test_conjunction():
    """Conjunction."""
    assert matches(P, [{"feature": "statin_start", "exists": True}, {"feature": "hba1c", "op": ">=", "value": 6.5}])
    assert not matches(P, [{"feature": "statin_start", "exists": True}, {"feature": "hba1c", "op": ">=", "value": 9}])


@pytest.mark.parametrize(
    "cond",
    [
        {"feature": "hba1c"},
        {"feature": "hba1c", "op": "~", "value": 1},
        {"feature": "hba1c", "agg": "median", "op": ">", "value": 1},
        {"feature": "egfr", "trend": "sideways", "min_change": 1},
    ],
)
def test_unknown_conditions_fail_loudly(cond):
    """Unknown conditions fail loudly."""
    with pytest.raises(ConditionError):
        condition_holds(P, cond)
