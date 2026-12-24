"""Governed contribution policies for consortium training."""

from __future__ import annotations

import math
from enum import Enum


class ContributionWeighting(str, Enum):
    """Supported contribution weighting policies."""

    QUALITY = "quality"
    EQUAL = "equal"


def _is_finite(value: float) -> bool:
    """Return whether ``value`` is neither NaN nor infinite.

    Unlike ``math.isfinite`` alone, this also accepts an ``int`` too large for a
    float, which is a finite number that the policy handled before this check.
    """
    try:
        return math.isfinite(value)
    except OverflowError:
        return True


class ContributionPolicy:  # pylint: disable=too-few-public-methods
    """Compute governed integration weights from contribution quality scores.

    The default ``quality`` policy is intentionally simple: reject contributions
    below a quality floor, then normalize quality scores while capping any one
    node's influence. The cap is an anti-capture control, not an optimizer trick.

    Nodes report their own quality scores, so a score that is not a finite
    number (NaN or infinite) is rejected like a score below the floor. Without
    this, one such score would turn every weight into NaN or zero, and with
    them the shared base.

    The ``equal`` policy supports comparisons where everyone who passes the
    quality floor receives equal influence, independent of quality score
    magnitude.
    """

    def __init__(
        self,
        quality_floor: float = 0.0,
        max_node_weight: float = 1.0,
        weighting: ContributionWeighting | str = ContributionWeighting.QUALITY,
    ) -> None:
        if not _is_finite(quality_floor) or quality_floor < 0.0:
            raise ValueError("quality_floor must be a finite, non-negative number")
        if not 0.0 < max_node_weight <= 1.0:
            raise ValueError("max_node_weight must be in (0, 1]")
        self.quality_floor: float = quality_floor
        self.max_node_weight: float = max_node_weight
        self.weighting: ContributionWeighting = ContributionWeighting(weighting)

    def weights(self, quality_scores: dict[str, float]) -> dict[str, float]:
        """Return normalized contribution weights for accepted nodes."""
        accepted = {
            node_id: score
            for node_id, score in quality_scores.items()
            if _is_finite(score) and score >= self.quality_floor
        }
        if not accepted:
            return {}

        if self.weighting is ContributionWeighting.EQUAL:
            equal_weight = 1.0 / len(accepted)
            return {node_id: equal_weight for node_id in accepted}

        weights = self._normalize(accepted)
        capped: dict[str, float] = {}
        remaining = dict(weights)
        remaining_mass = 1.0

        while remaining:
            over_cap = {
                node_id: weight
                for node_id, weight in remaining.items()
                if weight * remaining_mass > self.max_node_weight
            }
            if not over_cap:
                for node_id, weight in remaining.items():
                    capped[node_id] = weight * remaining_mass
                break

            for node_id in over_cap:
                capped[node_id] = self.max_node_weight
                remaining_mass -= self.max_node_weight
                _ = remaining.pop(node_id)

            if not remaining:
                break
            remaining = self._normalize(remaining)

        # Floating point and repeated capping can leave tiny residue.
        total = sum(capped.values())
        if total > 0:
            capped = {node_id: weight / total for node_id, weight in capped.items()}
        return capped

    def __eq__(self, other):
        if isinstance(other, ContributionPolicy):
            return (
                self.quality_floor == other.quality_floor
                and self.max_node_weight == other.max_node_weight
                and self.weighting == other.weighting
            )
        return False

    @staticmethod
    def _normalize(scores: dict[str, float]) -> dict[str, float]:
        total = sum(scores.values())
        if total == math.inf:
            # Finite scores near the float maximum can overflow the sum. Dividing by
            # the largest score first keeps their ratios; other inputs are unchanged.
            largest = max(scores.values())
            scores = {node_id: score / largest for node_id, score in scores.items()}
            total = sum(scores.values())
        if total == 0.0:
            equal = 1.0 / len(scores)
            return {node_id: equal for node_id in scores}
        return {node_id: score / total for node_id, score in scores.items()}
