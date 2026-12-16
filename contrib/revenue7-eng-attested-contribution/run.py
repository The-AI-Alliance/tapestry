#!/usr/bin/env python3
"""Verify recorded TPM evidence, then show what is rejected and why."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# pylint: disable=wrong-import-position
from attested_contribution import Enrollment, Evidence, ReferenceValues, Report, verify_evidence


def show(title: str, report: Report) -> None:
    """Print one result."""
    print(f"{'accepted' if report.accepted else 'REJECTED'}  {title}")
    for finding in report.findings:
        print(f"          [{finding.code}] {finding.message}")


def check_all(fixtures: Path) -> bool:
    """Verify every case and return whether each ended as it should."""
    enrollment = Enrollment.load(fixtures / "enrollment.json")
    reference = ReferenceValues.load(fixtures / "reference.json")
    nonce = bytes.fromhex((fixtures / "nonce.hex").read_text(encoding="utf-8"))
    manifest = (fixtures / "manifest.json").read_bytes()
    edited = manifest.replace(b"4096", b"9999")
    good = Evidence.load(fixtures / "evidence.json")
    partial = Evidence.load(fixtures / "evidence-partial-pcrs.json")
    open_egress = Evidence.load(fixtures / "evidence-open-egress.json")

    as_expected = True
    for title, evidence, case_nonce, case_manifest in (
        ("approved configuration, this nonce, this manifest", good, nonce, manifest),
        ("same evidence, presented for another round", good, bytes(32), manifest),
        ("same evidence, manifest edited afterwards", good, nonce, edited),
        ("node booted with an open egress policy", open_egress, nonce, manifest),
        ("that node, sending the approved event log", replace(open_egress, event_log=good.event_log), nonce, manifest),
        ("node leaves the egress policy out of the quote", partial, nonce, manifest),
    ):
        report = verify_evidence(evidence, enrollment, reference, case_nonce, case_manifest)
        show(title, report)
        # Only the first case is genuine.
        as_expected = as_expected and report.accepted == title.startswith("approved")
    return as_expected


def main() -> int:
    """Run the demo; a non-zero exit code means a case did not end as it should."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=HERE / "fixtures", help="directory written by collect.sh")
    return 0 if check_all(parser.parse_args().fixtures) else 1


if __name__ == "__main__":
    raise SystemExit(main())
