"""Deterministic stand-in data: three sites, one small, with planted rules.

Used for the demo and tests until #324 publishes its synthetic data. Site sizes
mirror the federated worry: two larger sites and one small one, where a readable
rule is most likely to describe a handful of people.

Planted at every site: weight > 100 followed by HbA1c >= 6.5 within a year (common).
Planted at the small site only:
  * a rare pattern (eGFR falling 15+ within a year, then a statin start): a few patients;
  * a broad rule and a near-copy of it that excludes 3 patients, which passes the
    per-rule check but fails the differencing check.
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from typing import Any

from rulecard_privacy.formats import Patient, RuleCard, rule_card_from_dict

SITE_SIZES = {"A": 400, "B": 250, "C": 60}
RARE_AT_C = 4  # patients at C with the rare pattern
DIFFERENCING_GAP = 3  # patients matching C-3 but not C-4


def _patient(rng: random.Random, site: str, idx: int) -> Patient:
    p = Patient(f"{site}{idx:04d}", site)
    w0 = rng.gauss(85, 15)
    a0 = rng.gauss(5.6, 0.4)
    p.series["weight"] = [(0.0, round(w0, 1)), (180.0, round(w0 + rng.gauss(0, 3), 1))]
    p.series["hba1c"] = [(0.0, round(a0, 2)), (300.0, round(a0 + rng.gauss(0, 0.2), 2))]
    e0 = rng.gauss(85, 10)
    p.series["egfr"] = [(0.0, round(e0, 1)), (365.0, round(e0 - abs(rng.gauss(2, 2)), 1))]
    p.series["age"] = [(0.0, float(rng.randint(30, 79)))]
    return p


def _plant_common(rng: random.Random, p: Patient) -> None:
    """Weight above 100, then HbA1c at or above 6.5 later in the same year."""
    p.series["weight"] = [(0.0, round(rng.uniform(102, 130), 1)), (180.0, 110.0)]
    p.series["hba1c"] = [(0.0, 5.9), (300.0, round(rng.uniform(6.6, 8.0), 2))]


def _plant_rare(p: Patient) -> None:
    """eGFR falls 20 in under a year, then a statin is started."""
    p.series["egfr"] = [(0.0, 70.0), (200.0, 50.0)]
    p.series["statin_start"] = [(240.0, None)]


def generate(seed: int = 324) -> dict[str, list[Patient]]:
    """Three sites of stand-in patients with the planted patterns described above."""
    rng = random.Random(seed)
    sites: dict[str, list[Patient]] = {}
    for site, n in SITE_SIZES.items():
        patients = [_patient(rng, site, i) for i in range(n)]
        for p in patients[: n // 4]:
            _plant_common(rng, p)
        if site == "C":
            for p in patients[n - RARE_AT_C :]:
                _plant_rare(p)
            # Ages 30-79 for everyone; set the oldest band explicitly so rules C-3/C-4
            # differ by exactly DIFFERENCING_GAP patients.
            for p in patients:
                p.series["age"] = [(0.0, 50.0)]
            # Outside both the common-pattern block (front) and the rare block (back), so
            # the only small difference is the planted C-3/C-4 pair.
            older = patients[n - RARE_AT_C - DIFFERENCING_GAP : n - RARE_AT_C]
            for p in older:
                p.series["age"] = [(0.0, 75.0)]
        sites[site] = patients
    return sites


COMMON_RULE: dict[str, Any] = {
    "sequence": [{"feature": "weight", "op": ">", "value": 100}, {"feature": "hba1c", "op": ">=", "value": 6.5}],
    "within_days": 365,
}


def small_site_card() -> RuleCard:
    """The card site C would like to share: one fine rule, one rare, one differencing pair."""
    return rule_card_from_dict(
        {
            "site": "C",
            "rules": [
                {"id": "C-1", "antecedent": [COMMON_RULE]},
                {
                    "id": "C-2",
                    "antecedent": [{"feature": "egfr", "trend": "falling", "min_change": 15, "window_days": 365}],
                    "consequent": {"feature": "statin_start", "exists": True},
                },
                {"id": "C-3", "antecedent": [{"feature": "age", "op": ">=", "value": 40}], "reported_support": 60},
                {
                    "id": "C-4",
                    "antecedent": [
                        {"feature": "age", "op": ">=", "value": 40},
                        {"feature": "age", "op": "<", "value": 70},
                    ],
                    "reported_support": 57,
                },
            ],
        }
    )


def write_demo(out_dir: Path, seed: int = 324) -> tuple[Path, Path]:
    """Write patients.csv and card_C.json for running the CLI by hand."""
    out_dir.mkdir(parents=True, exist_ok=True)
    patients_path = out_dir / "patients.csv"
    with open(patients_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["site", "patient_id", "feature", "time", "value"])
        for site, patients in generate(seed).items():
            for p in patients:
                for feature, obs in p.series.items():
                    for t, v in obs:
                        w.writerow([site, p.patient_id, feature, t, "" if v is None else v])
    card = small_site_card()
    card_path = out_dir / "card_C.json"
    card_path.write_text(
        encoding="utf-8",
        data=json.dumps(
            {
                "site": card.site,
                "rules": [
                    {
                        "id": r.rule_id,
                        "antecedent": r.antecedent,
                        **({"consequent": r.consequent} if r.consequent else {}),
                        **({"reported_support": r.reported_support} if r.reported_support is not None else {}),
                    }
                    for r in card.rules
                ],
            },
            indent=2,
        ),
    )
    return patients_path, card_path
