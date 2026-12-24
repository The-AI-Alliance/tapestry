"""Render a report as Markdown, ready to paste into a GitHub issue comment."""

from __future__ import annotations

from rulecard_privacy.checks import Report


def _fmt(x: object) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        return f"{x:.2f}"
    return str(x)


def to_markdown(report: Report) -> str:
    """Two tables: per-rule counts, then findings by severity."""
    verdict = "PASS" if report.passed else "FLAGGED"
    sizes = ", ".join(f"{s}={n}" for s, n in report.site_sizes.items())
    lines = [
        f"### Rule card for site {report.card_site}: {verdict} (k={report.k})",
        "",
        f"Patients per site: {sizes}",
        "",
        "| Rule | Antecedent n | Rule n | Confidence | Reported support |",
        "|---|---:|---:|---:|---:|",
    ]
    for s in report.stats:
        lines.append(
            f"| {s.rule_id} | {s.antecedent_n} | {_fmt(s.rule_n)} | {_fmt(s.confidence)} | {_fmt(s.reported_support)} |"
        )
    lines += ["", "| Severity | Check | Site | Rules | n | Detail |", "|---|---|---|---|---:|---|"]
    if not report.findings:
        lines.append("| – | – | – | – | – | no findings |")
    for f in report.findings:
        lines.append(f"| {f.severity} | {f.check} | {f.site} | {', '.join(f.rules)} | {f.count} | {f.detail} |")
    return "\n".join(lines) + "\n"
