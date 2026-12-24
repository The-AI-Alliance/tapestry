# Contribution validator

This contribution adds an admission-safety check in front of the consortium
outer merge. Before a node's model update is aggregated into the shared base,
the validator confirms that the update is structurally compatible with that base
and that its values are finite and within configured magnitude limits.

**Status: Candidate** (small, tested, type-checked; ready to be reviewed for
promotion into `src/tapestry/training/consortium/`).

## Why

Today the consortium coordinator
(`src/tapestry/training/consortium/coordinator.py`) computes contribution
weights from quality scores and then hands the accepted model states straight to
the outer merge. Nothing checks that a contribution has the expected tensors,
compatible shapes and dtypes, finite values, or a plausible update size. A
malformed contribution can therefore fail inside aggregation or, worse, write
NaN or garbage into the candidate shared base.

The infrastructure requirements draft calls for exactly this boundary. See
requirement INF-6 and the "Model-Update Validation" section in
[`docs/work-groups/infrastructure-operations/infrastructure-requirements.md`](../../docs/work-groups/infrastructure-operations/infrastructure-requirements.md),
and item 5 of [TAP-011](../../docs/architecture/decisions/adr-011-central-node-infrastructure.md)
(schema validation on the coordinator's ingress). This contribution is the first
deterministic, CPU-testable slice of that list: schema and parameter coverage,
tensor shapes and dtypes, finite values, and update-magnitude thresholds.

It supports issue #26 (infrastructure requirements roadmap) and the M1
consortium epic #183. It also gives #114 (central node), #116 (evaluation
choices), and #125 (heterogeneous hardware) a common compatibility boundary for
contributions produced by different nodes and hardware.

## What it is and is not

The validator is an **admission-safety layer**. A contribution that passes is
admissible for aggregation. It is **not** proven trustworthy: these checks do
not detect adversarial model poisoning, backdoors, or subtle drift. Signed
manifests prove which member sent a contribution, not that its claims are true.
Provenance records and anomaly detection remain follow-up work.

## What it checks

Every contribution is compared against the shared-base state the node started
from. The validator keeps its own copy of that state. All checks run even after
the first failure, so one report lists every problem.

| Check | Finding code | Default |
| :---- | :----------- | :------ |
| The node sent only one contribution this round (checked by the gate) | `duplicate-node-id` | on, in the gate |
| A signed manifest comes with the contribution | `manifest-missing` | off (`member_keys` turns on all four manifest checks) |
| The sender has a key in the roster | `manifest-signer-unknown` | off |
| The signature verifies with the sender's key (not edited, not signed by someone else) | `manifest-signature-invalid` | off |
| The signed manifest matches the contribution, this round, and this round's base | `manifest-mismatch` | off |
| Declared base fingerprint matches this round's base | `base-fingerprint-mismatch` | on, `if-present` |
| A base fingerprint is declared at all | `base-fingerprint-missing` | off (`require` turns it on) |
| Every expected tensor is present | `missing-parameter` | on |
| No tensors the base does not have | `unexpected-parameter` | on |
| Every value is a `torch.Tensor` | `not-a-tensor` | on |
| Every tensor is dense and holds data (not sparse, nested, MKL-DNN, meta, or quantized) | `unsupported-tensor` | on |
| Shapes match the base | `shape-mismatch` | on |
| Tensor is on the same device as the base | `device-mismatch` | on |
| Dtypes match the base (exact, or any float for a float base) | `dtype-mismatch` | on, `exact` |
| No NaN or infinite values where the base holds a different value | `non-finite` | on |
| No finite value that overflows when cast into the base dtype | `value-overflows-base-dtype` | on |
| The update itself is measurable in float64 | `update-not-measurable` | on |
| Per-tensor update L2 norm within a limit | `layer-update-too-large` | off |
| Per-tensor update norm relative to the base tensor norm | `layer-relative-update-too-large` | off, or per group |
| Largest single-parameter change within a limit | `abs-delta-too-large` | off |
| Global update L2 norm within a limit | `global-update-too-large` | off |
| Global update norm relative to the global base norm | `global-relative-update-too-large` | off |

