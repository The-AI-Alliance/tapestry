"""Unit tests for Tapestry contrib boundary checks."""

from pathlib import Path

from boundary_check import evaluate_artifact, scan_text_for_pii, validate_license_id


def test_allowed_licenses() -> None:
    assert validate_license_id("Apache-2.0")
    assert validate_license_id("CC-BY-4.0")
    assert validate_license_id("CDLA-Permissive-2.0")
    assert not validate_license_id("MIT")


def test_detects_basic_pii_indicators() -> None:
    findings = scan_text_for_pii("Contact alice@example.org or +1 555-019-2834.")
    assert len(findings) >= 1


def test_evaluate_artifact_clean_file(tmp_path: Path) -> None:
    sample = tmp_path / "notes.md"
    sample.write_text("# Scope\nSynthetic metadata only.\n", encoding="utf-8")

    report = evaluate_artifact(sample, license_id="CC-BY-4.0", default_deny=True)
    assert report.passed is True
    assert report.findings == ()


def test_evaluate_artifact_default_deny_fails_closed(tmp_path: Path) -> None:
    sample = tmp_path / "notes.md"
    sample.write_text("# Scope\nSynthetic metadata only.\n", encoding="utf-8")

    report = evaluate_artifact(sample, license_id="CC-BY-4.0", default_deny=False)
    assert report.passed is False
    assert "policy:default_deny_disabled" in report.findings