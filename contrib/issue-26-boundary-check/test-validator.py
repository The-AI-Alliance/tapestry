"""Deterministic CPU unit tests for contribution validator (Issue #26)."""

from __future__ import annotations

import json
import numpy as np

from validator import (
    LayerSpec,
    MagnitudeLimits,
    apply_validated_contribution,
    validate_contribution,
)


def _schema() -> dict[str, LayerSpec]:
    return {
        "layer1.weight": LayerSpec(shape=(2, 2), allowed_dtypes=frozenset({"float32"})),
        "layer1.bias": LayerSpec(shape=(2,), allowed_dtypes=frozenset({"float32", "float64"})),
    }


def test_accepts_exact_valid_contribution_and_computes_stats() -> None:
    update = {
        "layer1.weight": np.array([[1.0, -1.0], [0.5, -0.5]], dtype=np.float32),
        "layer1.bias": np.array([0.0, 2.0], dtype=np.float64),
    }

    result = validate_contribution(update=update, expected_schema=_schema())

    assert result.accepted is True
    assert result.findings == ()
    assert set(result.per_layer_stats.keys()) == {"layer1.weight", "layer1.bias"}
    assert result.global_stats is not None
    assert result.global_stats.num_layers == 2
    assert result.global_stats.total_elements == 6
    assert np.isclose(result.global_stats.max_abs, 2.0)

    # Confirm JSON serializability for machine-readable findings.
    encoded = json.dumps(result.to_dict())
    assert '"accepted": true' in encoded


def test_rejects_missing_and_unexpected_parameters() -> None:
    update = {
        "layer1.weight": np.zeros((2, 2), dtype=np.float32),
        "extra.param": np.zeros((1,), dtype=np.float32),
    }

    result = validate_contribution(update=update, expected_schema=_schema())
    codes = {f.code for f in result.findings}

    assert result.accepted is False
    assert "MISSING_PARAMETER" in codes
    assert "UNEXPECTED_PARAMETER" in codes


def test_rejects_shape_and_dtype_mismatch() -> None:
    update = {
        "layer1.weight": np.zeros((2, 3), dtype=np.float32),
        "layer1.bias": np.zeros((2,), dtype=np.int32),
    }

    result = validate_contribution(update=update, expected_schema=_schema())
    codes = {f.code for f in result.findings}

    assert result.accepted is False
    assert "SHAPE_MISMATCH" in codes
    assert "DTYPE_MISMATCH" in codes


def test_rejects_nan_and_inf() -> None:
    update = {
        "layer1.weight": np.array([[np.nan, 0.0], [0.0, 0.0]], dtype=np.float32),
        "layer1.bias": np.array([0.0, np.inf], dtype=np.float32),
    }

    result = validate_contribution(update=update, expected_schema=_schema())
    codes = {f.code for f in result.findings}

    assert result.accepted is False
    assert "NAN_VALUE" in codes
    assert "INF_VALUE" in codes


def test_enforces_per_layer_and_global_magnitude_limits() -> None:
    update = {
        "layer1.weight": np.full((2, 2), 2.0, dtype=np.float32),
        "layer1.bias": np.array([1.0, 1.0], dtype=np.float32),
    }
    limits = MagnitudeLimits(
        max_abs_per_layer=1.5,
        max_l2_per_layer=3.0,
        max_abs_global=1.8,
        max_l2_global=4.0,
    )

    result = validate_contribution(update=update, expected_schema=_schema(), limits=limits)
    codes = {f.code for f in result.findings}

    assert result.accepted is False
    assert "LAYER_MAX_ABS_EXCEEDED" in codes
    assert "LAYER_L2_EXCEEDED" in codes
    assert "GLOBAL_MAX_ABS_EXCEEDED" in codes
    assert "GLOBAL_L2_EXCEEDED" in codes


def test_rejected_contribution_does_not_mutate_shared_base() -> None:
    shared_base = {
        "layer1.weight": np.ones((2, 2), dtype=np.float32),
        "layer1.bias": np.zeros((2,), dtype=np.float32),
    }
    original_weight = shared_base["layer1.weight"].copy()
    original_bias = shared_base["layer1.bias"].copy()

    bad_update = {
        "layer1.weight": np.array([[np.nan, 1.0], [1.0, 1.0]], dtype=np.float32),
        "layer1.bias": np.array([1.0, 1.0], dtype=np.float32),
    }

    next_base, result = apply_validated_contribution(
        shared_base=shared_base,
        update=bad_update,
        expected_schema=_schema(),
    )

    assert result.accepted is False
    assert np.array_equal(shared_base["layer1.weight"], original_weight)
    assert np.array_equal(shared_base["layer1.bias"], original_bias)
    assert np.array_equal(next_base["layer1.weight"], original_weight)
    assert np.array_equal(next_base["layer1.bias"], original_bias)