# Consortium Model Update Admission

| Field       | Value             |
| :---------- | :---------------- |
| Status      | Draft             |
| Confidence  | Medium (3/5)      |
| Created     | December 03, 2026 |
| Last Update | December 15, 2026 |

Before a newly onboarded sovereign node's update can influence the Shared Base, the coordinator should be able to establish who submitted it, whether it is eligible for the current round, what influence policy permits, and how an authorized reviewer can reconstruct the outcome. The proposed checks below cover receipt through aggregation and the decision to advance the Shared Base for a round.

## Scope and Assumptions

The initial experiments involved pairs of organizations with an established collaboration. The next stage adds sovereign nodes for which that prior relationship cannot be assumed. TAP-002 describes a small consortium of trusted members. For this boundary, the working assumption is that membership grants explicitly scoped participation and that an authorized node can submit a mistaken update or become compromised. The consortium is assumed to govern membership and weighting policy, while the coordinator applies those decisions. See also this [discussion](https://github.com/The-AI-Alliance/tapestry/discussions/327), [TAP-002](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/architecture/decisions/adr-002-consortium-training.md#context), and the _Proposed initial build-out_ section of [TAP-011](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/architecture/decisions/adr-011-central-node-infrastructure.md#proposed-initial-build-out)

The assets in scope are Shared Base integrity and availability, each member's authorized influence, and the integrity and confidentiality of decision evidence. The main boundaries are the node-to-coordinator ingress, the handoff from validation to weighting and merge, and the transition from a merge candidate to an advanced Shared Base. The first review covers configuration mistakes, unauthorized submissions, and misleading or harmful updates from authorized nodes. Coordinator compromise, collusion, update confidentiality and leakage, and downstream release safety need separate treatment. [Security & Privacy scope](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/work-groups/security-privacy/README.md#scope)

## Candidate Requirements

| ID | Risk | Proposed Requirement | Evidence to Collect |
| :--- | :--- | :--- | :--- |
| UA-1 | Unauthorized or stale update | Authenticate ingress, authorize the member for the specific run and round, and verify that the signed statement binds the member, expected base and exact contribution. Define duplicate delivery, retry and cross-run reuse semantics. A signature makes a claim attributable to a key. Evidence of how the training was performed would require a separate control. | On the chosen coordinator path, show that only an eligible member's matching update reaches weighting. Cover revoked membership, round and artifact mismatches, retry after restart and duplicate delivery. |
| UA-2 | Invalid or oversized update | Apply input size and resource limits before expensive processing. Before weighting, check the update against the permitted representation and expected base, including coverage, shape, `dtype`, finite values and any agreed numeric limits. | Record acceptance of a compatible fixture and rejection of incompatible or over-budget fixtures. Verify rejection leaves the Shared Base unchanged and produces a reason. |
| UA-3 | Influence outside governed policy | Define who may produce or approve quality evidence, how it binds to the evaluated artifact and evaluation policy, and which values are admissible. Apply the agreed influence limit to the final eligible set. If quorum or the limit is infeasible, hold the round unless an explicit consortium-approved fallback applies. | Use deterministic fixtures to check eligibility and final weights across weighting modes, after filtering, and with too few eligible members. Verify the outcome and reason for any authorized fallback. |
| UA-4 | Harmful but structurally valid update | Define the evaluation and hold conditions for advancing the Shared Base, including what happens when required evaluation is unavailable. Structural checks and signed provenance address different claims from model behavior. | Demonstrate with benign evaluation fixtures that a failed or unavailable required evaluation preserves the previous authoritative base. Document the evaluated properties and remaining behavioral risks. |
| UA-5 | Missing or misleading decision evidence | Correlate the submission, identity and policy versions, validation and eligibility outcomes, applied weights, merge outcome and resulting base identifier. Limit access and retention to the governance-approved evidence fields. Define behavior when required records cannot be written. | Have an authorized reviewer reconstruct one completed round and one held or failed round. Verify evidence integrity and access restrictions, and distinguish an admitted contribution from a successful merge. |

## Evidence at the Reviewed Revision

The verification below describes checked-in test coverage identified by source inspection. Operational evidence for the sovereign-node admission path remains open.

> [!NOTE]
> The following repository observations are based on the state of the project's `main` branch as of December 15, 2026.

| Area | Implementation and Design Evidence | Verification Boundary | See Also... |
| :--- | :--- | :---  | :--- |
| Ingress and provenance | TAP-011 proposes mutually authenticated member ingress. The contributed validator can verify member signatures when given a roster. The manifest identifies the node and round and binds claimed base, contribution fingerprint, score and token count. | Checked-in tests cover signed acceptance, absent or unregistered signatures, artifact mismatch and later-round replay. The operational member roster, key lifecycle and ingress-to-validator integration remain to be verified. | [TAP-011](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/architecture/decisions/adr-011-central-node-infrastructure.md#proposed-initial-build-out), [`ContributionManifest`](https://github.com/The-AI-Alliance/tapestry/blob/main/contrib/build4me2-contribution-validator/contribution_validator/manifest.py), [`ContributionManifest` tests](https://github.com/The-AI-Alliance/tapestry/blob/main/contrib/build4me2-contribution-validator/tests/test_manifest.py) |
| Validation and weighting | The contributed coordinator validates before weighting. Its admission quorum is checked before the quality floor is applied. The core coordinator's in-process round path passes node scores directly to the weighting policy. The policy applies a floor and offers equal and quality weighting. | The core policy tests explicitly qualify cap checks by feasibility. The admission quorum and final eligible set need separate checks, and the intended integration path needs confirmation. | [`ValidatingConsortiumCoordinator`](https://github.com/The-AI-Alliance/tapestry/blob/main/contrib/build4me2-contribution-validator/contribution_validator/gate.py), [`ConsortiumCoordinator`](https://github.com/The-AI-Alliance/tapestry/blob/main/src/tapestry/training/consortium/coordinator.py) · [`ContributionPolicy`](https://github.com/The-AI-Alliance/tapestry/blob/main/src/tapestry/training/consortium/policy.py), and [`ContributionPolicy` tests](https://github.com/The-AI-Alliance/tapestry/blob/main/src/tests/tapestry/training/consortium/test_policy.py) |
| Decision evidence | The contributed coordinator can append a JSON Lines validation summary before merge. TAP-011 describes an oversight sink for aggregation decisions, weights and evaluation outcomes. | The local summary records the gate decision. A post-merge outcome and a deployment-level evidence chain still need to be demonstrated. | Comments for [`ValidatingConsortiumCoordinator`](https://github.com/The-AI-Alliance/tapestry/blob/main/contrib/build4me2-contribution-validator/contribution_validator/gate.py), [TAP-011](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/architecture/decisions/adr-011-central-node-infrastructure.md#proposed-initial-build-out) |

The signed-manifest and validation-summary work were already implemented for issues [#273](https://github.com/The-AI-Alliance/tapestry/issues/273) and [#276](https://github.com/The-AI-Alliance/tapestry/issues/276). The admission requirements build on those mechanisms and the project's [infrastructure requirements](https://github.com/The-AI-Alliance/tapestry/blob/main/docs/work-groups/infrastructure-operations/infrastructure-requirements.md).

## Worked Example

A newly onboarded member is authorized for a particular run. The coordinator checks the contribution against the current round, expected base, approved member roster and configured validation limits. It applies the agreed quality policy to each eligible contribution. If the final eligible set can satisfy the approved policy, it records the resulting weights and proceeds to merge, subject to the agreed evaluation and advancement checks. If the final eligible set cannot satisfy policy, the proposed default is to hold the round, retain the previous authoritative base and record the reason.

For the first integration review, exercise both outcomes through the same selected ingress and coordinator configuration. Evidence should associate the member and update with the round decision and show whether the Shared Base advanced. A validation summary alone establishes the gate outcome.

## Decisions for Review

1. **Membership and ingress.** Which path will the first sovereign nodes use? Who approves membership and manages key changes, and how is roster state bound to a run?
2. **Quality and influence.** Which evaluator can authorize a score? What is the final eligible quorum, and who can approve a fallback when the limits cannot be met?
3. **Evaluation and oversight.** Which checks gate advancement, who owns each control, and who can accept residual risk? Which evidence fields can be retained and who can read them?

For another boundary, reuse the same record structure: identify the asset, actor and trust assumption, then pair the proposed requirement with an acceptance criterion, implementation reference, verification result, operational evidence and residual-risk decision.

## Research References

* [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final) supports treating authentication and authorization as explicit decisions across organizational boundaries.
* [NIST AI 100-2 E2025](https://csrc.nist.gov/pubs/ai/100/2/e2025/final) provides terminology for reasoning about harmful training contributions and the limits of a specified threat model. Tapestry's architecture and governance determine the applicable requirements.