"Update" means `contribution - base`. Norms are computed in float64 (complex128
for complex tensors) with overflow-safe scaling, so the numbers are stable
across dtypes and devices. Statistics for every tensor and for the whole
contribution are returned even when the contribution is accepted.

## Base-checkpoint fingerprint

A structurally valid update can still be wrong if the node trained from the
wrong shared base: a node whose sync failed, or that replayed an old
checkpoint. Its deltas are relative to a base the coordinator no longer holds,
so merging them corrupts the round without tripping any of the checks above.

`fingerprint_state` computes a deterministic SHA-256 digest of a model state
(every tensor's name, dtype, shape, and raw bytes, in sorted name order). It is
independent of dict order, device, and memory layout (a conjugate view is
hashed by its values), and it covers integer buffers, bfloat16, scalars, and
non-finite values.

- The coordinator's round summary records the fingerprint of the base it
  published (`GateRoundSummary.base_fingerprint`).
- A node declares the fingerprint of the base it actually trained from.
  `FingerprintingNode` does this by wrapping its contribution in
  `FingerprintedContribution`, a frozen subclass of the core contribution
  dataclass with one extra field. The core message is untouched; promotion
  would add the field there.
- The validator compares the declaration with its reference. A mismatch is a
  `base-fingerprint-mismatch` finding carrying both digests.

`ValidationLimits.fingerprint_policy` chooses how strict to be: `if-present`
(default) checks a declaration when there is one, `require` also rejects
contributions that declare none, and `ignore` skips the check.

This is an honesty check, not a security control. A node that lies about its
fingerprint is not caught here; [signed manifests](#signed-manifests) bind the
declaration to the sender.

Two details matter for real models:

- A base can legitimately contain non-finite values, for example a registered
  causal mask filled with `-inf`. A contributed value is only flagged as
  `non-finite` where it is NaN or infinite **and** differs from the base.
  Statistics cover elements where both sides are finite.
- A tensor whose base is all zeros has no meaningful relative update, so its
  `relative_l2` is `None` and relative limits skip it. Absolute limits still
  apply.

Magnitude limits are off by default because sensible values depend on the model
and on the local training recipe. They are meant to be set from observed
per-round statistics once a consortium has a few rounds of history.

`max_layer_relative_update` can also be set per group of tensors. Pass an
ordered tuple of `(pattern, limit)` pairs:

```python
limits = ValidationLimits(
    max_layer_relative_update=0.5,
    layer_relative_update_groups=(
        ("embedding.*", 0.05),
        ("proj.*", 2.0),
    ),
)
```

Exact tensor names are checked before patterns. Patterns use case-sensitive
`fnmatch` syntax and are checked in tuple order; `*` also matches `.`, so
`*.bias` matches `proj.bias`. A matching group rule replaces the single value
for that tensor, so it can loosen as well as tighten the limit. When a group
rule rejects a tensor, the finding's `details` include `matched_pattern`. Only
the relative-update limit has group overrides for now; the other per-layer
limits remain global.

## Signed manifests

The fingerprint check trusts what a node declares. Signed manifests bind that
declaration, and the weights it comes with, to the sender's key.

A `ContributionManifest` names the sender's `node_id`, the round, the base
fingerprint, the fingerprint of the contributed tensors, and the quality score
and token count the contribution policy weights on. `sign_contribution` signs
its canonical encoding (compact JSON with sorted keys and a format tag) with the
node's Ed25519 private key. `SigningNode` does this for every contribution it
sends.

Give the gate a roster that maps each member's `node_id` to its Ed25519 public
key:

```python
coordinator = ValidatingConsortiumCoordinator(model, member_keys={"india": india_public_key, ...})
```

With a roster, a contribution is admitted only if its manifest verifies and
matches what arrived. Otherwise it gets one of the four `manifest-*` findings
in [What it checks](#what-it-checks); a `manifest-mismatch` names the field
that differs in `details["field"]`. The first three manifest checks stop at the
first failure, because a manifest that does not verify says nothing
trustworthy. The other checks still run.

A manifest signed for an earlier round is a `manifest-mismatch` on
`round_num`, so a recorded contribution cannot be replayed, even in a round
whose base has not changed. Without a roster, manifests are not checked and
nothing else changes. A standalone `ContributionValidator` takes the same
`member_keys` together with the `round_num` it checks, and `validate_state`
refuses to run with a roster, because a raw state has no manifest.

A signature proves who made a claim, not that the claim is true. A member that
trains from the wrong base and signs the correct digest is still admitted, but
the false claim now carries its signature. The roster is trusted as given, and
it is also the declared membership the quorum fraction is measured against (see
[Using it from code](#using-it-from-code)).

## Layout

```
contrib/build4me2-contribution-validator/
├── README.md
├── LICENSE
├── .custom.mk                     # help text for the make targets below
├── .targets.mk                    # make contribution-validator-{demo,tests,all}
├── run.py                         # demo: one corrupted node among three
├── contribution_validator/
│   ├── validator.py               # ContributionValidator, validate_contribution
│   ├── limits.py                  # ValidationLimits, DtypePolicy, FingerprintPolicy
│   ├── findings.py                # report / finding / statistics dataclasses
│   ├── fingerprint.py             # fingerprint_state, FingerprintedContribution, FingerprintingNode
│   ├── manifest.py                # ContributionManifest, sign_contribution, SigningNode, verify_manifest
│   ├── gate.py                    # ValidatingConsortiumCoordinator (wiring example)
│   ├── faults.py                  # fault injection helpers used by tests and demo
│   └── testing.py                 # tiny model and corpus fixtures shared by tests
└── tests/
    ├── test_validator.py
    ├── test_fingerprint.py
    └── test_manifest.py
```

Read `validator.py` first. `gate.py` shows where the check sits in a round.

## How to run it

Everything runs on CPU in a few seconds. From the repository root:

```shell
make contribution-validator-demo    # one round with a NaN injected into one node
make contribution-validator-tests   # the test suite
make contribution-validator-all     # both
```

Or without `make`:

```shell
PYTHONPATH="$PWD/src:$PWD/contrib/build4me2-contribution-validator" \
  uv run python contrib/build4me2-contribution-validator/run.py --fault nan

PYTHONPATH="$PWD/src:$PWD/contrib/build4me2-contribution-validator" \
  uv run python -m pytest contrib/build4me2-contribution-validator/tests -q
```

Expected output (values will differ slightly):

```
round 1
  accepted: ['vietnam', 'switzerland']
  rejected: ['india']
  weights:  {'vietnam': 0.5, 'switzerland': 0.5}
  vietnam      accepted  update_l2=0.5126 relative=0.0112 non_finite=0
  switzerland  accepted  update_l2=0.5142 relative=0.0113 non_finite=0
  india        REJECTED  update_l2=0.5095 relative=0.0112 non_finite=1
    - [non-finite] parameter 'embedding.weight' contains 1 NaN or infinite values
```

Other faults to try: `--fault missing`, `extra`, `shape`, `float16`, `scaled`,
and `stale-base`. Add `--dtype-policy float-compatible` to see `float16` pass,
or `--max-global-relative-update 0.5` to see `scaled` fail on magnitude.
`stale-base` is a node that keeps training from the first base it received;
it passes round 1 and is rejected from round 2 by the fingerprint check.
`--fingerprint-policy require` rejects any node that declares no fingerprint.
Add `--json` to print the full machine-readable reports, or `--summary-path
summaries.jsonl` to append each round's gate summary to a file.

## Using it from code

The validator is standalone. Build one per round from the shared-base state the
nodes started from:

```python
from contribution_validator import ContributionValidator, ValidationLimits

validator = ContributionValidator(previous_state, ValidationLimits(max_global_relative_update=0.5))
report = validator.validate(contribution)      # a SovereignContribution
if not report.accepted:
    for finding in report.findings:
        log(finding.code, finding.tensor_name, finding.details)
audit_sink.write(report.to_dict())             # JSON-serializable
```

`ValidatingConsortiumCoordinator` in `gate.py` is the wiring example. It
subclasses the existing coordinator and admits only validated contributions to
the contribution policy and outer merge. Rejected nodes appear in
`ConsortiumRoundResult.rejected_nodes` together with policy rejections, and
`last_summary` keeps the two apart along with every per-node report for the
round just run.

The gate also takes a quorum. It counts the nodes that end up with weight, not
the nodes that pass validation: the policy's `quality_floor` can still drop a
node afterwards, and `max_node_weight` is renormalised over whatever remains, so
a validation-only count would let a few survivors carry the round.

Three terms set the effective quorum, and the round proceeds only when at least
that many nodes receive weight:

- `min_admitted_nodes` (default 1) — the absolute floor.
- `min_admitted_fraction` — `ceil(fraction × len(member_keys))`. It is measured
  against the declared membership, so members who do not submit still count in
  the denominator, and it requires a `member_keys` roster.
- the floor implied by `max_node_weight` — a cap of 34% needs at least three
  nodes, because weights sum to one and two nodes always split 50/50.

A fraction without a roster, a fraction outside `(0, 1]`, and a roster too small
to satisfy the cap all raise when the coordinator is built. When the quorum is
not met the round leaves the base untouched, `quorum_met=False`, and the summary
records the membership, the weighted nodes, every quorum term, and the policy
settings, so a skipped round can be explained from the file alone.

Each `node_id` may send one contribution per round. When several arrive under
the same id, none of them is admitted or counted toward the quorum, because the
gate cannot tell which one the node meant. The summary keeps one report for
that id, for the first copy that counts, led by a `duplicate-node-id` finding
with the number of copies that count.

With `member_keys`, a copy that carries no manifest signed for this round
(unsigned, signed with another key, or replayed from an earlier round) does not
count when the node also sent one that does. Anyone could have sent such a
copy, so it must not get the member rejected. It is dropped without a report of
its own and is not in that count. Two copies the member signed for this round
are still both rejected.

Only the latest summary is kept in memory. Pass `summary_path` and the gate
appends every round's summary to that file as one line of JSON (JSON Lines), so
the full record lives on disk however long the run is, and
`read_round_summaries(path)` loads it back, oldest round first. The line is
written before the outer merge: if the write fails, the round stops before the
shared base changes, so no merged round goes unrecorded, and `last_summary`
still holds the decision. A summary records what the gate decided about the
contributions, not that the merge itself succeeded.

If the validator is promoted, the same logic is a few lines inside
`ConsortiumCoordinator.run_round` and `gate.py` goes away.

## Guarantees the tests cover

- A well-formed contribution from a real node cycle is accepted with full statistics.
- Missing, unexpected, wrongly shaped, wrongly typed, non-tensor, NaN, and infinite
  contributions are each rejected with the right finding and evidence.
- Sparse, nested, MKL-DNN, meta, and quantized tensors are rejected as
  `unsupported-tensor` instead of raising, in a contribution, under a valid
  signature, and in the gate, where the other nodes still merge. A shared base
  made of them is refused when the validator is built. A float8 contribution
  is measured against a float32 base, and a complex conjugate view under a
  valid signature is rejected without raising.
- The dtype policy distinguishes `exact` from `float-compatible`, integer
  buffers must always match exactly, and a float32 value that would overflow a
  float16 base is rejected under the relaxed policy.
- A base with a `-inf` mask buffer accepts matching contributions, still catches
  a new NaN, and the gated coordinator matches the plain one on such a model.
- Zero-initialised base tensors do not turn relative limits into rejections.
- Complex tensors are checked for NaN in either component.
- Huge finite updates measure correctly; an update that overflows float64 is a
  finding, and the report still serializes to strict JSON (no NaN or Infinity).
- Per-layer and global magnitude limits reject oversized updates and pass
  ordinary ones. Group rules for the relative limit match exact names before
  patterns, apply the first matching pattern, fall back to the single value,
  and record the matched pattern in the finding; malformed rules are refused.
- Validation never mutates the reference state or the contribution, and the
  validator's reference is a private copy.
- Reports are deterministic.
- In the gated coordinator, a corrupted node is rejected, the shared base stays
  finite, validation rejections are recorded separately from policy rejections,
  the quorum blocks a lone survivor, and when every node is rejected the shared
  base does not change. Several contributions under one `node_id` are all
  rejected and never count twice toward the quorum.
- The quorum counts nodes that receive weight, not validation survivors, so a
  round that meets it at validation and falls short after the quality floor is
  skipped. The cap floor dominates a 50% share of four members at a 34% cap, a
  configured cap adds an implicit floor even with no roster or fraction, and
  equal weighting gets the same floor.
- A fraction without `member_keys`, a fraction outside `(0, 1]`, and a roster
  too small for the cap all raise when the coordinator is built.
- Each summary line records the membership, the weighted nodes, the quorum
  terms, and the policy settings, and round-trips through strict JSON.
- With well-formed contributions the gated coordinator matches the plain one exactly.
- The gate keeps only the latest summary in memory, appends every round to the
  summary file as strict JSON that reads back in order, and when that write
  fails it stops the round before the shared base changes.
- Fingerprints are deterministic across dict order, clones, and non-contiguous
  layouts, and change with any single value, name, dtype, or shape.
- A matching declared fingerprint passes, a mismatch is rejected with both
  digests, the policy controls undeclared fingerprints, and the check runs
  alongside the others. In the gate, a node that trains from a stale base is
  accepted in round 1 and rejected from round 2, and the summary records each
  round's base fingerprint.
- With a roster, a member's signed contribution is accepted. An unsigned
  contribution, an unknown sender, an impersonated or edited manifest, weights
  or a quality score changed after signing, and a manifest replayed in a later
  round are each rejected with their own finding, without raising on a
  manifest that cannot be encoded. In the gate, an impersonator is rejected and
  recorded in the summary while the other members merge. An unsigned, forged,
  or replayed copy sent under a member's id, before or after the member's own,
  does not get the member rejected, and two copies the member signed for the
  round are both rejected.

## Limitations and follow-ups

- The fingerprint is a self-declaration. Signed manifests make it
  attributable to the member that signed it, but a member that misreports its
  base is still not caught. The validator trusts that the reference state is
  what it claims to be.
- The roster of member keys is fixed for the coordinator's life and trusted as
  given. Distributing, rotating, and revoking keys belongs with the central node
  work (#114), and carrying manifests between nodes with the message protocol
  (#126, #282).
- The signed bytes are Python's JSON encoding with sorted keys. A node written
  in another language would have to reproduce them exactly; a standard
  canonical form belongs with the message protocol (#282).
- No adversarial detection. Magnitude limits catch gross faults, not crafted updates.
- Only `max_layer_relative_update` can be set per group of tensors.
  `max_layer_update_norm` and `max_abs_delta` still apply one value to every
  tensor.
- Integer and boolean tensors (for example batch-norm counters) get the same
  coverage, shape, dtype, and magnitude treatment as floats; their statistics
  are computed after casting to float64.
- The device check is exercised in the CPU-only test suite with a real CPU
  tensor that reports a different device, not with an actual second device.
  The existing outer merge does no device moves of its own, so a mismatch
  would otherwise fail inside aggregation.
- The cap is honoured to floating-point tolerance. At exactly the cap floor the
  policy's final rescale can put a weight one ulp over the cap, which is why
  weight assertions use a tolerance. The core `ContributionPolicy` still returns
  over-cap weights when it cannot honour the cap, and ignores the cap under
  `weighting="equal"`; the gate's floor stops such a round from starting, but
  direct callers of the policy are unaffected.
- Membership is a roster of signing keys, so a member is a node with an Ed25519
  key. A member operating several nodes counts each node separately.
- Without `summary_path` the gate keeps no history: each round's summary
  replaces the previous one. The file is plain JSON Lines with no rotation or
  locking, so one file should belong to one coordinator.
