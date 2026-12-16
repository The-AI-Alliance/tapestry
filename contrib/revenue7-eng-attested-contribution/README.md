# Attested Contribution

A runnable example for the minimum proposed under the attestation question in
[`infrastructure-requirements.md`](../../docs/work-groups/infrastructure-operations/infrastructure-requirements.md#open-decisions)
and for SR-1 in the [PRD](../../docs/strategic-plan/PRD.md): a TPM 2.0 ([_Trusted Platform Module_](https://www.systutorials.com/understanding-tpm-2-0-and-platform-configuration-registers-pcrs/)) quote
with a verifier-supplied nonce, an event log that anyone can replay against
published reference values, and a model-update manifest bound to the quote.

**Status: Speculative** (runnable and tested, but the event log format is
simplified and the open decision it illustrates is still open).

## Why

[`build4me2-contribution-validator`](../build4me2-contribution-validator/README.md)
checks that a contribution is well formed and that its manifest was signed by a
known member. It lists provenance records as follow-up work. The member's
signature says **who** made the claim. This example adds **on which enrolled
machine, and in which measured state**, the manifest was presented.

## What it checks

`verify_evidence` takes the evidence a node sent, plus what the verifier
already holds: the node's enrollment, the reference values, the nonce and the
manifest. It stops at the first failure.

| Check | Finding code |
| :---- | :----------- |
| The evidence is from the node being checked | `node-mismatch` |
| The quote and signature are structures this example supports | `malformed-evidence` |
| The enrolled attestation key signed the quote | `signature-invalid` |
| The quote covers this nonce and this manifest | `binding-mismatch` |
| The quote covers exactly the PCRs (_Platform Configuration Registers_) the reference needs | `pcr-selection-mismatch` |
| The event log replays to the quoted PCR values | `event-log-mismatch` |
| The log matches the published reference values | `reference-mismatch` |

A problem in the verifier's own inputs (a short nonce, empty reference values,
an enrolled key that is not an attestation key) raises an exception instead,
because it says nothing about the node.

### One field for two values

A quote has a single caller-supplied field, and both the nonce and the manifest
hash need it. The example puts one hash there:

```
SHA-256("tapestry-attested-manifest/1" || SHA-256(nonce) || SHA-256(manifest))
```

The manifest is treated as opaque bytes, so the canonical encoding from the
contribution validator (`ContributionManifest.to_bytes()`) can be passed as is.

## How to run it

It needs only the project environment: no TPM, no network, under a second. From
the repository root:

```shell
make attested-contribution-demo    # verify recorded evidence, show the rejections
make attested-contribution-tests   # the test suite
make attested-contribution-all     # both
```

Expected output of the demo:

```
accepted  approved configuration, this nonce, this manifest
REJECTED  same evidence, presented for another round
          [binding-mismatch] quote does not cover this nonce and this manifest
REJECTED  same evidence, manifest edited afterwards
          [binding-mismatch] quote does not cover this nonce and this manifest
REJECTED  node booted with an open egress policy
          [reference-mismatch] PCR 14, event 0: expected 'egress policy' e1e3ae8fd49a8ef6, measured 393c18f6fe420cb2
REJECTED  that node, sending the approved event log
          [event-log-mismatch] event log does not replay to the quoted PCR values
REJECTED  node leaves the egress policy out of the quote
          [pcr-selection-mismatch] quote covers PCRs [0, 4], reference needs [0, 4, 14]
```

### Recording new evidence

The files in `fixtures/` were recorded from a software TPM (`swtpm`) with
`tpm2-tools` 5.6. To record them again:

```shell
contrib/revenue7-eng-attested-contribution/collect/collect.sh /tmp/attested
uv run python contrib/revenue7-eng-attested-contribution/run.py --fixtures /tmp/attested
```

The script needs `swtpm`, `tpm2-tools` and `python3`, listens on localhost only,
and never touches a hardware TPM. It also shows the enrollment step: the auditor
encrypts a secret to the endorsement key for one attestation key, and records
that key only if the TPM recovers the secret.

## Layout

Read `verifier.py` first.

```
contrib/revenue7-eng-attested-contribution/
├── run.py                       # demo: one accepted case, five rejected
├── attested_contribution/
│   ├── verifier.py              # verify_evidence, binding, replay
│   ├── evidence.py              # enrollment, reference values, evidence
│   └── tpm.py                   # parsers for the TPM structures used
├── collect/collect.sh           # records fixtures/ from a software TPM
├── fixtures/                    # recorded evidence, no private keys
└── tests/
    ├── test_recorded_evidence.py
    ├── test_verifier.py         # attacks on software-signed quotes
    └── software_tpm.py          # builds those quotes
```

## What an accepted result does not say

- **Not where the machine is.** The enrollment records a site once. A machine
  moved later still passes. SR-1 covers this with relocation controls.
- **Not that the machine computed the update.** The quote shows that an enrolled
  machine in the approved state presented this manifest. Linking it to the
  training run needs the training software itself to be measured and to be the
  only thing able to request the quote.
- **Not that the update is good or the manifest true.** Those are the checks in
  the contribution validator.
- **Nothing about unmeasured parts.** Accelerator firmware, for example, has to
  be listed with any residency claim.
- **Not what happened after measurement.** PCRs record what was loaded, not
  whether it was compromised later while running.
- **Nothing against an attacker with physical access to the TPM.** The result
  also relies on the PCRs being reset only together with the machine.

## Limitations and follow-ups

- The event log is plain JSON, replayed from zeroed PCRs. Real firmware writes
  the TCG PC Client binary log, where some PCRs start from another value. A
  parser for it is the first thing a production version needs.
- The measured files in `collect.sh` are stand-ins, and the recorded evidence
  comes from a software TPM. It has not been run against a hardware TPM.
- Only ECC P-256 keys, ECDSA with SHA-256, and the SHA-256 PCR bank are
  supported.
- The endorsement key is trusted because an auditor recorded it on site. Its
  manufacturer certificate is not checked.
- The verifier must use each nonce once. `verify_evidence` keeps no state.
- Distributing and revoking enrollments, and carrying evidence in the
  contribution message, are out of scope.

## License

Repository defaults, see [`LICENSE`](LICENSE).
