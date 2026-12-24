"""Small-site re-identification checks for a rule card, before it is shared.

A readable rule is a query. "In this site's records, patients with X then Y go on to
Z" also says how many patients at that site have X then Y, and anyone who knows a
patient matches the antecedent learns something about them. At a small site, a rule
can describe a handful of people. These checks count, for each rule, the patients at
the publishing site that it describes, and flag what a privacy review should look at.

Checks (severity in brackets):

* ``small_cohort`` [flag]: the antecedent matches between 1 and k-1 patients.
* ``small_rule_cohort`` [flag]: antecedent and consequent together match 1 to k-1.
* ``differencing`` [flag if both rules publish support, else warn]: two rules each
  match at least k patients, but the patients matching one and not the other number
  1 to k-1. Comparing the two rules isolates a small group even though each rule on
  its own passes.
* ``support_mismatch`` [warn]: the card's reported support matches neither computed count.
* ``zero_support`` [info]: the rule matches nobody at its own site (a planted false
  rule, or a format mismatch worth checking).
* ``small_cohort_elsewhere`` [warn, only with ``all_sites``]: a rule presented as
  shared describes 1 to k-1 patients at another site.

This is a necessary check, not a sufficient one. Passing it does not make a card
safe to share. It does not model background knowledge beyond rule membership,
attribute inference from rule confidence, or linkage with outside data.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Any

from rulecard_privacy.formats import Patient, Rule, RuleCard
from rulecard_privacy.matcher import Matcher, matches

#: Default minimum cohort. CMS's cell-size suppression policy withholds counts of
#: 1 to 10, so k=11 is a familiar bar in US health data. Set it per the site's review.
DEFAULT_K = 11

SEVERITIES = ("flag", "warn", "info")


@dataclass
class Finding:
    """One thing a reviewer should look at, with the count that triggered it."""

    check: str
    severity: str
    site: str
    rules: list[str]
    count: int
    detail: str

    def to_dict(self) -> dict[str, Any]:
        """The finding as a plain dict, for JSON output."""
        return asdict(self)


@dataclass
class RuleStats:
    """Counts for one rule at the publishing site."""

    rule_id: str
    site: str
    antecedent_n: int
    rule_n: int | None  # antecedent AND consequent, when a consequent exists
    confidence: float | None  # rule_n / antecedent_n
    reported_support: int | None


@dataclass
class Report:
    """Everything the check found for one rule card."""

    k: int
    card_site: str
    site_sizes: dict[str, int]
    stats: list[RuleStats] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """True when nothing has severity ``flag``."""
        return not any(f.severity == "flag" for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        """The report as a plain dict, for JSON output."""
        return {
            "k": self.k,
            "card_site": self.card_site,
            "site_sizes": self.site_sizes,
            "passed": self.passed,
            "stats": [asdict(s) for s in self.stats],
            "findings": [f.to_dict() for f in self.findings],
        }


def _matching(patients: list[Patient], conditions: list[dict[str, Any]], matcher: Matcher) -> frozenset[str]:
    return frozenset(p.patient_id for p in patients if matcher(p, conditions))


def _small(n: int, k: int) -> bool:
    return 0 < n < k


def _rule_findings(rule: Rule, site: str, a_n: int, rule_n: int | None, k: int) -> list[Finding]:
    """Per-rule checks: zero support, small cohorts, support mismatch."""
    found: list[Finding] = []
    if a_n == 0:
        found.append(
            Finding(
                "zero_support", "info", site, [rule.rule_id], 0, "antecedent matches no patient at the publishing site"
            )
        )
    elif _small(a_n, k):
        found.append(
            Finding(
                "small_cohort",
                "flag",
                site,
                [rule.rule_id],
                a_n,
                f"antecedent describes {a_n} patient(s), fewer than k={k}",
            )
        )
    if rule_n is not None and _small(rule_n, k):
        found.append(
            Finding(
                "small_rule_cohort",
                "flag",
                site,
                [rule.rule_id],
                rule_n,
                f"antecedent and consequent together describe {rule_n} patient(s), fewer than k={k}",
            )
        )
    if rule.reported_support is not None and rule.reported_support not in (a_n, rule_n):
        found.append(
            Finding(
                "support_mismatch",
                "warn",
                site,
                [rule.rule_id],
                rule.reported_support,
                f"reported support {rule.reported_support}; computed antecedent={a_n}, rule={rule_n}",
            )
        )
    return found


def _differencing_findings(rules: list[Rule], sets: dict[str, frozenset[str]], site: str, k: int) -> list[Finding]:
    """Pairs of rules that each pass but whose difference isolates 1 to k-1 patients."""
    found: list[Finding] = []
    for r1, r2 in combinations(rules, 2):
        s1, s2 = sets[r1.rule_id], sets[r2.rule_id]
        if len(s1) < k or len(s2) < k:
            continue  # already flagged on its own
        severity = "flag" if (r1.reported_support is not None and r2.reported_support is not None) else "warn"
        for left, right, a, b in ((r1, r2, s1, s2), (r2, r1, s2, s1)):
            diff = len(a - b)
            if _small(diff, k):
                found.append(
                    Finding(
                        "differencing",
                        severity,
                        site,
                        [left.rule_id, right.rule_id],
                        diff,
                        f"{diff} patient(s) match {left.rule_id} but not {right.rule_id}; "
                        f"comparing the two rules isolates them",
                    )
                )
    return found


def _elsewhere_findings(card: RuleCard, sites: dict[str, list[Patient]], k: int, matcher: Matcher) -> list[Finding]:
    """Rules presented as shared that describe 1 to k-1 patients at another site."""
    found: list[Finding] = []
    for site, patients in sorted(sites.items()):
        if site == card.site:
            continue
        for rule in card.rules:
            n = len(_matching(patients, rule.antecedent, matcher))
            if _small(n, k):
                found.append(
                    Finding(
                        "small_cohort_elsewhere",
                        "warn",
                        site,
                        [rule.rule_id],
                        n,
                        f"if presented as shared, the rule describes {n} patient(s) at site {site}",
                    )
                )
    return found


def check_rule_card(
    card: RuleCard,
    sites: dict[str, list[Patient]],
    k: int = DEFAULT_K,
    matcher: Matcher = matches,
    all_sites: bool = False,
) -> Report:
    """Run every check on one site's rule card against that site's patients.

    ``all_sites`` also counts each rule at the other sites, for rules shared as common.
    ``matcher`` decides whether a patient satisfies a list of conditions.
    """
    if k < 2:
        raise ValueError("k must be at least 2")
    if card.site not in sites:
        raise KeyError(f"no patient records for card site {card.site!r}")
    home = sites[card.site]
    report = Report(k=k, card_site=card.site, site_sizes={s: len(ps) for s, ps in sorted(sites.items())})

    antecedent_sets: dict[str, frozenset[str]] = {}
    for rule in card.rules:
        antecedent_sets[rule.rule_id] = _matching(home, rule.antecedent, matcher)
        a_n = len(antecedent_sets[rule.rule_id])
        rule_n = (
            len(_matching(home, rule.antecedent + [rule.consequent], matcher)) if rule.consequent is not None else None
        )
        confidence = (rule_n / a_n) if (rule_n is not None and a_n) else None
        report.stats.append(RuleStats(rule.rule_id, card.site, a_n, rule_n, confidence, rule.reported_support))
        report.findings += _rule_findings(rule, card.site, a_n, rule_n, k)

    report.findings += _differencing_findings(card.rules, antecedent_sets, card.site, k)
    if all_sites:
        report.findings += _elsewhere_findings(card, sites, k, matcher)

    order = {s: i for i, s in enumerate(SEVERITIES)}
    report.findings.sort(key=lambda f: (order[f.severity], f.site, f.rules))
    return report
