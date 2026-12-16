"""Checks with software-signed quotes, where every field can be attacked."""

# pylint: disable=wrong-import-order

from __future__ import annotations

from dataclasses import replace

import pytest
from attested_contribution import Evidence, FindingCode, MalformedStructure, MeasuredEvent, ReferenceValues, binding
from attested_contribution.tpm import AK_REQUIRED, ATTR_DECRYPT, ATTR_FIXED_TPM, ATTR_RESTRICTED, parse_quote
from attested_contribution.verifier import verify_evidence
from cryptography.hazmat.primitives.asymmetric import ec
from software_tpm import ENROLMENT, EVENTS, MANIFEST, NONCE, REFERENCE, attest, evidence, public_area, sign


def codes(item: Evidence, nonce: bytes = NONCE, manifest: bytes = MANIFEST) -> list[FindingCode]:
    """Verify and return the finding codes."""
    return [finding.code for finding in verify_evidence(item, ENROLMENT, REFERENCE, nonce, manifest).findings]


def test_valid_evidence_is_accepted() -> None:
    """Every rejection below starts from this case."""
    report = verify_evidence(evidence(), ENROLMENT, REFERENCE, NONCE, MANIFEST)
    assert report.accepted
    assert not report.findings


def test_other_node_is_rejected() -> None:
    """Evidence is checked only against its own node's enrollment."""
    assert codes(replace(evidence(), node_id="node-b")) == [FindingCode.NODE_MISMATCH]


def test_other_key_is_rejected() -> None:
    """A quote signed by a key that was never enrolled proves nothing."""
    data = attest()
    forged = replace(evidence(), signature=sign(data, ec.generate_private_key(ec.SECP256R1())))
    assert codes(forged) == [FindingCode.SIGNATURE_INVALID]


def test_every_changed_byte_is_rejected() -> None:
    """The signature covers the whole quote."""
    item = evidence()
    for position in range(len(item.attest)):
        changed = bytearray(item.attest)
        changed[position] ^= 1
        assert codes(replace(item, attest=bytes(changed))) == [FindingCode.SIGNATURE_INVALID]


@pytest.mark.parametrize("data", [attest(magic=0), attest(kind=0x8017), attest()[:-1], attest() + b"\0", b""])
def test_signed_bytes_that_are_not_a_quote_are_rejected(data: bytes) -> None:
    """A valid signature over something else is not a quote."""
    assert codes(evidence(data)) == [FindingCode.MALFORMED_EVIDENCE]


@pytest.mark.parametrize("signature", [b"", b"\x00\x18\x00\x0b", b"\x00\x14\x00\x0b" + bytes(68)])
def test_malformed_signature_is_rejected(signature: bytes) -> None:
    """Unsupported or truncated signatures are findings, not exceptions."""
    assert codes(replace(evidence(), signature=signature)) == [FindingCode.MALFORMED_EVIDENCE]


def test_nonce_and_manifest_are_both_bound() -> None:
    """Changing either one breaks the binding."""
    assert codes(evidence(), nonce=b"m" * 32) == [FindingCode.BINDING_MISMATCH]
    assert codes(evidence(), manifest=MANIFEST + b" ") == [FindingCode.BINDING_MISMATCH]
    assert codes(evidence(attest(extra_data=b""))) == [FindingCode.BINDING_MISMATCH]


def test_bytes_cannot_move_between_nonce_and_manifest() -> None:
    """The same concatenation split elsewhere is a different binding."""
    assert binding(b"a" * 16, b"ab") != binding(b"a" * 17, b"b")


def test_short_nonce_is_refused() -> None:
    """A guessable nonce is the verifier's mistake, so it raises."""
    with pytest.raises(ValueError, match="nonce"):
        binding(b"short", MANIFEST)


def test_unquoted_pcr_is_rejected() -> None:
    """A node cannot drop the PCR that would give it away."""
    item = evidence(attest(pcrs=(0, 4)), events=EVENTS[:2])
    assert codes(item) == [FindingCode.PCR_SELECTION_MISMATCH]


def test_log_that_does_not_replay_is_rejected() -> None:
    """The log counts only if it explains the quoted values."""
    changed = (*EVENTS[:2], replace(EVENTS[2], digest=bytes(32)))
    assert codes(evidence(events=changed)) == [FindingCode.EVENT_LOG_MISMATCH]
    assert codes(evidence(events=EVENTS[:2])) == [FindingCode.EVENT_LOG_MISMATCH]
    assert codes(evidence(events=())) == [FindingCode.EVENT_LOG_MISMATCH]
    extra = (*EVENTS, MeasuredEvent(7, bytes(32), "not quoted"))
    assert codes(evidence(events=extra)) == [FindingCode.EVENT_LOG_MISMATCH]


def test_event_names_decide_nothing() -> None:
    """Names are not measured, so a wrong one changes no result."""
    assert not codes(evidence(events=tuple(replace(event, name="?") for event in EVENTS)))


def test_unapproved_configuration_names_the_event() -> None:
    """The finding points at the reference event that was not met."""
    other = ReferenceValues((*EVENTS[:2], replace(EVENTS[2], digest=bytes(32))))
    report = verify_evidence(evidence(), ENROLMENT, other, NONCE, MANIFEST)
    assert [finding.code for finding in report.findings] == [FindingCode.REFERENCE_MISMATCH]
    assert "egress policy" in report.findings[0].message


def test_missing_event_is_rejected() -> None:
    """A node that skipped an approved measurement is not in the approved state."""
    reference = ReferenceValues((*EVENTS, replace(EVENTS[2], name="second policy")))
    report = verify_evidence(evidence(), ENROLMENT, reference, NONCE, MANIFEST)
    assert [finding.code for finding in report.findings] == [FindingCode.REFERENCE_MISMATCH]
    assert "second policy" in report.findings[0].message


def test_additional_event_is_rejected() -> None:
    """An honest log of something extra is still not the approved state."""
    events = (*EVENTS, MeasuredEvent(4, bytes(32), "extra module"))
    assert codes(evidence(attest(events=events), events=events)) == [FindingCode.REFERENCE_MISMATCH]


@pytest.mark.parametrize(
    "attributes",
    [AK_REQUIRED & ~ATTR_RESTRICTED, AK_REQUIRED & ~ATTR_FIXED_TPM, AK_REQUIRED | ATTR_DECRYPT],
)
def test_key_that_could_sign_a_forged_quote_is_refused(attributes: int) -> None:
    """An enrolled key without these properties raises: the enrollment is wrong, not the node."""
    enrollment = replace(ENROLMENT, ak_public=public_area(attributes=attributes))
    with pytest.raises(MalformedStructure, match="attributes"):
        verify_evidence(evidence(), enrollment, REFERENCE, NONCE, MANIFEST)


def test_empty_reference_is_refused() -> None:
    """Empty reference values would accept any node."""
    with pytest.raises(ValueError, match="empty"):
        ReferenceValues(())


def test_pcr_bitmap_order() -> None:
    """PCR 14 is bit 6 of the second byte."""
    assert parse_quote(attest(pcrs=(0, 4, 14))).pcrs == (0, 4, 14)
