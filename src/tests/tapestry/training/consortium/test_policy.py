"""Property-based and unit tests for ContributionPolicy."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tapestry.training.consortium import ContributionPolicy, ContributionWeighting
from tests.test_utils.hypothesis.model_strategies import (
    max_node_weights,
    node_ids,
    quality_floors,
    quality_score_maps,
)

# ---------------------------------------------------------------------------
# Constructor validation
# ---------------------------------------------------------------------------


def test_negative_quality_floor_raises():
    with pytest.raises(ValueError, match="quality_floor"):
        ContributionPolicy(quality_floor=-0.01)


@pytest.mark.parametrize("quality_floor", [float("nan"), float("inf")])
def test_non_finite_quality_floor_raises(quality_floor):
    with pytest.raises(ValueError, match="quality_floor"):
        ContributionPolicy(quality_floor=quality_floor)


def test_zero_max_node_weight_raises():
    with pytest.raises(ValueError, match="max_node_weight"):
        ContributionPolicy(max_node_weight=0.0)


def test_max_node_weight_above_one_raises():
    with pytest.raises(ValueError, match="max_node_weight"):
        ContributionPolicy(max_node_weight=1.0001)


def test_invalid_weighting_string_raises():
    with pytest.raises(ValueError):
        ContributionPolicy(weighting="unknown")


# ---------------------------------------------------------------------------
# Quality-weighting properties
# ---------------------------------------------------------------------------


@given(quality_floors(), max_node_weights(), quality_score_maps())
def test_quality_weights_sum_to_one_when_non_empty(quality_floor, max_node_weight, scores):
    """For quality weighting, non-empty output always sums to 1.0."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)
    weights = policy.weights(scores)

    if weights:
        assert sum(weights.values()) == pytest.approx(1.0, abs=1e-9)


@given(quality_floors(), max_node_weights(), quality_score_maps())
def test_quality_weights_exclude_below_floor(quality_floor, max_node_weight, scores):
    """No node with a score below the quality floor appears in the output."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)
    weights = policy.weights(scores)

    for node_id, score in scores.items():
        if score < quality_floor:
            assert node_id not in weights


@given(quality_floors(), max_node_weights(), quality_score_maps())
def test_contribution_policy_applies_quality_floor_and_capture_cap(quality_floor, max_node_weight, weights_map) -> None:
    """Governed weighting drops weak updates and caps dominant nodes."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)
    weights = policy.weights(weights_map)

    assert len(weights) <= len(weights_map)  # Some may have been filtered.
    if len(weights):  # At least some survived filtering
        for key in weights:
            if weights_map[key] < quality_floor:
                assert key not in weights
            elif max_node_weight * len(weights) > 1.0:
                # The max_node_weight won't be observed if there are too few weights after quality filtering!
                assert weights[key] < max_node_weight or weights[key] == pytest.approx(max_node_weight)
        assert sum(weights.values()) == pytest.approx(1.0)
    else:  # All were filtered. Confirm this is valid.
        for value in weights_map.values():
            assert value <= quality_floor


@given(
    st.dictionaries(
        node_ids(),
        st.floats(min_value=1e-9, max_value=10.0, allow_nan=False, allow_infinity=False),
        min_size=2,
        max_size=12,
    ),
    max_node_weights(),
)
def test_quality_weights_respect_cap_when_enforceable(scores, max_node_weight):
    """No individual weight exceeds max_node_weight when enough nodes are accepted.

    The cap is only enforceable when the number of accepted nodes n satisfies
    ``max_node_weight * n >= 1``, i.e. no single node *must* exceed the cap to
    reach a sum of 1.0.  Below that threshold the cap is vacuous.
    """
    policy = ContributionPolicy(quality_floor=0.0, max_node_weight=max_node_weight)
    weights = policy.weights(scores)

    n = len(weights)
    if n > 0 and max_node_weight * n >= 1.0 + 1e-9:
        # In this regime the cap is enforceable; verify no node exceeds it.
        for w in weights.values():
            assert w <= max_node_weight + 1e-9


@given(quality_floors(), max_node_weights(), quality_score_maps())
def test_quality_weights_all_non_negative(quality_floor, max_node_weight, scores):
    """All output weights must be non-negative."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)
    weights = policy.weights(scores)

    for w in weights.values():
        assert w >= 0.0


@given(quality_floors(), max_node_weights(), quality_score_maps())
def test_quality_output_keys_are_subset_of_input(quality_floor, max_node_weight, scores):
    """Output node IDs are always a subset of input node IDs."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)
    weights = policy.weights(scores)

    assert weights.keys() <= scores.keys()


# ---------------------------------------------------------------------------
# Equal-weighting properties
# ---------------------------------------------------------------------------


@given(quality_floors())
def test_equal_contribution_policy_ignores_quality_magnitude_after_floor(quality_floor) -> None:
    """The equal MVP option gives every accepted participant the same influence."""
    policy = ContributionPolicy(quality_floor=quality_floor, weighting=ContributionWeighting.EQUAL)

    def adjust(x, delta):
        x = quality_floor + delta
        x = min(x, 1.0)
        x = max(x, 0.0)
        return x

    dominant = adjust(quality_floor, 0.01)
    weak = adjust(quality_floor, -0.01)
    init_weights = {
        "strong": 0.95,
        "dominant": dominant,
        "weak": weak,
    }
    weights = policy.weights(init_weights)

    if quality_floor > 0.0:
        assert weights == {
            "strong": pytest.approx(0.5, abs=1e-5),
            "dominant": pytest.approx(0.5, abs=1e-5),
        }
    else:
        assert weights == {
            "strong": pytest.approx(0.33333, abs=1e-5),
            "dominant": pytest.approx(0.33333, abs=1e-5),
            "weak": pytest.approx(0.33333, abs=1e-5),
        }


