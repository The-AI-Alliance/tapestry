"""Input formats: per-site patient records and per-site rule cards.

Both formats are stand-ins until the ILL experiment (#324) publishes its own. Only
these loaders and :mod:`rulecard_privacy.matcher` need to change to read the real
format; the checks work on (site, rule id, set of matching patient ids).

Patients: a long-format CSV with one observation per row::

    site,patient_id,feature,time,value
    A,p001,hba1c,0,6.1
    A,p001,hba1c,180,6.9

``time`` is days from any per-patient origin (only differences matter). ``value``
is numeric; a row with an empty value records that the event happened.

Rule card: JSON, one card per site::

    {"site": "A",
     "rules": [{"id": "A-1",
                "antecedent": [<condition>, ...],
                "consequent": <condition>,          # optional
                "reported_support": 42}]}           # optional

See :mod:`rulecard_privacy.matcher` for the condition grammar.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: One observation: (time in days, value or None for a bare event).
Observation = tuple[float, float | None]


@dataclass
class Patient:
    """One patient's observations, keyed by feature, sorted by time."""

    patient_id: str
    site: str
    series: dict[str, list[Observation]] = field(default_factory=dict)

    def observations(self, feature: str) -> list[Observation]:
        """The time-sorted observations of one feature (empty if never observed)."""
        return self.series.get(feature, [])


@dataclass
class Rule:
    """One readable rule: an antecedent (all conditions must hold) and an optional consequent."""

    rule_id: str
    antecedent: list[dict[str, Any]]
    consequent: dict[str, Any] | None = None
    reported_support: int | None = None


@dataclass
class RuleCard:
    """The rules one site would like to share."""

    site: str
    rules: list[Rule]


def load_patients(path: Path) -> dict[str, list[Patient]]:
    """Read the long-format CSV into ``{site: [Patient, ...]}`` with time-sorted series."""
    by_key: dict[tuple[str, str], Patient] = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (row["site"], row["patient_id"])
            patient = by_key.setdefault(key, Patient(row["patient_id"], row["site"]))
            raw = (row.get("value") or "").strip()
            value = float(raw) if raw else None
            patient.series.setdefault(row["feature"], []).append((float(row["time"]), value))
    sites: dict[str, list[Patient]] = {}
    for patient in by_key.values():
        for obs in patient.series.values():
            obs.sort(key=lambda o: o[0])
        sites.setdefault(patient.site, []).append(patient)
    return sites


def rule_card_from_dict(data: dict[str, Any]) -> RuleCard:
    """Build a :class:`RuleCard` from its JSON form."""
    rules = [
        Rule(
            rule_id=str(r["id"]),
            antecedent=list(r["antecedent"]),
            consequent=r.get("consequent"),
            reported_support=r.get("reported_support"),
        )
        for r in data["rules"]
    ]
    return RuleCard(site=str(data["site"]), rules=rules)


def load_rule_card(path: Path) -> RuleCard:
    """Read a rule card from a JSON file."""
    with open(path, encoding="utf-8") as fh:
        return rule_card_from_dict(json.load(fh))
