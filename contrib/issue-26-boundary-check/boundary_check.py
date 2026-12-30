"""Minimal, deterministic boundary and metadata checks for Tapestry contrib work."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

PII_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b(?:\+?\d[\d\s\-().]{7,}\d)\b"),
    re.compile(r"\b(?:ssn|passport|driver_license)\b", re.IGNORECASE),
)

ALLOWED_LICENSES: frozenset[str] = frozenset(
    {
        "Apache-2.0",
        "CC-BY-4.0",
        "CDLA-Permissive-2.0",
    }
)


@dataclass(frozen=True)
class BoundaryReport:
    """Result of checking a contribution artifact against baseline constraints."""

    passed: bool
    findings: tuple[str, ...]


def scan_text_for_pii(text: str) -> tuple[str, ...]:
    """Return matched PII indicator labels without echoing raw values."""
    matches: list[str] = []
    for pattern in PII_PATTERNS:
        if pattern.search(text):
            matches.append(f"pii_pattern:{pattern.pattern}")
    return tuple(matches)


def validate_license_id(license_id: str) -> bool:
    """Check whether an SPDX identifier matches Tapestry's documented licenses."""
    return license_id.strip() in ALLOWED_LICENSES


def evaluate_artifact(path: Path, license_id: str, default_deny: bool = True) -> BoundaryReport:
    """Evaluate a local file using fail-closed defaults."""
    findings: list[str] = []

    if not default_deny:
        findings.append("policy:default_deny_disabled")

    if not validate_license_id(license_id):
        findings.append(f"license:unsupported:{license_id}")

    if not path.exists() or not path.is_file():
        findings.append("artifact:missing_or_not_file")
        return BoundaryReport(passed=False, findings=tuple(findings))

    content = path.read_text(encoding="utf-8", errors="replace")
    findings.extend(scan_text_for_pii(content))

    return BoundaryReport(passed=len(findings) == 0, findings=tuple(findings))