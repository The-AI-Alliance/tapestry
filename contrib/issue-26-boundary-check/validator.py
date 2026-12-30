"""Deterministic, CPU-testable contribution validator prior to aggregation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
import math
from typing import Any

import numpy as np


@dataclass(frozen=True)
class LayerSpec:
    """Expected schema for a single tensor in the Shared Base."""

    shape: tuple[int, ...]
    allowed_dtypes: frozenset[str]


@dataclass(frozen=True)
class MagnitudeLimits:
    """Optional upper bounds for update magnitudes (abs value and L2 norm)."""

    max_abs_global: float | None = None
    max_l2_global: float | None = None
    max_abs_per_layer: float | None = None
    max_l2_per_layer: float | None = None


@dataclass(frozen=True)
class ValidationFinding:
    """Machine-readable finding emitted by the validator."""

    code: str
    severity: str  # "error" | "warning"
    message: str
    layer: str | None = None


@dataclass(frozen=True)
class LayerStats:
    """Update statistics computed deterministically in float64."""

    layer: str
    shape: tuple[int, ...]
    dtype: str
    num_elements: int
    min_value: float
    max_value: float
    mean: float
    std: float
    l2_norm: float
    max_abs: float


@dataclass(frozen=True)
class GlobalStats:
    """Aggregated update statistics across all validated layers."""

    num_layers: int
    total_elements: int
    min_value: float
    max_value: float
    mean: float
    l2_norm: float
    max_abs: float


@dataclass(frozen=True)
class ValidationResult:
    """Structured outcome suitable for CI, logs, and aggregation gates."""

    accepted: bool
    findings: tuple[ValidationFinding, ...]
    per_layer_stats: dict[str, LayerStats]
    global_stats: GlobalStats | None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the result into plain JSON-compatible primitives."""
        return {
            "accepted": self.accepted,
            "findings": [asdict(f) for f in self.findings],
            "per_layer_stats": {
                name: asdict(stats) for name, stats in self.per_layer_stats.items()
            },
            "global_stats": (
                asdict(self.global_stats) if self.global_stats is not None else None
            ),
        }


def _normalize_dtype(dtype: np.dtype[Any]) -> str:
    return np.dtype(dtype).name


