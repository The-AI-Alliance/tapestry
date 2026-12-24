"""Example wiring: a coordinator that validates contributions before merging.

This subclass shows where the validator would sit in
``tapestry.training.consortium.coordinator.ConsortiumCoordinator.run_round``.
It repeats the small amount of round bookkeeping from the parent so that the
core package stays untouched while the contract is reviewed. If the validator
is promoted, the same checks become a few lines inside ``run_round`` and this
module goes away.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from torch import nn

from tapestry.training.consortium import (
    ConsortiumCoordinator,
    ConsortiumRoundResult,
    ContributionPolicy,
    OuterMerge,
    SovereignContribution,
    SovereignTrainingNode,
)

from .findings import ContributionValidationReport, FindingCode, ValidationFinding
from .limits import ValidationLimits
from .manifest import member_key_roster
from .validator import ContributionValidator

# A copy with any of these findings carries no manifest its sender signed for
# this round, so anyone may have sent it: a forger, or a replay of an old one.
_NOT_SIGNED_FOR_THIS_ROUND = frozenset(
    {
        FindingCode.MANIFEST_MISSING,
        FindingCode.MANIFEST_SIGNER_UNKNOWN,
        FindingCode.MANIFEST_SIGNATURE_INVALID,
        FindingCode.MANIFEST_MISMATCH,
    }
)


class QuorumTermName(str, Enum):
    """Stable identifiers for the terms that can set the admission quorum."""

    MIN_ADMITTED_NODES = "min_admitted_nodes"
    MIN_ADMITTED_FRACTION = "min_admitted_fraction"
    MAX_NODE_WEIGHT = "max_node_weight"


@dataclass(frozen=True)
class QuorumTerm:
    """One term of the effective admission quorum."""

    name: QuorumTermName
    required: int
    met: bool


def cap_floor(max_node_weight: float) -> int:
    """Return the smallest number of nodes that can honour ``max_node_weight``.

    Contribution weights sum to one, so with ``n`` nodes the flattest possible
    split still gives some node ``1/n``. The cap is reachable only when
    ``1/n <= max_node_weight``. Step down from ``ceil(1 / max_node_weight)``
    because the reciprocal can round upward: ``1 / (1/49)`` is
    ``49.00000000000001``, whose ceiling is 50, while 49 nodes sit exactly on the
    boundary.
    """
    nodes = max(1, math.ceil(1.0 / max_node_weight))
    # Step down: ceil(1 / max_node_weight) can overshoot on floating point.
    while nodes > 1 and 1.0 / (nodes - 1) <= max_node_weight:
        nodes -= 1
    return nodes


@dataclass(frozen=True)
class GateRoundSummary:  # pylint: disable=too-many-instance-attributes
    """What the validation gate decided in one round.

    ``ConsortiumRoundResult.rejected_nodes`` mixes nodes rejected here with
    nodes rejected by the contribution policy. This summary keeps the two
    apart, and records when a round was skipped because too few nodes received
    weight to honour the quorum or the policy's anti-capture cap.

    ``admitted_nodes`` is the validation result. ``weighted_nodes`` is the set
    the policy weighted, before the quorum decides whether the round proceeds;
    a skipped round therefore records what it would have merged with
    ``quorum_met=False`` and the unmet ``quorum_terms`` explaining why. Every
    round also records the declared membership it was judged against and the
    policy settings, so a skipped round can be explained from the file alone.
    """

    round_num: int
    base_fingerprint: str
    validation_rejected_nodes: list[str]
    admitted_nodes: list[str]
    weighted_nodes: list[str]
    members: list[str] | None
    effective_quorum: int
    quorum_terms: tuple[QuorumTerm, ...]
    quorum_met: bool
    min_admitted_nodes: int
    min_admitted_fraction: float | None
    contribution_policy: dict[str, Any]
    reports: dict[str, ContributionValidationReport]

    def to_dict(self) -> dict[str, Any]:
        """Return a strict-JSON-serializable representation of the summary."""
        return {
            "round_num": self.round_num,
            "base_fingerprint": self.base_fingerprint,
            "validation_rejected_nodes": list(self.validation_rejected_nodes),
            "admitted_nodes": list(self.admitted_nodes),
            "weighted_nodes": list(self.weighted_nodes),
            "members": list(self.members) if self.members is not None else None,
            "effective_quorum": self.effective_quorum,
            "quorum_terms": [
                {"name": term.name.value, "required": term.required, "met": term.met} for term in self.quorum_terms
            ],
            "quorum_met": self.quorum_met,
            "min_admitted_nodes": self.min_admitted_nodes,
            "min_admitted_fraction": self.min_admitted_fraction,
            "contribution_policy": dict(self.contribution_policy),
            "reports": {node_id: report.to_dict() for node_id, report in self.reports.items()},
        }


def read_round_summaries(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """Load the summaries a gate appended to ``path``, oldest round first."""
    with Path(path).open(encoding="utf-8") as summary_file:
        return [json.loads(line) for line in summary_file if line.strip()]


class ValidatingConsortiumCoordinator(ConsortiumCoordinator):
    """Coordinator that admits only validated contributions to the outer merge.

    Nodes whose contribution fails validation never reach the contribution
    policy or the merge. They appear in ``ConsortiumRoundResult.rejected_nodes``
    alongside policy rejections; ``last_summary`` tells the two apart and keeps
    every per-node report for the round just run.

    The admission quorum counts the nodes that end up with weight, not the
    nodes that pass validation: the policy's quality floor can still drop a
    node, and ``max_node_weight`` is renormalized over the survivors, so a
    validation-only count would let a few nodes carry the round. Three terms
    set the effective quorum: ``min_admitted_nodes``, ``min_admitted_fraction``
    of the declared membership in ``member_keys``, and the floor implied by
    ``max_node_weight`` (a 34% cap needs at least three nodes). When fewer nodes
    than the effective quorum get weight, the round does not touch the shared
    base.

    Only the latest summary is kept in memory. When ``summary_path`` is given,
    every round's summary is appended to that file as one line of JSON before
    the outer merge, so the full record lives on disk and can be loaded with
    ``read_round_summaries``. If the write fails, the round stops before the
    shared base changes, so no merged round goes unrecorded.

    ``member_keys`` maps each member's ``node_id`` to its Ed25519 public key.
    When it is given, a contribution is admitted only with a manifest its
    sender signed for the current round; see
    :mod:`contribution_validator.manifest`. It is also the declared membership
    the fraction is measured against: those who do not submit still count in the
    denominator. ``min_admitted_fraction`` therefore requires ``member_keys``.

    Each ``node_id`` may send one contribution per round. When several arrive
    under the same id, none of them is admitted: the gate cannot tell which
    one the node meant, and counting each would let one node meet the quorum
    alone. The summary keeps one report per id, for the first copy that
    counts, with a ``duplicate-node-id`` finding. With ``member_keys``, a copy
    without a manifest signed for this round is not counted when another copy
    has one, so a sender without the node's key cannot get it rejected.
    """

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        base_model: nn.Module,
        contribution_policy: ContributionPolicy | None = None,
        outer_merge: OuterMerge | None = None,
        limits: ValidationLimits | None = None,
        min_admitted_nodes: int = 1,
        summary_path: str | os.PathLike[str] | None = None,
        member_keys: Mapping[str, Ed25519PublicKey] | None = None,
        min_admitted_fraction: float | None = None,
    ) -> None:
        super().__init__(base_model, contribution_policy, outer_merge)
        if min_admitted_nodes < 1:
            raise ValueError("min_admitted_nodes must be at least 1")
        if min_admitted_fraction is not None and not 0.0 < min_admitted_fraction <= 1.0:
            raise ValueError("min_admitted_fraction must be in (0, 1]")
        self.limits = limits or ValidationLimits()
        self.min_admitted_nodes = min_admitted_nodes
        self.min_admitted_fraction = min_admitted_fraction
        self.summary_path = Path(summary_path) if summary_path is not None else None
        self.last_summary: GateRoundSummary | None = None
        self.member_keys = member_key_roster(member_keys) if member_keys is not None else None
        if min_admitted_fraction is not None and self.member_keys is None:
            raise ValueError("min_admitted_fraction requires member_keys, the declared membership")
        if self.member_keys is not None:
            required = cap_floor(self.contribution_policy.max_node_weight)
            if required > len(self.member_keys):
                raise ValueError(
                    f"member_keys must number at least {required} to honour "
                    f"max_node_weight={self.contribution_policy.max_node_weight}"
                )
            if self.min_admitted_nodes > len(self.member_keys):
                raise ValueError(
                    f"min_admitted_nodes ({self.min_admitted_nodes}) must be <="
                    f"len(member_keys) ({len(self.member_keys)})"
                )

    def _record(self, summary: GateRoundSummary) -> None:
        """Keep the summary as ``last_summary`` and append it to ``summary_path``, if set.

        JSON Lines lets each round append one line instead of rewriting the
        whole file. The summary records what the gate decided; it is written
        before the outer merge, so it does not assert that the merge succeeded.
        """
        self.last_summary = summary
        if self.summary_path is not None:
            with self.summary_path.open("a", encoding="utf-8") as summary_file:
                summary_file.write(json.dumps(summary.to_dict()) + "\n")

    def _quorum_terms(self, weighted_count: int) -> tuple[QuorumTerm, ...]:
        """Return every quorum term that applies to this round."""
        terms = [
            QuorumTerm(
                QuorumTermName.MIN_ADMITTED_NODES,
                self.min_admitted_nodes,
                weighted_count >= self.min_admitted_nodes,
            )
        ]
        if self.min_admitted_fraction is not None:
            member_count = len(self.member_keys or {})
            required = math.ceil(round(self.min_admitted_fraction * member_count, 9))
            terms.append(QuorumTerm(QuorumTermName.MIN_ADMITTED_FRACTION, required, weighted_count >= required))
        cap = cap_floor(self.contribution_policy.max_node_weight)
        terms.append(QuorumTerm(QuorumTermName.MAX_NODE_WEIGHT, cap, weighted_count >= cap))
        return tuple(terms)

    def run_round(  # pylint: disable=too-many-locals
        self, nodes: Sequence[SovereignTrainingNode]
    ) -> ConsortiumRoundResult:
        """Run one consortium cycle, validating each contribution before merge."""
        previous_state = self.shared_base_state
        validator = ContributionValidator(
            previous_state, self.limits, member_keys=self.member_keys, round_num=self._round + 1
        )
        self._round += 1

        cycle_results = [node.run_sovereign_cycle(self._round, previous_state) for node in nodes]
        for result in cycle_results:
            self.sovereign_artifacts[result.artifact.node_id] = result.artifact

        contributions = [result.contribution for result in cycle_results]
        reports, admitted = _admit_one_per_node(validator, contributions)

        weights = self.contribution_policy.weights(
            {contribution.node_id: contribution.quality_score for contribution in admitted}
        )
        weighted_nodes = list(weights)
        quorum_terms = self._quorum_terms(len(weighted_nodes))
        effective_quorum = max(term.required for term in quorum_terms)
        quorum_met = len(weighted_nodes) >= effective_quorum

        self._record(
            GateRoundSummary(
                round_num=self._round,
                base_fingerprint=validator.reference_fingerprint,
                validation_rejected_nodes=[node_id for node_id, report in reports.items() if not report.accepted],
                admitted_nodes=[contribution.node_id for contribution in admitted],
                weighted_nodes=weighted_nodes,
                members=sorted(self.member_keys) if self.member_keys is not None else None,
                effective_quorum=effective_quorum,
                quorum_terms=quorum_terms,
                quorum_met=quorum_met,
                min_admitted_nodes=self.min_admitted_nodes,
                min_admitted_fraction=self.min_admitted_fraction,
                contribution_policy={
                    "weighting": self.contribution_policy.weighting.value,
                    "quality_floor": self.contribution_policy.quality_floor,
                    "max_node_weight": self.contribution_policy.max_node_weight,
                },
                reports=reports,
            )
        )

        applied_weights = weights if quorum_met else {}
        if applied_weights:
            local_states_by_node = {contribution.node_id: contribution.local_model_state for contribution in admitted}
            integrated_state = self.outer_merge.merge(previous_state, local_states_by_node, applied_weights)
            self.base_model.load_state_dict(integrated_state)

        rejected = [
            contribution.node_id for contribution in contributions if contribution.node_id not in applied_weights
        ]

        return ConsortiumRoundResult(
            round_num=self._round,
            previous_base_state=previous_state,
            shared_base_state=self.shared_base_state,
            accepted_nodes=list(applied_weights),
            rejected_nodes=rejected,
            contribution_weights=applied_weights,
            outer_merge_strategy=self.outer_merge.strategy.value,
        )


def _admit_one_per_node(
    validator: ContributionValidator, contributions: Sequence[SovereignContribution]
) -> tuple[dict[str, ContributionValidationReport], list[SovereignContribution]]:
    """Return one report per node and the contributions admitted, at most one per node.

    With ``member_keys``, a copy without a manifest signed for this round does
    not count as the node's when another copy has one. Without ``member_keys``
    no copy can be told apart and every copy counts. When more than one copy
    counts, none is admitted.
    """
    copies: dict[str, list[tuple[SovereignContribution, ContributionValidationReport]]] = {}
    for contribution in contributions:
        copies.setdefault(contribution.node_id, []).append((contribution, validator.validate(contribution)))

    reports: dict[str, ContributionValidationReport] = {}
    admitted: list[SovereignContribution] = []
    for node_id, node_copies in copies.items():
        attributable = [copy for copy in node_copies if _NOT_SIGNED_FOR_THIS_ROUND.isdisjoint(copy[1].finding_codes)]
        counted = attributable or node_copies
        contribution, report = counted[0]
        if len(counted) > 1:
            duplicate = ValidationFinding(
                code=FindingCode.DUPLICATE_NODE_ID,
                message=f"node {node_id!r} sent {len(counted)} contributions this round; none is admitted",
                details={"node_id": node_id, "count": len(counted)},
            )
            report = replace(report, accepted=False, findings=(duplicate, *report.findings))
        reports[node_id] = report
        if report.accepted:
            admitted.append(contribution)
    return reports, admitted
