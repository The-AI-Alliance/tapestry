"""Checks with evidence recorded from a software TPM by collect/collect.sh."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from attested_contribution import Enrollment, Evidence, FindingCode, ReferenceValues, verify_evidence

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("evidence.json", []),
        ("evidence-partial-pcrs.json", [FindingCode.PCR_SELECTION_MISMATCH]),
        ("evidence-open-egress.json", [FindingCode.REFERENCE_MISMATCH]),
    ],
)
def test_recorded_evidence(name: str, expected: list[FindingCode]) -> None:
    """A TPM's own output is read correctly, in each of the three states."""
    report = verify_evidence(
        Evidence.load(FIXTURES / name),
        Enrollment.load(FIXTURES / "enrollment.json"),
        ReferenceValues.load(FIXTURES / "reference.json"),
        bytes.fromhex((FIXTURES / "nonce.hex").read_text(encoding="utf-8")),
        (FIXTURES / "manifest.json").read_bytes(),
    )
    assert [finding.code for finding in report.findings] == expected


def test_approved_log_does_not_hide_another_state() -> None:
    """Sending the approved log with another machine state fails the replay."""
    good = Evidence.load(FIXTURES / "evidence.json")
    changed = replace(Evidence.load(FIXTURES / "evidence-open-egress.json"), event_log=good.event_log)
    report = verify_evidence(
        changed,
        Enrollment.load(FIXTURES / "enrollment.json"),
        ReferenceValues.load(FIXTURES / "reference.json"),
        bytes.fromhex((FIXTURES / "nonce.hex").read_text(encoding="utf-8")),
        (FIXTURES / "manifest.json").read_bytes(),
    )
    assert [finding.code for finding in report.findings] == [FindingCode.EVENT_LOG_MISMATCH]