def validate_contribution(
    update: Mapping[str, np.ndarray],
    expected_schema: Mapping[str, LayerSpec],
    limits: MagnitudeLimits | None = None,
) -> ValidationResult:
    """Validate a candidate model update without mutating input arrays."""
    findings: list[ValidationFinding] = []
    per_layer_stats: dict[str, LayerStats] = {}
    effective_limits = limits or MagnitudeLimits()

    expected_names = set(expected_schema.keys())
    provided_names = set(update.keys())

    for name in sorted(expected_names - provided_names):
        findings.append(
            ValidationFinding(
                code="MISSING_PARAMETER",
                severity="error",
                layer=name,
                message=f"Expected tensor '{name}' is missing from contribution.",
            )
        )

    for name in sorted(provided_names - expected_names):
        findings.append(
            ValidationFinding(
                code="UNEXPECTED_PARAMETER",
                severity="error",
                layer=name,
                message=f"Unexpected tensor '{name}' is not in expected schema.",
            )
        )

    # Validate overlapping tensors deterministically in sorted order.
    total_elements = 0
    weighted_sum = 0.0
    sum_sq_global = 0.0
    global_min = math.inf
    global_max = -math.inf
    global_max_abs = 0.0

    for name in sorted(expected_names & provided_names):
        spec = expected_schema[name]
        raw_tensor = update[name]

        if not isinstance(raw_tensor, np.ndarray):
            findings.append(
                ValidationFinding(
                    code="INVALID_TYPE",
                    severity="error",
                    layer=name,
                    message=f"Tensor '{name}' must be a numpy.ndarray.",
                )
            )
            continue

        actual_shape = tuple(raw_tensor.shape)
        if actual_shape != spec.shape:
            findings.append(
                ValidationFinding(
                    code="SHAPE_MISMATCH",
                    severity="error",
                    layer=name,
                    message=(
                        f"Tensor '{name}' shape {actual_shape} does not match "
                        f"expected {spec.shape}."
                    ),
                )
            )
            continue

        actual_dtype = _normalize_dtype(raw_tensor.dtype)
        allowed = {_normalize_dtype(np.dtype(d)) for d in spec.allowed_dtypes}
        if actual_dtype not in allowed:
            findings.append(
                ValidationFinding(
                    code="DTYPE_MISMATCH",
                    severity="error",
                    layer=name,
                    message=(
                        f"Tensor '{name}' dtype '{actual_dtype}' not in allowed "
                        f"dtypes {sorted(allowed)}."
                    ),
                )
            )
            continue

        arr = np.asarray(raw_tensor, dtype=np.float64)
        has_nan = bool(np.isnan(arr).any())
        has_inf = bool(np.isinf(arr).any())

        if has_nan:
            findings.append(
                ValidationFinding(
                    code="NAN_VALUE",
                    severity="error",
                    layer=name,
                    message=f"Tensor '{name}' contains NaN values.",
                )
            )
        if has_inf:
            findings.append(
                ValidationFinding(
                    code="INF_VALUE",
                    severity="error",
                    layer=name,
                    message=f"Tensor '{name}' contains infinite values.",
                )
            )
        if has_nan or has_inf:
            continue

        if arr.size == 0:
            findings.append(
                ValidationFinding(
                    code="EMPTY_TENSOR",
                    severity="error",
                    layer=name,
                    message=f"Tensor '{name}' must be non-empty.",
                )
            )
            continue

        layer_min = float(np.min(arr))
        layer_max = float(np.max(arr))
        layer_mean = float(np.mean(arr))
        layer_std = float(np.std(arr))
        layer_sum_sq = float(np.sum(arr * arr))
        layer_l2 = math.sqrt(layer_sum_sq)
        layer_max_abs = float(np.max(np.abs(arr)))

        per_layer_stats[name] = LayerStats(
            layer=name,
            shape=actual_shape,
            dtype=actual_dtype,
            num_elements=int(arr.size),
            min_value=layer_min,
            max_value=layer_max,
            mean=layer_mean,
            std=layer_std,
            l2_norm=layer_l2,
            max_abs=layer_max_abs,
        )

        if (
            effective_limits.max_abs_per_layer is not None
            and layer_max_abs > effective_limits.max_abs_per_layer
        ):
            findings.append(
                ValidationFinding(
                    code="LAYER_MAX_ABS_EXCEEDED",
                    severity="error",
                    layer=name,
                    message=(
                        f"Layer '{name}' max_abs {layer_max_abs:.6g} exceeds limit "
                        f"{effective_limits.max_abs_per_layer:.6g}."
                    ),
                )
            )

        if (
            effective_limits.max_l2_per_layer is not None
            and layer_l2 > effective_limits.max_l2_per_layer
        ):
            findings.append(
                ValidationFinding(
                    code="LAYER_L2_EXCEEDED",
                    severity="error",
                    layer=name,
                    message=(
                        f"Layer '{name}' l2_norm {layer_l2:.6g} exceeds limit "
                        f"{effective_limits.max_l2_per_layer:.6g}."
                    ),
                )
            )

        total_elements += int(arr.size)
        weighted_sum += float(np.sum(arr))
        sum_sq_global += layer_sum_sq
        global_min = min(global_min, layer_min)
        global_max = max(global_max, layer_max)
        global_max_abs = max(global_max_abs, layer_max_abs)

    global_stats: GlobalStats | None = None
    if per_layer_stats and total_elements > 0:
        global_l2 = math.sqrt(sum_sq_global)
        global_stats = GlobalStats(
            num_layers=len(per_layer_stats),
            total_elements=total_elements,
            min_value=global_min,
            max_value=global_max,
            mean=weighted_sum / total_elements,
            l2_norm=global_l2,
            max_abs=global_max_abs,
        )

        if (
            effective_limits.max_abs_global is not None
            and global_max_abs > effective_limits.max_abs_global
        ):
            findings.append(
                ValidationFinding(
                    code="GLOBAL_MAX_ABS_EXCEEDED",
                    severity="error",
                    layer=None,
                    message=(
                        f"Global max_abs {global_max_abs:.6g} exceeds limit "
                        f"{effective_limits.max_abs_global:.6g}."
                    ),
                )
            )

        if (
            effective_limits.max_l2_global is not None
            and global_l2 > effective_limits.max_l2_global
        ):
            findings.append(
                ValidationFinding(
                    code="GLOBAL_L2_EXCEEDED",
                    severity="error",
                    layer=None,
                    message=(
                        f"Global l2_norm {global_l2:.6g} exceeds limit "
                        f"{effective_limits.max_l2_global:.6g}."
                    ),
                )
            )

    accepted = not any(f.severity == "error" for f in findings)
    return ValidationResult(
        accepted=accepted,
        findings=tuple(findings),
        per_layer_stats=per_layer_stats,
        global_stats=global_stats,
    )


def apply_validated_contribution(
    shared_base: Mapping[str, np.ndarray],
    update: Mapping[str, np.ndarray],
    expected_schema: Mapping[str, LayerSpec],
    limits: MagnitudeLimits | None = None,
    scale: float = 1.0,
) -> tuple[dict[str, np.ndarray], ValidationResult]:
    """Validate and apply an update without mutating `shared_base`.

    If validation fails, returns a fresh copy of `shared_base` unchanged.
    """
    result = validate_contribution(update=update, expected_schema=expected_schema, limits=limits)
    next_base = {name: np.array(tensor, copy=True) for name, tensor in shared_base.items()}

    if not result.accepted:
        return next_base, result

    for name in sorted(expected_schema.keys()):
        if name not in next_base:
            continue
        next_base[name] = next_base[name] + (update[name] * scale)

    return next_base, result