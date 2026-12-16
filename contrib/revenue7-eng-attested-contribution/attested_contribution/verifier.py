"""Verify that a manifest was quoted by an enrolled node in an approved state."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from itertools import zip_longest

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from .evidence import DIGEST_SIZE, Enrollment, Evidence, MeasuredEvent, ReferenceValues
from .tpm import MalformedStructure, Quote, parse_attestation_key, parse_quote, parse_signature

BINDING_FORMAT = b"tapestry-attested-manifest/1"
MIN_NONCE_SIZE = 16


class FindingCode(StrEnum):
    """Why evidence was rejected."""

    NODE_MISMATCH = "node-mismatch"
    MALFORMED_EVIDENCE = "malformed-evidence"
    SIGNATURE_INVALID = "signature-invalid"
    BINDING_MISMATCH = "binding-mismatch"
    PCR_SELECTION_MISMATCH = "pcr-selection-mismatch"
    EVENT_LOG_MISMATCH = "event-log-mismatch"
    REFERENCE_MISMATCH = "reference-mismatch"


@dataclass(frozen=True)
class Finding:
    """One reason for a rejection."""

    code: FindingCode
    message: str


@dataclass(frozen=True)
class Report:
    """The result for one piece of evidence."""

    node_id: str
    findings: tuple[Finding, ...]

    @property
    def accepted(self) -> bool:
        """True only when every check ran and passed."""
        return not self.findings


class _Rejected(Exception):
    """Stops the checks at the first failure."""

    def __init__(self, code: FindingCode, message: str) -> None:
        super().__init__(message)
        self.finding = Finding(code, message)


def binding(nonce: bytes, manifest: bytes) -> bytes:
    """Return the qualifying data that ties a quote to a nonce and a manifest.

    A quote has one caller-supplied field, and two things need it: the nonce,
    which shows the quote is fresh, and the manifest hash, which says what it is
    for. Hashing both, with a format tag, puts them in one field. Both parts are
    hashed to a fixed length first, so bytes cannot move from one to the other.
    """
    if len(nonce) < MIN_NONCE_SIZE:
        raise ValueError(f"nonce must be at least {MIN_NONCE_SIZE} bytes")
    parts = BINDING_FORMAT + hashlib.sha256(nonce).digest() + hashlib.sha256(manifest).digest()
    return hashlib.sha256(parts).digest()


def replay(events: Iterable[MeasuredEvent]) -> dict[int, bytes]:
    """Recompute PCR values from an event log, starting from zeroed PCRs."""
    pcrs: dict[int, bytes] = {}
    for event in events:
        pcrs[event.pcr] = hashlib.sha256(pcrs.get(event.pcr, bytes(DIGEST_SIZE)) + event.digest).digest()
    return pcrs


def _compare(log: tuple[MeasuredEvent, ...], reference: ReferenceValues) -> list[Finding]:
    """Report, per PCR, the first event that differs from the reference."""
    findings = []
    for pcr in reference.pcrs:
        measured = [event for event in log if event.pcr == pcr]
        expected = [event for event in reference.events if event.pcr == pcr]
        for position, (found, wanted) in enumerate(zip_longest(measured, expected)):
            if found is None or wanted is None or found.digest != wanted.digest:
                wanted_text = f"{wanted.name!r} {wanted.digest.hex()[:16]}" if wanted else "no further event"
                found_text = found.digest.hex()[:16] if found else "nothing"
                message = f"PCR {pcr}, event {position}: expected {wanted_text}, measured {found_text}"
                findings.append(Finding(FindingCode.REFERENCE_MISMATCH, message))
                break
    return findings


def _check_quote(evidence: Evidence, key: ec.EllipticCurvePublicKey, expected_binding: bytes) -> Quote:
    """Return the quote once its signature and its binding are verified."""
    try:
        key.verify(parse_signature(evidence.signature), evidence.attest, ec.ECDSA(hashes.SHA256()))
        quote = parse_quote(evidence.attest)
    except MalformedStructure as error:
        raise _Rejected(FindingCode.MALFORMED_EVIDENCE, str(error)) from error
    except InvalidSignature as error:
        message = "quote was not signed by the enrolled attestation key"
        raise _Rejected(FindingCode.SIGNATURE_INVALID, message) from error
    if quote.extra_data != expected_binding:
        raise _Rejected(FindingCode.BINDING_MISMATCH, "quote does not cover this nonce and this manifest")
    return quote


def _check_event_log(log: tuple[MeasuredEvent, ...], quote: Quote) -> None:
    """Require that the log explains exactly the quoted PCR values."""
    values = replay(log)
    if set(values) != set(quote.pcrs):
        raise _Rejected(FindingCode.EVENT_LOG_MISMATCH, "event log and quote do not cover the same PCRs")
    if hashlib.sha256(b"".join(values[pcr] for pcr in quote.pcrs)).digest() != quote.pcr_digest:
        raise _Rejected(FindingCode.EVENT_LOG_MISMATCH, "event log does not replay to the quoted PCR values")


def verify_evidence(
    evidence: Evidence, enrollment: Enrollment, reference: ReferenceValues, nonce: bytes, manifest: bytes
) -> Report:
    """Check evidence from a node against what the verifier already holds.

    ``enrollment``, ``reference`` and ``nonce`` come from the verifier, never from
    the node. A problem in one of them raises, because it is not a statement
    about the node. Use each nonce once: this function keeps no state, so it
    cannot notice the same evidence presented twice under one nonce.

    Checks stop at the first failure, because later ones would read data that
    the failed check was there to protect.
    """
    key = parse_attestation_key(enrollment.ak_public)
    expected_binding = binding(nonce, manifest)
    try:
        if evidence.node_id != enrollment.node_id:
            message = f"evidence is from {evidence.node_id!r}, not {enrollment.node_id!r}"
            raise _Rejected(FindingCode.NODE_MISMATCH, message)
        quote = _check_quote(evidence, key.public_key, expected_binding)
        if quote.pcrs != reference.pcrs:
            message = f"quote covers PCRs {list(quote.pcrs)}, reference needs {list(reference.pcrs)}"
            raise _Rejected(FindingCode.PCR_SELECTION_MISMATCH, message)
        _check_event_log(evidence.event_log, quote)
    except _Rejected as rejection:
        return Report(evidence.node_id, (rejection.finding,))
    return Report(evidence.node_id, tuple(_compare(evidence.event_log, reference)))
