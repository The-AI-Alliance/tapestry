"""The checks must catch each planted failure, and must not flag the safe rule."""

# pylint: disable=wrong-import-position,redefined-outer-name

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rulecard_privacy.checks import check_rule_card
from rulecard_privacy.formats import Patient, load_patients, load_rule_card, rule_card_from_dict
from rulecard_privacy.synth import (
    DIFFERENCING_GAP,
    RARE_AT_C,
    generate,
    small_site_card,
    write_demo,
)


@pytest.fixture(scope="module")
def sites():
    """Shared sites for the module."""
    return generate()


@pytest.fixture(scope="module")
def report(sites):
    """Shared report for the module."""
    return check_rule_card(small_site_card(), sites, k=11)


def _checks(report, rule_id):
    return {f.check for f in report.findings if rule_id in f.rules}


def test_common_rule_is_not_flagged(report):
    """Common rule is not flagged."""
    stats = {s.rule_id: s for s in report.stats}
    assert stats["C-1"].antecedent_n >= 11
    assert not any(f.severity == "flag" for f in report.findings if f.rules == ["C-1"])


def test_rare_rule_is_flagged_on_both_counts(report):
    """Rare rule is flagged on both counts."""
    stats = {s.rule_id: s for s in report.stats}
    assert stats["C-2"].antecedent_n == RARE_AT_C
    assert stats["C-2"].rule_n == RARE_AT_C
    assert {"small_cohort", "small_rule_cohort"} <= _checks(report, "C-2")


def test_differencing_pair_is_flagged_even_though_each_rule_passes(report):
    """Differencing pair is flagged even though each rule passes."""
    stats = {s.rule_id: s for s in report.stats}
    assert stats["C-3"].antecedent_n >= 11 and stats["C-4"].antecedent_n >= 11
    diff = [f for f in report.findings if f.check == "differencing"]
    assert len(diff) == 1
    assert diff[0].count == DIFFERENCING_GAP
    assert diff[0].severity == "flag"  # both rules publish their support


def test_differencing_is_a_warning_when_counts_are_not_published(sites):
    """Differencing is a warning when counts are not published."""
    card = small_site_card()
    for r in card.rules:
        r.reported_support = None
    rep = check_rule_card(card, sites, k=11)
    assert [f.severity for f in rep.findings if f.check == "differencing"] == ["warn"]


def test_report_fails_overall(report):
    """Report fails overall."""
    assert not report.passed


def test_k_is_respected(sites):
    """K is respected."""
    rep = check_rule_card(small_site_card(), sites, k=3)
    assert "small_cohort" not in _checks(rep, "C-2")  # 4 patients >= k=3


def test_support_mismatch_and_zero_support(sites):
    """Support mismatch and zero support."""
    card = rule_card_from_dict(
        {
            "site": "C",
            "rules": [
                {"id": "x", "antecedent": [{"feature": "age", "op": ">=", "value": 40}], "reported_support": 999},
                {"id": "nobody", "antecedent": [{"feature": "age", "op": ">", "value": 200}]},
            ],
        }
    )
    rep = check_rule_card(card, sites, k=11)
    assert "support_mismatch" in _checks(rep, "x")
    assert "zero_support" in _checks(rep, "nobody")
    assert rep.passed  # warnings and info do not fail the gate


def test_all_sites_reports_small_counts_elsewhere(sites):
    """All sites reports small counts elsewhere."""
    card = rule_card_from_dict(
        {"site": "A", "rules": [{"id": "rare", "antecedent": [{"feature": "statin_start", "exists": True}]}]}
    )
    rep = check_rule_card(card, sites, k=11, all_sites=True)
    elsewhere = [f for f in rep.findings if f.check == "small_cohort_elsewhere"]
    assert [(f.site, f.count) for f in elsewhere] == [("C", RARE_AT_C)]


def test_custom_matcher_is_used(sites):
    """Custom matcher is used."""
    calls = []

    def everyone(patient: Patient, _conditions) -> bool:
        calls.append(patient.patient_id)
        return True

    rep = check_rule_card(small_site_card(), sites, k=11, matcher=everyone)
    assert calls and all(s.antecedent_n == len(sites["C"]) for s in rep.stats)


def test_round_trip_through_files(tmp_path):
    """Round trip through files."""
    patients_path, card_path = write_demo(tmp_path)
    rep = check_rule_card(load_rule_card(card_path), load_patients(patients_path), k=11)
    assert json.loads(json.dumps(rep.to_dict()))["passed"] is False
    assert {f.check for f in rep.findings} >= {"small_cohort", "differencing"}


def test_bad_k_and_unknown_site(sites):
    """Bad k and unknown site."""
    with pytest.raises(ValueError):
        check_rule_card(small_site_card(), sites, k=1)
    with pytest.raises(KeyError):
        check_rule_card(rule_card_from_dict({"site": "Z", "rules": []}), sites)