@given(quality_floors(), quality_score_maps())
def test_equal_weights_sum_to_one_when_non_empty(quality_floor, scores):
    """For equal weighting, non-empty output always sums to 1.0."""
    policy = ContributionPolicy(quality_floor=quality_floor, weighting=ContributionWeighting.EQUAL)
    weights = policy.weights(scores)

    if weights:
        assert sum(weights.values()) == pytest.approx(1.0, abs=1e-9)


@given(quality_floors(), quality_score_maps())
def test_equal_weights_are_uniform(quality_floor, scores_map):
    """Every accepted node receives the same weight under equal weighting."""
    policy = ContributionPolicy(quality_floor=quality_floor, weighting=ContributionWeighting.EQUAL)
    weights = policy.weights(scores_map)

    values = list(weights.values())
    if values:
        expected = 1.0 / len(values)
        for w in values:
            assert w == pytest.approx(expected, abs=1e-9)


@given(quality_floors(), quality_score_maps())
def test_equal_weights_exclude_below_floor(quality_floor, scores_map):
    """Equal weighting still applies the quality floor."""
    policy = ContributionPolicy(quality_floor=quality_floor, weighting=ContributionWeighting.EQUAL)
    weights = policy.weights(scores_map)

    for node_id, score in scores_map.items():
        if score < quality_floor:
            assert node_id not in weights


# ---------------------------------------------------------------------------
# Edge-case unit tests
# ---------------------------------------------------------------------------


def test_all_below_floor_returns_empty():
    """All scores below the floor → empty dict, not an error."""
    policy = ContributionPolicy(quality_floor=0.5)
    assert policy.weights({"a": 0.1, "b": 0.3}) == {}


def test_single_accepted_node_gets_full_weight():
    """One node above the floor receives a weight of 1.0."""
    policy = ContributionPolicy(quality_floor=0.5)
    weights = policy.weights({"only": 0.9, "filtered": 0.2})

    assert set(weights) == {"only"}
    assert weights["only"] == pytest.approx(1.0)


def test_equal_weighting_string_alias():
    """ContributionPolicy accepts the string alias 'equal' for the weighting arg."""
    policy = ContributionPolicy(weighting="equal")
    assert policy.weighting is ContributionWeighting.EQUAL


def test_quality_weighting_string_alias():
    """ContributionPolicy accepts the string alias 'quality' for the weighting arg."""
    policy = ContributionPolicy(weighting="quality")
    assert policy.weighting is ContributionWeighting.QUALITY


def test_all_zero_scores_treated_as_equal():
    """When all accepted scores are 0.0, nodes receive equal weight (no ZeroDivisionError)."""
    policy = ContributionPolicy(quality_floor=0.0)
    weights = policy.weights({"a": 0.0, "b": 0.0, "c": 0.0})

    assert weights == {
        "a": pytest.approx(1 / 3),
        "b": pytest.approx(1 / 3),
        "c": pytest.approx(1 / 3),
    }


def test_empty_scores_returns_empty():
    """An empty input dict always returns an empty dict."""
    policy = ContributionPolicy()
    assert policy.weights({}) == {}


# ---------------------------------------------------------------------------
# Scores that are not finite numbers, or near the float maximum
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("weighting", list(ContributionWeighting))
@pytest.mark.parametrize("bad_score", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_score_is_rejected(weighting, bad_score):
    """A NaN or infinite score is rejected and cannot spoil the other weights."""
    policy = ContributionPolicy(weighting=weighting)
    assert policy.weights({"bad": bad_score, "good": 0.9}) == {"good": 1.0}


@given(
    quality_floors(),
    max_node_weights(),
    quality_score_maps(),
    st.dictionaries(
        st.text(alphabet="!?", min_size=1, max_size=4),
        st.sampled_from([float("inf"), float("-inf"), float("nan")]),
        min_size=1,
        max_size=3,
    ),
)
def test_non_finite_scores_do_not_change_the_other_weights(quality_floor, max_node_weight, scores, bad_scores):
    """Adding nodes with non-finite scores leaves everyone else's weight exactly as it was."""
    policy = ContributionPolicy(quality_floor=quality_floor, max_node_weight=max_node_weight)

    assert policy.weights(scores | bad_scores) == policy.weights(scores)


def test_huge_finite_scores_do_not_overflow():
    """Scores whose sum overflows to infinity still get finite weights in proportion."""
    policy = ContributionPolicy()

    assert policy.weights({"a": 1e308, "b": 1e308}) == {"a": pytest.approx(0.5), "b": pytest.approx(0.5)}
    assert policy.weights({"a": 1.5e308, "b": 0.5e308}) == {"a": pytest.approx(0.75), "b": pytest.approx(0.25)}


def test_integer_score_too_large_for_a_float_is_still_accepted():
    """A huge int is a finite number, so the finite-score check must not reject it or raise."""
    huge = 10**400

    assert ContributionPolicy(quality_floor=huge).quality_floor == huge
    assert ContributionPolicy().weights({"a": huge, "b": 1}) == {"a": pytest.approx(1.0), "b": pytest.approx(0.0)}
